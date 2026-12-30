# Values and types

TextForge has three kinds of values: **integers**, **text** and **booleans**.
There are no decimal numbers. Every value can be read as text; no value turns
into another kind by itself in any other direction.

## Where each kind comes from

| Kind | Comes from |
|---|---|
| Integer | a number written in a numeric parameter (`dlc 0 3`), an expression (`[[ n + 1 ]]`), a function (`<<count "x">>`), the built-ins `__LINES__`, `__LEN_CHARS__` and `__COUNTER__` |
| Text | everything written in a text parameter, including `true` and `3` (`var t = true;` stores the text `true`) |
| Boolean | a condition or a boolean literal inside an expression (`[[ a > 1 ]]`, `[[ true ]]`), a predicate (`<<has "x">>`), a search without a match (`<<findpt "x">>` gives `false`), `eval` with such an expression |

A variable keeps the kind of the value it was given when the value is **one**
`[[ ]]`, `<< >>` or `{{ }}`: `var ok = '[[ 1 < 2 ]]';` stores a boolean and
`var c = {{ok}};` copies it. With text around it the value is text:
`var s = 'is [[ 1 < 2 ]]';` stores `is true`.

A variable that holds digits is read as an integer inside an expression, as it
always was: `var n = 3;` then `[[ n + 1 ]]` gives `4`.

## How a value is used

| Position | Integer | Text | Boolean |
|---|---|---|---|
| Text parameter (`ate`, `{{x}}` inside text) | its digits | as it is | `true` or `false` |
| Numeric parameter (`dlc`, `onln`, `iter`) | as it is (it must not be negative) | an integer written as text works (`'3'`); other text is an `IncompatibleTypeError` | `IncompatibleTypeError` |
| Inside `[[ ]]` | integer | text (digits are an integer) | boolean |

A boolean never becomes `1` or `0`, and text never becomes a boolean: inside an
expression the text `true` is text, so `[[ t && true ]]` with `var t = true;`
is an `IncompatibleTypeError`, while `[[ t == "true" ]]` compares the text.

## Errors

A value of the wrong kind is an `IncompatibleTypeError` (23), wherever it
happens: in a numeric parameter, as the argument of a function, or inside an
expression (`[[ "a" + 1 ]]`, `[[ 1 && true ]]`). A malformed expression is an
`InvalidExprError` (30). Up to 0.4.0 type errors inside expressions were
`InvalidExprError` as well.

When a `false` reaches a numeric parameter, the message says that a search
found nothing, since that is the usual cause:

```text
onln <<findln "BEGIN">> apply tua;   # IncompatibleTypeError when no line has BEGIN
```

Test first with `<<has "BEGIN">>`, compare with `[[ <<findln "BEGIN">> == false ]]`,
or let `tryi` skip the instruction.

## Bytecode and text

Pipelines store parameters as they are written, so `[[ 1 < 2 ]]` stays an
expression in a `.textforgebc` file and gives a boolean when it runs. A
pipeline written out after it was resolved writes a boolean as `[[true]]` or
`[[false]]`, which reads back as the same boolean. The bytecode format did not
change.

## Up to 0.4.0

Expressions could not give booleans: `[[ 1 < 2 ]]` was an `InvalidExprError`.
