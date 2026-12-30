"""Typed processor facade over the shared portable engine."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from types import TracebackType

# Import the package object, not Pipeline during its definition: postponed
# annotations remain resolvable by get_type_hints after package initialization.
import textforge as _api

from . import _native
from ._arguments import _number
from ._buffers import BufferOptions, PortableBuffer
from ._native import Instruction, TextForgeError
from ._observers import Observers
from ._paths import Path, _path
from ._profiles import ExecutionProfile
from ._validation import ValidationReport, _report


class BatchPool:
    """Reusable batch workers. Close explicitly or use with BatchPool(2)."""

    def __init__(self, threads: int = 0) -> None:
        _number(threads, "threads")
        self._inner = _native.BatchPool(threads)

    @property
    def closed(self) -> bool:
        """Whether worker resources have been released."""
        return self._inner.closed

    def close(self) -> None:
        """Release workers; concurrent close is rejected while borrowed."""
        self._inner.close()

    def __enter__(self) -> BatchPool:
        if self.closed:
            raise ValueError("batch pool is closed")
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()


@dataclass(frozen=True, slots=True)
class FileTask:
    """One file request with its own pipeline identifier."""

    input: Path
    pipeline_id: str
    output: Path


@dataclass(frozen=True, slots=True)
class BufferTask:
    """One buffered file request; results retain task order."""

    pipeline_id: str
    input: Path


FileRequest = FileTask | tuple[Path, str, Path]


def _file_tasks(
    tasks: Sequence[FileRequest],
) -> list[tuple[_native.FilePath, str, _native.FilePath]]:
    result = []
    for task in tasks:
        input, identifier, output = (
            (task.input, task.pipeline_id, task.output) if isinstance(task, FileTask) else task
        )
        result.append((_path(input), identifier, _path(output)))
    return result


class Processor:
    """Pipeline registry, text execution, and UTF-8 file/bytecode persistence.

    Long-running native operations release the GIL. Concurrent mutable calls on
    the same processor are rejected; use compiled pipelines for shared execution.

    >>> processor = Processor()
    >>> identifier = processor.register(Pipeline().trim_both_sides())
    >>> processor.process_all(identifier, " é ")
    'é'
    """

    def __init__(self) -> None:
        self._inner = _native.Processor()

    def register(self, plan: _api.Pipeline) -> str:
        """Validate and register a snapshot; the source plan stays reusable."""
        return self._inner.register(plan._lower())

    def set_profile(self, profile: ExecutionProfile) -> None:
        """Set engine resources and safety limits for later runs; results never change.

        >>> processor = Processor()
        >>> processor.set_profile(ExecutionProfile.fast())
        >>> processor.profile() == ExecutionProfile.fast()
        True
        """
        if not isinstance(profile, ExecutionProfile):
            raise TypeError("profile must be an ExecutionProfile")
        self._inner.set_profile(
            profile.spool_threshold, profile.max_generated_bytes, profile.max_iterations
        )

    def profile(self) -> ExecutionProfile:
        """Return the current profile (``ExecutionProfile.balanced()`` by default)."""
        return ExecutionProfile(*self._inner.profile())

    def set_pipeline_name(self, id: str, name: str) -> None:
        """Set the name a registered pipeline reads as ``{{__PIPELINE_NAME__}}``.

        A pipeline is named after its identifier, or after its file when read from one.
        """
        self._inner.set_pipeline_name(id, name)

    def pipeline_name(self, id: str) -> str:
        """Return the name a registered pipeline reads as ``__PIPELINE_NAME__``."""
        return self._inner.pipeline_name(id)

    @staticmethod
    def validate_text(source: str, base_dir: Path | None = None) -> ValidationReport:
        """Check a text pipeline without running it, reporting every problem.

        Joined pipelines (``ppjn``) are looked for relative to ``base_dir``, or to
        the working directory.

        >>> report = Processor.validate_text("tua;\\nate '{{missing}}';\\n")
        >>> report.valid, report.diagnostics[0].line, report.diagnostics[0].error.kind
        (False, 2, 'VariableNotFound')
        """
        return _report(_native.validate_text(source, None if base_dir is None else _path(base_dir)))

    @staticmethod
    def validate_file(path: Path) -> ValidationReport:
        """Check a pipeline file, text or bytecode, told apart by its first bytes.

        Only a file that cannot be read raises TextForgeError; problems of the
        pipeline are in the report.
        """
        return _report(_native.validate_file(_path(path)))

    @staticmethod
    def validate_bytecode(data: bytes) -> ValidationReport:
        """Check a bytecode pipeline (the content of a ``.textforgebc`` file)."""
        return _report(_native.validate_bytecode(data))

    def validate_pipeline(self, id: str) -> ValidationReport:
        """Check a registered pipeline without running it.

        Missing identifiers raise TextForgeError.
        """
        return _report(self._inner.validate_pipeline(id))

    @staticmethod
    def function_names() -> list[str]:
        """Return the functions ``<<name args>>`` can call, in documentation order."""
        return _native.function_names()

    @staticmethod
    def function_signature(name: str) -> str | None:
        """Return how a function is called, or None when it does not exist.

        >>> Processor.function_signature("getpt")
        'getpt <pattern> [occurrence]'
        """
        return _native.function_signature(name)

    def remove_transform(self, id: str) -> None:
        """Remove an identifier; missing identifiers raise TextForgeError."""
        self._inner.remove_transform(id)

    def transform_exists(self, id: str) -> bool:
        """Return whether an identifier is registered."""
        return self._inner.transform_exists(id)

    def list_transforms(self) -> list[str]:
        """Return a sorted snapshot of registered identifiers."""
        return self._inner.list_transforms()

    def clone_pipeline(self, id: str) -> str:
        """Register an independent copy under a new identifier."""
        return self._inner.clone_pipeline(id)

    def get_transform_vec(self, id: str) -> list[Instruction]:
        """Return independent typed descriptions of the lowered instructions."""
        return self._inner.get_transform_vec(id)

    def process_batch(
        self, tasks: Sequence[FileRequest], *, threads: int = 0
    ) -> list[TextForgeError | None]:
        """Process files in parallel, preserving task order and each task's error.

        Each task is ``(input_path, pipeline_id, output_path)``. A successful
        task returns ``None``; a failed task returns a structured exception.
        Zero threads lets the engine select its worker count. Output paths
        must be distinct to avoid concurrent writes to the same file.
        """
        _number(threads, "threads")
        converted = _file_tasks(tasks)
        return self._inner.process_batch(converted, threads)

    def get_text_transform_vec(self, id: str) -> list[str]:
        """Return canonical textual instructions."""
        return self._inner.get_text_transform_vec(id)

    def process_all(self, id: str, input: str) -> str:
        """Execute a registered pipeline."""
        return self._inner.process_all(id, input)

    def run_transform(self, id: str, input: str) -> str:
        """Execute with an isolated context and no retained error log."""
        return self._inner.run_transform(id, input)

    def process_single(self, instruction: Instruction, input: str) -> str:
        """Execute one instruction without registering a pipeline."""
        return self._inner.process_single(instruction, input)

    def process_all_with_debug(self, id: str, input: str) -> str:
        """Execute and print engine diagnostics to native stdout."""
        return self._inner.process_all_with_debug(id, input)

    def process_single_with_debug(self, instruction: Instruction, input: str) -> str:
        """Execute one instruction and print engine diagnostics."""
        return self._inner.process_single_with_debug(instruction, input)

    def get_pipeline_from_file(self, path: Path) -> str:
        """Import a textual pipeline from any supported native path."""
        return self._inner.get_pipeline_from_file(_path(path))

    def write_pipeline_to_file(self, id: str, path: Path) -> None:
        """Export a registered pipeline to a textual file."""
        self._inner.write_pipeline_to_file(id, _path(path))

    def read_from_bytecode_file(self, path: Path) -> str:
        """Import a TextForge bytecode file."""
        return self._inner.read_from_bytecode_file(_path(path))

    def write_to_bytecode_file(self, id: str, path: Path) -> None:
        """Export a pipeline using the core big-endian bytecode format."""
        self._inner.write_to_bytecode_file(id, _path(path))

    def process_file(self, id: str, input: Path, output: Path) -> None:
        """Transform a UTF-8 file; existing output follows core overwrite semantics."""
        self._inner.process_file(id, _path(input), _path(output))

    def create_pipeline(self) -> _api.Pipeline:
        """Create a reusable plan whose build() registers with this processor."""
        plan = _api.Pipeline()
        object.__setattr__(plan, "_processor", self)
        return plan

    def add_transform(self, instructions: Sequence[Instruction]) -> str:
        """Validate and register owned instruction descriptions atomically."""
        return self._inner.add_transform(list(instructions))

    def show_transforms(self) -> None:
        """Print registered transforms using the core's native stdout behavior."""
        self._inner.show_transforms()

    def process_batch_in_pool(
        self, pool: BatchPool, tasks: Sequence[FileRequest]
    ) -> list[TextForgeError | None]:
        """Execute ordered file tasks in caller-owned reusable workers."""
        return self._inner.process_batch_in_pool(pool._inner, _file_tasks(tasks))

    def process_all_with_watchers(
        self, id: str, input: str, observers: Observers, report: Path
    ) -> str:
        """Execute synchronously with observers and publish/reset the core report.

        Observer failure preserves an existing report and may retain earlier
        observations. Use observers.reset() before retrying if appropriate.
        """
        observers._check_thread()
        return self._inner.process_all_with_watchers(id, input, observers._inner, _path(report))

    def process_all_buffered(self, id: str, input: PortableBuffer) -> PortableBuffer:
        """Consume input and execute a full pipeline using the buffered core."""
        return PortableBuffer(self._inner.process_all_buffered(id, input._inner))

    def process_single_buffered(self, instruction: str, input: PortableBuffer) -> PortableBuffer:
        """Consume input and execute one textual instruction, as in Rust."""
        return PortableBuffer(self._inner.process_single_buffered(instruction, input._inner))

    def process_file_buffered(
        self, id: str, input: Path, options: BufferOptions | None = None
    ) -> PortableBuffer:
        """Process a UTF-8 file into an owned buffer."""
        return PortableBuffer(
            self._inner.process_file_buffered(id, _path(input), (options or BufferOptions())._inner)
        )

    def process_batch_buffered(
        self, tasks: Sequence[BufferTask], options: BufferOptions | None = None
    ) -> list[PortableBuffer | TextForgeError]:
        """Return one owned buffer or structured error per task, in input order."""
        native = self._inner.process_batch_buffered(
            [(t.pipeline_id, _path(t.input)) for t in tasks], (options or BufferOptions())._inner
        )
        return [
            PortableBuffer(result) if isinstance(result, _native.PortableBuffer) else result
            for result in native
        ]
