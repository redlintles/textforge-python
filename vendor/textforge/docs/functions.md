# Functions: `<<name arguments>>`

A function call returns a value about the text the running instruction
receives: an integer, a text or a boolean. It can appear in any parameter that
accepts `{{ }}` and `[[ ]]`, in the value of `var`, `val` and `mutv`, and
inside `[[ ]]` expressions.

```textforge
var errors = <<count "ERROR">>;                 // how many matches
ate " ([[ <<count "x">> + 3 ]])";               // inside an expression
onln <<findln "^BEGIN">> apply tbs;             // a numeric parameter
var date = <<getgp "(\d{4}-\d{2}-\d{2})" 1>>;   // a capture group
var failed = <<has "ERROR">>;                   // true or false
```

## Syntax

- `<<name>>` or `<<name arg1 arg2 …>>`. The name is an identifier (letters,
  digits and `_`, not starting with a digit), followed by a space or by `>>`.
- **Arguments** are split like the words of a pipeline line
  (`docs/text-syntax.md`): spaces separate them, quotes group them, `\n` `\t`
  `\r` `\0` are control characters inside double quotes and errors outside
  them, single quotes are literal. A line break inside quotes is part of the
  argument; outside quotes it is an error.
- **Nested calls** are allowed: `<<getck 0 <<findpt ",">>>>`. The innermost
  call runs first.
- An argument may read variables and expressions: `<<count {{pattern}}>>`,
  `<<getln [[ __COUNTER__ + 1 ]]>>`. Arguments are split **before** variables
  are read, so a variable whose value has spaces is still one argument.
- Written outside quotes on a pipeline line, a call is one word, spaces and
  quotes included, like `[[ ]]`: `ate <<count "a b">>;` works without quoting
  the parameter.
- **Text that only looks like a call is kept as written:** `<<` without a name
  right after it, without a matching `>>`, or followed by something that is not
  a name (`<< x >>`, `<<1>>`, `<<a-b>>`, `a << b`, a lone `>>`).
- **Escape:** `\<<` and `\>>` print `<<` and `>>`, as `\{{` and `\[[` do.
- Inside the quoted text of an expression (`[[ "<<words>>" ]]`) a call is text.

## When calls are checked and when they run

- **When the pipeline is loaded** (text, bytecode or the builder's `build()`),
  every call must name a function that exists and give it as many arguments as
  it takes; literal patterns must be valid regular expressions and literal
  indices non-negative integers. `<<cuont "a">>` fails before any text is
  processed, with a suggestion (`did you mean count?`). To write a literal
  `<<name>>`, escape it: `\<<name>>`.
- **When the pipeline runs**, the call reads the text the instruction receives:
  inside `onln`, `onck` and `onlni` the section, inside `ppjn` the text of the
  joined pipeline, like `__LINES__` and `__LEN_CHARS__`.
- A call repeated in one parameter is computed once.
- Bytecode stores the call as written, in the text of the parameter; the
  function itself is never stored. A pipeline converted to text and back keeps
  its calls unchanged.

## Values and types

TextForge values are integers, text and booleans ([values and types](types.md)).

- In a text parameter a value is written as text: `3`, `banana`, `true`.
- In a numeric parameter the value must be a non-negative integer; text and
  booleans are an `IncompatibleTypeError` (a boolean never becomes 1 or 0).
- Inside `[[ ]]` a call is a value of its own type, so
  `[[ <<has "a">> && <<count "a">> > 2 ]]` is a boolean.
- A variable keeps the boolean a call gives when its value is the call alone:
  `var ok = '<<has "x">>';` stores a boolean, and `[[ ok ]]` reads it back.

## Functions

Indices count from 0 (Golden Rule 22); characters are Unicode scalar values,
lines follow `docs/lines.md`, words are separated by whitespace (as in `cts` and
`ctr`). Ranges are inclusive and follow the section instructions: an end past
the text is clamped, a missing start is an error. Patterns are regular
expressions (the `regex` crate) applied to the whole text: `^` and `$` mark its
start and end unless the pattern turns on multi-line mode, `(?m)^ERROR`. The
line functions (`findln`, `countln`) apply the pattern to each line instead.

### Extraction (text)

| Call | Value |
|---|---|
| `getck <start> <end>` | characters `start..=end`, as the section `onck` gives |
| `getln <line>` | line `line` without its terminator, as `onln` gives |
| `getlni <start> <end>` | lines `start..=end` as one block (inner terminators kept, final one not), as `onlni` gives |
| `getpt <pattern> [occurrence]` | the match number `occurrence` (default 0), or `false` |
| `getgp <pattern> <group> [occurrence]` | capture group `group` (a number from 1, or a name) of match `occurrence`, or `false` when there is no such match or the group took no part in it |

### Search (integers)

| Call | Value |
|---|---|
| `count <pattern>` | number of matches |
| `findpt <pattern>` | character index of the first match, or `false` |
| `rfindpt <pattern>` | character index of the last match, or `false` |
| `findln <pattern>` | index of the first line with a match, or `false` |
| `countln <pattern>` | number of lines with a match |

A search that finds nothing gives the boolean `false`, and so do `getpt` and
`getgp` (extraction) when the match, the occurrence or the group is not there.
`false` is not a number: in a numeric parameter it is an
`IncompatibleTypeError` whose message says that nothing matched. Test with
`[[ <<findpt "x">> == false ]]` or `<<has "x">>` first.

### Measures (integers)

| Call | Value |
|---|---|
| `words` | number of words |
| `bytes` | length in UTF-8 bytes |
| `chars` | number of characters (as `__LEN_CHARS__`) |
| `lines` | number of lines (as `__LINES__`) |
| `maxlnlen` | characters in the longest line (0 for empty text) |
| `uniqln` | number of distinct lines |

### Predicates (booleans)

| Call | Value |
|---|---|
| `has <pattern>` | whether the pattern matches |
| `startswith <pattern>` | whether the pattern matches at the start of the text |
| `endswith <pattern>` | whether the pattern matches at the end of the text |
| `isempty` | whether the text is empty |

## Errors

| Situation | Code | When |
|---|---|---|
| unknown function | `FunctionNotFound` (32) | loading |
| wrong number of arguments | `FunctionArityError` (33) | loading |
| invalid literal pattern | `TextParsingError` (17) | loading (or running, for a pattern read from a variable) |
| an index argument that is not a non-negative integer | `IncompatibleTypeError` (23) | loading, or running when it comes from a variable |
| a `false` (search without a match) where an integer is needed | `IncompatibleTypeError` (23) | running |
| a section that does not exist (`getck`, `getln`, `getlni`) | the error of the matching `on*` instruction | running |
| a group the pattern does not have (`getgp "(a)" 2`) | `InvalidParameters` (14) | running |

Errors that happen while running are ordinary execution errors: they carry the
trace of the instruction and `tryi` ignores them (`tryi dlc <<findpt "x">> 0;`).

Adapters list the functions with the portable
`PortableProcessor::function_names()` and `function_signature(name)`.

## What functions never do

Functions are pure: the same arguments and the same text give the same value.
They do not read the clock, random numbers, the environment or files, so a
pipeline gives the same result on every machine (`now`, `random` and `env` do
not exist on purpose).

## Up to 0.4.0

`<<` and `>>` were ordinary text everywhere. A parameter that held `<<name>>` or
`<<name args>>` with a valid name now calls a function, and fails to load when
the name is unknown; `\<<` keeps the old text. Booleans were errors as the
result of an expression (`[[ 1 < 2 ]]`); they are now values, written as
`true` and `false`.
