# Binding architecture

`python/textforge/__init__.py` supplies a fully annotated, immutable construction
facade. All 87 generated instruction methods (plus `define_replace_map`) are
explicit Python definitions matching the vendored Rust builder, plus its
block/conditional methods. A maintenance generator
reads the pinned Rust trait signatures and registry parameter categories, emits
statically typed methods into Pipeline, and fails CI if that source drifts.
Numeric parameters are typed `int | str | Variable` (text is a `[[ ]]`
expression, `{{ }}` template or `<<function call>>` for the engine); Rust `Into<TokenWrapper>`
parameters (`try_ignore`, `on_*`) are typed `Pipeline | Instruction`. There
is no runtime method injection or __getattr__ dispatch. Builder-specific numeric
normalization for val/var/mut_var is preserved in the argument conversion helpers.
Native classes `Instruction` and `Variable` are immutable; instruction
arguments can be inspected through `name` and `arguments`. The public Python
processor uses composition rather than subclassing PyO3 internals. Native type
stubs and a `py.typed` marker ship in wheels and source packages.

The private `_native.Plan` is created afresh for compilation or registration.
Lowering a group moves only that temporary native subplan; Python bodies remain
reusable. Group construction and nested instruction construction are bounded at
32 levels before recursion or description cloning can grow without bound. The
core independently enforces its own stricter structural and parameter limits.
Invalid plans cannot partially register pipelines. Python edits defer registry
conversion and structural errors to `compile()` or `register()`.

`src/lib.rs` translates Python arguments into `Argument` and `InstructionSpec`,
then delegates to `PipelinePlan`, `CompiledPipeline`, and `PortableProcessor`.
There is no separate DSL parser, engine, opcode table or execution policy. Error
attributes come directly from `BindingError` and its `BindingErrorDetails`
(`kind`, `trace`, `parameters`, `cause`, `hint`, `ignorable`, `report`); stage
names are lower-case. `TraceFrame` and `ErrorParameter` are frozen native
values that compare by content and pickle. `ExecutionProfile` is a Python value
object; its presets are read from the core (`profile_preset`) and applied with
`PortableProcessor::set_profile`, so the binding holds no copy of the defaults.
Unsupported Python types raise TypeError; unsigned overflow raises OverflowError.
Core conversion, validation, execution and persistence errors raise TextForgeError.

Compiled pipelines release the GIL and can be shared across threads. Each call
has a fresh core execution context. Processor operations also release the GIL
while executing native work, retaining PyO3's borrow guards. Conflicting concurrent
mutable use of one processor raises a borrow error rather than racing. Use one
processor per mutable workflow, or share immutable compiled pipelines. Batch
execution uses a caller-sized pool within the portable layer, preserving errors
and result order. The convenience batch call creates a pool per call; BatchPool and
process_batch_in_pool expose caller-owned reusable workers.

The extension uses the CPython stable ABI starting at 3.10. The source distribution
includes the Rust engine snapshot and Cargo.lock. It still needs Rust and access
to crates.io (or a populated Cargo cache) to compile dependencies. No language
runtime, Rust engine object, pointer, or borrowed text escapes into Python.

## Engine snapshot

`vendor/CORE_REVISION` records the TextForge Git revision. Its tracked `src`, tests,
pipeline fixtures, built-in games, guides, README, Cargo manifest/lockfile, and
licenses were copied, excluding `src/bindings`, `scripts` and repository tooling. The core manifest's original workspace section was
removed so that it participates as a path dependency in this independent workspace.
Large benchmark data files are omitted; the unit/integration tests generate their
own data or use the included pipeline fixtures. There are no core implementation
changes in the snapshot. Binding 0.3.0 uses the core 0.5.0 release revision
recorded in CORE_REVISION, with its original dependency bounds. The integrity map hashes every vendored Rust source
file, including transform implementations and their tests; it is not limited to
public API files. See dependencies.md.

To update, obtain the desired core revision, replace the snapshot from tracked
files only, remove the original workspace section again, update CORE_REVISION,
regenerate the binding Cargo.lock, and run the entire check script and sdist
rebuild. Review the resulting vendor diff as a core update. Never copy build
outputs, a `.git` directory, private local files, or the nested binding itself.

## Complete portable surface

The adapter exposes the current public builder/processor functionality through the
portable API, including observers, buffers/spilling, binary streams, reusable
worker pools, native paths and capability queries. Wheels enable bytecode,
watchers and buffered; test_access remains test-only. See [the method mapping and
parity contract](parity.md), [lifecycle rules](lifecycle.md), and the
[compatibility matrix](compatibility.md).

Native adaptation is split by responsibility: src/processor.rs delegates processor
operations, validation.rs copies validation reports and lists the functions, paths.rs owns path/capability/pool adaptation, buffers.rs invokes binary
stream hooks, and observers.rs invokes callbacks and exposes references to Python
GC. The Python facade follows those module boundaries; __init__.py retains the
explicit fluent builder and public exports.

## Builder conformance

`scripts/generate_builder.py` regenerates the marked methods in the public Python
module; it uses development-time Ruff formatting. Handwritten group methods and
terminal compilation remain outside that generated section. Public annotations
resolve at runtime and are visible to static checkers and IDEs.

`scripts/generate_builder_reference.py` builds a separate Rust reference executable
using TextForgeBuilderMethods and the original builder's doctest inputs, plus
logical examples. Its saved results (90 cases) are compared to Python execution
for every builder method except the five file instructions, which
`tests/test_core_040.py` checks against real files. Expected outputs are obtained from actual Rust builder calls,
not from the portable mnemonic mapping. CI re-executes the oracle before Python
tests, so stale fixtures fail instead of silently blessing changed behavior.

The reference executable's `test-reference` feature enables the core's test_access
solely to construct the typed inner tokens required by Rust's `iter`, `try_ignore`
and `on_*` cases (`Box<dyn InstructionMethods>` values of public transform types). Those
internal types are not public without test_access in the pinned core. Distributed
wheels enable the production extension-module feature and core bytecode, watchers
and buffered features; test helpers are not enabled in release packages.


## Processor conformance

The separate processor_reference Rust executable covers successful results,
validation reports, function calls and all structured error fields, including the
0.4.0 details (`kind`, `cause`, `hint`, `ignorable` and `report`). scripts/generate_processor_reference.py --check
re-executes it and verifies the pinned revision and saved fixture. Production
adapters never use this executable or test-only core internals. The API mapping
also records source hashes so signature/behavior changes force a parity review.
