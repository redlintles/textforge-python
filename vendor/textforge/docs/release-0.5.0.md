# TextForge 0.5.0 core release

The core package version is **0.5.0**, to be published to crates.io by
2026-12-31.

0.5.0 is about functions and values. Read the **Breaking changes** and
**Behavior changes** of the [changelog](../changelog.md) before upgrading. The
license is now **MIT OR Apache-2.0** (0.4.0 was GPL-3.0).

## Scope

- **Functions** `<<name args>>` ([guide](functions.md)): 20 functions that
  return an integer, a text or a boolean about the text an instruction
  receives (extraction `get*`, search, measures, predicates). Unknown names and
  wrong argument counts fail when the pipeline is loaded, with their own codes
  `FunctionNotFound` (32) and `FunctionArityError` (33). A search that finds
  nothing gives `false`.
- **Booleans** as a kind of value ([values and types](types.md)): from
  conditions, predicates and searches; kept by `var`, `val`, `mutv` and `eval`;
  never 1 or 0. Type errors, also inside expressions, are
  `IncompatibleTypeError`. The bytecode format did not change.
- **`tasc;`** removes the modifiers of Latin letters and expands Latin
  ligatures ([ASCII letters](ascii-letters.md)). Builder `to_ascii()`, opcode
  `0x5b`.
- **Pipeline validation** without running anything
  ([guide](pipeline-validation.md)): `api::validation`,
  `TextForgeProcessor::validate_pipeline`, the portable `validate_*` and
  `txf check [--strict]`. Every problem is listed with its line.
- **`txf` streams** `--read-mode line` and `chunk-N`: one piece in memory and
  each result written as soon as it is ready (200 MiB: 405 MiB → 19 MiB).
- **Watchers**: built-in metrics registered by name share one pass, the
  character-class metrics join it, `line_count` follows `docs/lines.md`, and
  `set_watcher` takes owned names.
- **Modules**: errors live in `textforge::errors` and the `txf` helpers in
  `textforge::cli`; `utils::errors` and `utils::cli` stay as re-exports until
  1.0. `TextForgeErrorCode` is `#[non_exhaustive]`.
- **Portable API**: `validate_*`, `PortableDiagnostic`, `PortableValidation`,
  `function_names()` and `function_signature(name)`.
- No binding repository was modified. For 0.5.0 the bindings need the
  validation and function-list methods, `tasc`, the two new error codes and a
  wildcard arm in any `match` on the codes; calls `<<name args>>` are text in
  parameters and need nothing. See the [parity matrix](portable-parity.md).

Planned for 0.6.0 instead: execution windows for watchers, report v2 with
partial reports on failure, nested steps, new built-in watchers and a
conditional instruction for booleans.

## Validation

The release revision passed the full pre-commit checklist of `AGENTS.md`
(section 14) with every feature set; `cargo semver-checks` against 0.4.0
reports only the breaking changes listed in the changelog; `cargo package`
builds the packaged crate with the `cli` and `game` features. Benchmarks:
[functions](benchmarks/functions/README.md),
[watchers](benchmarks/watchers/README.md),
[streaming](benchmarks/streaming/README.md) and
[booleans](benchmarks/booleans/README.md).

## Publishing

```sh
cargo +1.89 check --all-features   # the declared rust-version
cargo package --list               # only src/, games/, the schema, README, changelog, licenses
cargo publish --dry-run
git checkout main && git merge --ff-only feat/0.5.0
git tag v0.5.0 && git push origin main v0.5.0
cargo publish
```
