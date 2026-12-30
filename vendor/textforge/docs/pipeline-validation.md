# Validating pipelines without running them

`textforge::api::validation` checks a pipeline, text or bytecode, without
executing anything, and reports **every** problem it finds in one
`ValidationReport`. Loading a pipeline (`get_pipeline_from_file`,
`read_from_bytecode_file`) stops at the first error and accepts problems that
only appear when an instruction runs; validation finds those too.

```rust
use textforge::api::validation::{validate_file, validate_text, Severity};

let report = validate_text("var n = 1;\nraw '(' 'x';\nate '{{m}}';\n", None);
for diagnostic in &report.diagnostics {
    println!("{diagnostic}");
    // line 2: error[17] TextParsingError: `(` is not a valid regular expression (in: raw '(' 'x';)
    // line 3: error[9] VariableNotFound: no instruction of the pipeline defines the variable `m`; reading it fails (in: ate '{{m}}';)
}
assert!(!report.is_valid());

let report = validate_file("pipelines/clean.textforge".as_ref())?; // text or bytecode
```

| Entry point | Checks |
|---|---|
| `validate_text(source, base_dir)` | a text pipeline (the content of a `.textforge` file); `ppjn` paths start at `base_dir`, or at the working directory |
| `validate_file(path)` | a pipeline file, text or bytecode, told apart by its first bytes (the bytecode magic number), as `ppjn` and `txf` do; `ppjn` paths start at the file's directory |
| `validate_bytecode(bytes)` | a bytecode pipeline (`bytecode` feature) |
| `TextForgeProcessor::validate_pipeline(id)` | a registered pipeline, for example one built with the builder |

`validate_file` returns an error only when the file cannot be read (or is not
UTF-8 text); every problem of the pipeline is in the report.

**Nothing runs.** No instruction executes and no text is processed: `wtf`
writes nothing, `apf` reads nothing. Joined pipelines (`ppjn`) are loaded, as
loading does, to check that they exist, parse and form no cycle.

## The report

`ValidationReport` holds `diagnostics`, ordered by line (text) or by
instruction (bytecode), and `instructions`, the number of top-level
instructions read. `is_valid()` is true when there is no error; `errors()` and
`warnings()` filter the diagnostics.

Each `Diagnostic` has:

- `severity`: `Error` or `Warning`;
- `line`: the line of a text pipeline, counting from 1 as editors do;
- `instruction`: the index of the top-level instruction, counting from 0
  (bytecode and registered pipelines);
- `error`: a `TextForgeError` with the code and message the problem has (or,
  for a warning, the code of the error it can lead to) and, for text, the line
  as written.

`Display` gives one line: `line 2: error[17] TextParsingError: … (in: raw '(' 'x';)`.

## Errors

An error means the pipeline fails to load, or an instruction fails **whenever
it runs**, whatever the text.

| Problem | Example | Code |
|---|---|---|
| A line that does not load: syntax, unknown instruction, wrong parameters, broken structure. **Every** such line is reported, not only the first. | `nope;`, `dlc 0 x;`, `ate 'x'` (no `;`) | the error of loading |
| A joined pipeline that is missing, does not load or forms a cycle | `ppjn 'missing.textforge';` | the error of loading |
| A parameter written literally that the instruction rejects when it runs | `raw '(' 'x';` (invalid regex), `klm '[';` | the instruction's error |
| An expression with invalid syntax, or one that always fails or gives a value that is not a TextForge value | `[[ 1 + ]]`, `[[ 1 / 0 ]]`, `[[ 2.5 ]]`, `eval '1 +' in x;` | `InvalidExprError` |
| A call to an unknown function or with the wrong number of arguments | `<<cuont "a">>` | `FunctionNotFound`, `FunctionArityError` |
| A variable read that no instruction of the pipeline defines, or that it defines only **after** the read | `ate '{{missing}}';`, `[[ missing + 1 ]]`, `mutv missing = 1;`, `ate '{{n}}';` then `var n = 1;` | `VariableNotFound` |
| `__COUNTER__` outside `iter` | `ate '{{__COUNTER__}}';` | `VariableNotFound` |
| A block or replacement map that no instruction defines, or that it defines after it is used | `cblk nope;`, `rmape nope;`, `cblk b;` then `blk b assoc tua;` | `BlockNotFound`, `InvalidParameters` |
| A name defined again, changed or redefined after `val` | `val a = 1;` then `val a = 2;`, `var a = 3;` or `mutv a = 4;` | `NonMutableVariableError` |
| A `val` inside an `iter` that repeats: it fails on the second turn | `iter 3 times val v = 1;` | `NonMutableVariableError` |

## Warnings

A warning is a likely mistake that does not always fail. `is_valid()` ignores
warnings; `txf check --strict` does not.

| Problem | Example |
|---|---|
| A name that no instruction defines literally, when some definition computes its name | `var {{prefix}}_x = 1;` then `ate '{{a_x}}';` |
| A `val` inside an `iter` whose number of turns is an expression | `iter '[[n]]' times val v = 1;` |
| Instructions after a top-level `end`: they never run | `end;` then `tua;` |
| An empty pipeline | a file with only comments |

## What is not checked

Validation reads the pipeline, not the world it will run in, and does not
guess the text:

- **Order inside blocks.** Instructions added to a block (`blk … assoc`) run
  when `cblk` calls the block, so a variable they read only has to be defined
  somewhere in the pipeline. Branches (`ifdc`) and loops are read in order, as
  if they ran.
- **Values computed at run time.** A parameter that reads a variable or calls a
  function is checked only for what does not depend on the value: its
  variables must exist, its expressions must be valid. `raw '{{p}}' 'x'` is not
  checked as a regex.
- **Errors that depend on the text**: an index past the end (`dlc 50 60` on a
  short text), a search without a match, a file that `apf` cannot read when the
  pipeline runs.
- **The inside of joined pipelines** beyond loading them: their own variables
  are separate (a `ppjn` runs in a new context); validate the joined file on
  its own.

## Command line

`txf check PIPELINE...` validates each file with `validate_file`. Every
diagnostic goes to standard error, prefixed with the file name, and standard
output has one summary line per file:

```text
$ txf check clean.textforge
clean.textforge: line 2: error[17] TextParsingError: `(` is not a valid regular expression (in: raw '(' 'x';)
clean.textforge: line 5: warning[20] ValidationError: this instruction and the ones after it never run: an `end` before them stops the pipeline (in: tua;)
clean.textforge: 1 error, 1 warning
```

The exit status is 3 when any file has an error (or a warning, with
`--strict`), 0 otherwise.

## Portable API

`PortableProcessor::validate_text(source, base_dir)`, `validate_file(path)`,
`validate_bytecode(bytes)` (associated functions) and
`processor.validate_pipeline(id)` return a `PortableValidation`: `valid`,
`instructions` and `diagnostics`, each a `PortableDiagnostic` with
`severity`, `line`, `instruction` and the problem as a `BindingError` (stage
`Validation`).
