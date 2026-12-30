"""Typed results of pipeline validation, which never runs a pipeline."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, TypeAlias

from ._native import TextForgeError

Severity: TypeAlias = Literal["error", "warning"]


@dataclass(frozen=True, slots=True)
class Diagnostic:
    """One problem found by validation, mirroring Rust ``validation::Diagnostic``.

    ``line`` counts from 1, as editors do, and is set for text pipelines.
    ``instruction`` counts top-level instructions from 0. ``error`` is the error
    a run would raise or, for a warning, the one the problem can lead to; it is
    a value here and was never raised.
    """

    severity: Severity
    line: int | None
    instruction: int | None
    error: TextForgeError


@dataclass(frozen=True, slots=True)
class ValidationReport:
    """Everything validation found, in the order of the pipeline.

    ``valid`` is true when there is no error; warnings are allowed.
    ``instructions`` is the number of top-level instructions read.
    """

    valid: bool
    instructions: int
    diagnostics: tuple[Diagnostic, ...]

    @property
    def errors(self) -> tuple[Diagnostic, ...]:
        """Only the diagnostics that make the pipeline invalid."""
        return tuple(item for item in self.diagnostics if item.severity == "error")

    @property
    def warnings(self) -> tuple[Diagnostic, ...]:
        """Only the likely mistakes that do not always fail."""
        return tuple(item for item in self.diagnostics if item.severity == "warning")


def _report(
    values: tuple[bool, int, Sequence[tuple[Severity, int | None, int | None, TextForgeError]]],
) -> ValidationReport:
    """Convert the native tuples of a portable report."""
    valid, instructions, diagnostics = values
    return ValidationReport(valid, instructions, tuple(Diagnostic(*item) for item in diagnostics))
