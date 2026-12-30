"""Typed, owned construction and execution of TextForge pipelines.

>>> Pipeline().add_to_beginning("🍌").compile()("é")
'🍌é'
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeAlias, overload

from . import _native
from ._arguments import _instruction, _numeric, _text, _token, _value
from ._buffers import BufferOptions, PortableBuffer, StreamReader, StreamWriter
from ._native import (
    CompiledPipeline as CompiledPipeline,
)
from ._native import ErrorParameter, Features, FilePath, Observation, TraceFrame, features
from ._native import (
    Instruction as Instruction,
)
from ._native import (
    TextForgeError as TextForgeError,
)
from ._native import (
    Variable as Variable,
)
from ._native import (
    __version__ as __version__,
)
from ._observers import Observers
from ._paths import Path
from ._processor import BatchPool, BufferTask, FileTask, Processor
from ._profiles import ExecutionProfile
from ._replace_maps import ReplaceMapBody, ReplaceMapBuilder, _configure_map, _ReplaceMapDefinition
from ._validation import Diagnostic, Severity, ValidationReport

Argument: TypeAlias = str | int | Variable | Instruction

__all__ = [
    "Argument",
    "BatchPool",
    "BufferOptions",
    "BufferTask",
    "Diagnostic",
    "ErrorParameter",
    "ExecutionProfile",
    "Features",
    "FilePath",
    "FileTask",
    "Observation",
    "Observers",
    "Path",
    "PortableBuffer",
    "StreamReader",
    "StreamWriter",
    "features",
    "CompiledPipeline",
    "Instruction",
    "Pipeline",
    "Processor",
    "ReplaceMapBuilder",
    "ReplaceMapBody",
    "Severity",
    "TextForgeError",
    "TraceFrame",
    "ValidationReport",
    "Variable",
    "__version__",
    "get_var",
]


@dataclass(frozen=True, slots=True)
class _Group:
    kind: str
    value: str
    body: Pipeline


@dataclass(frozen=True, slots=True, init=False)
class Pipeline:
    """Immutable pipeline plan. Every edit returns a new independent plan.

    Arguments omit DSL literals such as ``assoc``, ``do`` and ``times``.
    String arguments retain TextForge's interpolation rules.

    >>> plan = Pipeline().trim_both_sides().add_to_end("!")
    >>> plan.compile().process(" é ")
    'é!'
    """

    _nodes: tuple[Instruction | _Group | _ReplaceMapDefinition, ...]
    _depth: int
    _processor: Processor | None

    def __init__(self, *instructions: Instruction) -> None:
        if any(not isinstance(item, Instruction) for item in instructions):
            raise TypeError("Pipeline accepts Instruction objects")
        object.__setattr__(self, "_nodes", instructions)
        object.__setattr__(self, "_depth", 0)
        object.__setattr__(self, "_processor", None)

    def _append(self, node: Instruction | _Group | _ReplaceMapDefinition) -> Pipeline:
        depth = max(self._depth, node.body._depth + 1) if isinstance(node, _Group) else self._depth
        if depth > 32:
            raise ValueError("pipeline group nesting exceeds 32")
        result = Pipeline()
        object.__setattr__(result, "_nodes", (*self._nodes, node))
        object.__setattr__(result, "_depth", depth)
        object.__setattr__(result, "_processor", self._processor)
        return result

    def _operation(self, name: str, *arguments: Argument) -> Pipeline:
        return self._append(Instruction(name, *arguments))

    @overload
    def define_replace_map(self, name: str | Variable, configure: ReplaceMapBody) -> Pipeline: ...

    @overload
    def define_replace_map(
        self, name: str | Variable, configure: str | Variable, replacement: str | Variable
    ) -> Pipeline: ...

    def define_replace_map(
        self,
        name: str | Variable,
        configure: ReplaceMapBody | str | Variable,
        replacement: str | Variable | None = None,
    ) -> Pipeline:
        """Configure ordered rules with ``map.add_replace(...).end()``.

        The former three-argument form remains supported; prefer this callback
        or add_replace_rule() for a single rule. Callbacks are never retained.
        """
        name = _text(name, "name")
        if not callable(configure):
            if replacement is None:
                raise TypeError("define_replace_map requires a callback or pattern and replacement")
            return self.add_replace_rule(name, configure, replacement)
        if replacement is not None:
            raise TypeError("a replace map callback does not accept a third argument")
        return self._append(_configure_map(name, configure))

    # BEGIN GENERATED BUILDER METHODS
    def normalize_unicode(self, mode: str | Variable) -> Pipeline:
        """Normalize the complete text to `nfc`, `nfd`, `nfkc` or `nfkd`. Mode names are
        lowercase and may use execution-context variables.

        Matches Rust ``TextForgeBuilderMethods::normalize_unicode``.
        """
        return self._operation("unorm", _text(mode, "mode"))

    def add_replace_rule(
        self, name: str | Variable, pattern: str | Variable, replacement: str | Variable
    ) -> Pipeline:
        """Add replace rule.

        Matches Rust ``TextForgeBuilderMethods::add_replace_rule``.
        """
        return self._operation(
            "rmapd",
            _text(name, "name"),
            _text(pattern, "pattern"),
            _text(replacement, "replacement"),
        )

    def execute_replace_map(self, name: str | Variable) -> Pipeline:
        """Execute replace map.

        Matches Rust ``TextForgeBuilderMethods::execute_replace_map``.
        """
        return self._operation("rmape", _text(name, "name"))

    def append_line(self, text: str | Variable) -> Pipeline:
        """Append one logical line, preserving the final-terminator convention. Line numbers
        start at 0; see the logical-line guide.

        Matches Rust ``TextForgeBuilderMethods::append_line``.
        """
        return self._operation("apl", _text(text, "text"))

    def delete_line(self, line: int | str | Variable) -> Pipeline:
        """Delete one line, including its terminator. Line numbers start at 0; see the
        logical-line guide.

        Matches Rust ``TextForgeBuilderMethods::delete_line``.
        """
        return self._operation("dln", _numeric(line, "line"))

    def delete_lines_after(self, line: int | str | Variable) -> Pipeline:
        """Delete lines after the given line, retaining that line and its terminator. Line
        numbers start at 0; see the logical-line guide.

        Matches Rust ``TextForgeBuilderMethods::delete_lines_after``.
        """
        return self._operation("dlna", _numeric(line, "line"))

    def delete_lines_before(self, line: int | str | Variable) -> Pipeline:
        """Delete lines before the given line, retaining that line. Line numbers start at 0;
        see the logical-line guide.

        Matches Rust ``TextForgeBuilderMethods::delete_lines_before``.
        """
        return self._operation("dlnb", _numeric(line, "line"))

    def select_lines(
        self, start_line: int | str | Variable, end_line: int | str | Variable
    ) -> Pipeline:
        """Select an inclusive line interval and discard the remaining lines. Line numbers
        start at 0; see the logical-line guide.

        Matches Rust ``TextForgeBuilderMethods::select_lines``.
        """
        return self._operation(
            "slnc", _numeric(start_line, "start_line"), _numeric(end_line, "end_line")
        )

    def delete_lines_interval(
        self, start_line: int | str | Variable, end_line: int | str | Variable
    ) -> Pipeline:
        """Delete an inclusive interval of lines and retain the rest. Line numbers start at 0;
        see the logical-line guide.

        Matches Rust ``TextForgeBuilderMethods::delete_lines_interval``.
        """
        return self._operation(
            "dlni", _numeric(start_line, "start_line"), _numeric(end_line, "end_line")
        )

    def insert_line(self, line: int | str | Variable, text: str | Variable) -> Pipeline:
        """Insert before a line; the line count (one past the last line) appends a line. Line
        numbers start at 0; see the logical-line guide.

        Matches Rust ``TextForgeBuilderMethods::insert_line``.
        """
        return self._operation("inl", _numeric(line, "line"), _text(text, "text"))

    def remove_line_breaks(self) -> Pipeline:
        """Remove all recognized line terminators without inserting spaces. Line numbers start
        at 0; see the logical-line guide.

        Matches Rust ``TextForgeBuilderMethods::remove_line_breaks``.
        """
        return self._operation("nln")

    def replace_line(self, line: int | str | Variable, text: str | Variable) -> Pipeline:
        """Replace a line content, preserving its terminator. Line numbers start at 0; see the
        logical-line guide.

        Matches Rust ``TextForgeBuilderMethods::replace_line``.
        """
        return self._operation("rln", _numeric(line, "line"), _text(text, "text"))

    def prepend_line(self, text: str | Variable) -> Pipeline:
        """Prepend one logical line. Line numbers start at 0; see the logical-line guide.

        Matches Rust ``TextForgeBuilderMethods::prepend_line``.
        """
        return self._operation("pln", _text(text, "text"))

    def delete_empty_lines(self) -> Pipeline:
        """Delete empty lines; lines containing whitespace are retained. Line numbers start at
        0; see the logical-line guide.

        Matches Rust ``TextForgeBuilderMethods::delete_empty_lines``.
        """
        return self._operation("dle")

    def keep_lines_matching(self, pattern: str | Variable) -> Pipeline:
        """Keep lines whose content matches a regular expression. Line numbers start at 0; see
        the logical-line guide.

        Matches Rust ``TextForgeBuilderMethods::keep_lines_matching``.
        """
        return self._operation("klm", _text(pattern, "pattern"))

    def delete_lines_matching(self, pattern: str | Variable) -> Pipeline:
        """Delete lines whose content matches a regular expression. Line numbers start at 0;
        see the logical-line guide.

        Matches Rust ``TextForgeBuilderMethods::delete_lines_matching``.
        """
        return self._operation("dlm", _text(pattern, "pattern"))

    def reverse_lines(self) -> Pipeline:
        """Reverse line contents while preserving terminators at their original positions. Line
        numbers start at 0; see the logical-line guide.

        Matches Rust ``TextForgeBuilderMethods::reverse_lines``.
        """
        return self._operation("revln")

    def unique_lines(self) -> Pipeline:
        """Keep the first occurrence of each exact line content, in original order. Line
        numbers start at 0; see the logical-line guide.

        Matches Rust ``TextForgeBuilderMethods::unique_lines``.
        """
        return self._operation("uniqln")

    def join_lines(self, separator: str | Variable) -> Pipeline:
        """Join line contents with a separator, discarding the final terminator. Line numbers
        start at 0; see the logical-line guide.

        Matches Rust ``TextForgeBuilderMethods::join_lines``.
        """
        return self._operation("joinln", _text(separator, "separator"))

    def trim_both_sides(self) -> Pipeline:
        """Removes whitespace characters from both the left and right sides of the input.

        Matches Rust ``TextForgeBuilderMethods::trim_both_sides``.
        """
        return self._operation("tbs")

    def trim_left_side(self) -> Pipeline:
        """Removes whitespace characters exclusively from the left side of the input.

        Matches Rust ``TextForgeBuilderMethods::trim_left_side``.
        """
        return self._operation("tls")

    def trim_right_side(self) -> Pipeline:
        """Removes whitespace characters exclusively from the right side of the input.

        Matches Rust ``TextForgeBuilderMethods::trim_right_side``.
        """
        return self._operation("trs")

    def add_to_end(self, text: str | Variable) -> Pipeline:
        """Appends the provided `text` to the end of the input string.

        Matches Rust ``TextForgeBuilderMethods::add_to_end``.
        """
        return self._operation("ate", _text(text, "text"))

    def add_to_beginning(self, text: str | Variable) -> Pipeline:
        """Inserts the provided `text` at the beginning of the input string.

        Matches Rust ``TextForgeBuilderMethods::add_to_beginning``.
        """
        return self._operation("atb", _text(text, "text"))

    def delete_first(self) -> Pipeline:
        """Removes the first character of the input string.

        Matches Rust ``TextForgeBuilderMethods::delete_first``.
        """
        return self._operation("dlf")

    def delete_last(self) -> Pipeline:
        """Removes the last character of the input string.

        Matches Rust ``TextForgeBuilderMethods::delete_last``.
        """
        return self._operation("dll")

    def delete_after(self, index: int | str | Variable) -> Pipeline:
        """Removes all characters after the provided `index`, keeping the content from
        `0..=index`.

        Matches Rust ``TextForgeBuilderMethods::delete_after``.
        """
        return self._operation("dla", _numeric(index, "index"))

    def delete_before(self, index: int | str | Variable) -> Pipeline:
        """Removes all characters before the provided `index`, keeping the content from
        `index..`.

        Matches Rust ``TextForgeBuilderMethods::delete_before``.
        """
        return self._operation("dlb", _numeric(index, "index"))

    def delete_chunk(
        self, start_index: int | str | Variable, end_index: int | str | Variable
    ) -> Pipeline:
        """Removes all characters between `start_index` and `end_index` (inclusive),
        effectively slicing out that segment from the input string.

        Matches Rust ``TextForgeBuilderMethods::delete_chunk``.
        """
        return self._operation(
            "dlc", _numeric(start_index, "start_index"), _numeric(end_index, "end_index")
        )

    def replace_all_with(
        self, pattern: str | Variable, text_to_replace: str | Variable
    ) -> Pipeline:
        """Replaces all occurrences of `pattern` with `text_to_replace`.

        Matches Rust ``TextForgeBuilderMethods::replace_all_with``.
        """
        return self._operation(
            "raw", _text(pattern, "pattern"), _text(text_to_replace, "text_to_replace")
        )

    def replace_first_with(
        self, pattern: str | Variable, text_to_replace: str | Variable
    ) -> Pipeline:
        """Replaces only the first occurrence of `pattern` with `text_to_replace`.

        Matches Rust ``TextForgeBuilderMethods::replace_first_with``.
        """
        return self._operation(
            "rfw", _text(pattern, "pattern"), _text(text_to_replace, "text_to_replace")
        )

    def replace_last_with(
        self, pattern: str | Variable, text_to_replace: str | Variable
    ) -> Pipeline:
        """Replaces only the last occurrence of `pattern` with `text_to_replace`.

        Matches Rust ``TextForgeBuilderMethods::replace_last_with``.
        """
        return self._operation(
            "rlw", _text(pattern, "pattern"), _text(text_to_replace, "text_to_replace")
        )

    def replace_nth_with(
        self, pattern: str | Variable, text_to_replace: str | Variable, index: int | str | Variable
    ) -> Pipeline:
        """Replaces the nth occurrence (0-based) of `pattern` with `text_to_replace`. If the
        index does not exist, no changes occur.

        Matches Rust ``TextForgeBuilderMethods::replace_nth_with``.
        """
        return self._operation(
            "rnw",
            _text(pattern, "pattern"),
            _text(text_to_replace, "text_to_replace"),
            _numeric(index, "index"),
        )

    def replace_count_with(
        self, pattern: str | Variable, text_to_replace: str | Variable, count: int | str | Variable
    ) -> Pipeline:
        """Replaces up to count occurrences of `pattern` with `text_to_replace`, scanning from
        left to right.

        Matches Rust ``TextForgeBuilderMethods::replace_count_with``.
        """
        return self._operation(
            "rcw",
            _text(pattern, "pattern"),
            _text(text_to_replace, "text_to_replace"),
            _numeric(count, "count"),
        )

    def rotate_left(self, times: int | str | Variable) -> Pipeline:
        """Rotates the characters of the input to the left `times` positions.

        Matches Rust ``TextForgeBuilderMethods::rotate_left``.
        """
        return self._operation("rtl", _numeric(times, "times"))

    def rotate_right(self, times: int | str | Variable) -> Pipeline:
        """Rotates the characters of the input to the right `times` positions.

        Matches Rust ``TextForgeBuilderMethods::rotate_right``.
        """
        return self._operation("rtr", _numeric(times, "times"))

    def repeat(self, times: int | str | Variable) -> Pipeline:
        """Repeats the entire input string `times` times.

        Matches Rust ``TextForgeBuilderMethods::repeat``.
        """
        return self._operation("rpt", _numeric(times, "times"))

    def select(
        self, start_index: int | str | Variable, end_index: int | str | Variable
    ) -> Pipeline:
        """Extracts a substring from `start_index` to `end_index` (inclusive).

        Matches Rust ``TextForgeBuilderMethods::select``.
        """
        return self._operation(
            "slt", _numeric(start_index, "start_index"), _numeric(end_index, "end_index")
        )

    def to_uppercase_all(self) -> Pipeline:
        """Converts all characters of the input string to uppercase.

        Matches Rust ``TextForgeBuilderMethods::to_uppercase_all``.
        """
        return self._operation("tua")

    def to_lowercase_all(self) -> Pipeline:
        """Converts all characters of the input string to lowercase.

        Matches Rust ``TextForgeBuilderMethods::to_lowercase_all``.
        """
        return self._operation("tla")

    def to_ascii(self) -> Pipeline:
        """Removes the accents and other modifiers of Latin letters (`á` → `a`, `ø` → `o`) and
        expands Latin ligatures (`æ` → `ae`, `ß` → `ss`); other characters are left as they
        are (see `docs/ascii-letters.md`).

        Matches Rust ``TextForgeBuilderMethods::to_ascii``.
        """
        return self._operation("tasc")

    def to_uppercase_single(self, index: int | str | Variable) -> Pipeline:
        """Converts only the character at `index` to uppercase. If the index is out of range,
        no character is modified.

        Matches Rust ``TextForgeBuilderMethods::to_uppercase_single``.
        """
        return self._operation("tucs", _numeric(index, "index"))

    def to_lowercase_single(self, index: int | str | Variable) -> Pipeline:
        """Converts only the character at `index` to lowercase. If the index is out of range,
        no character is modified.

        Matches Rust ``TextForgeBuilderMethods::to_lowercase_single``.
        """
        return self._operation("tlcs", _numeric(index, "index"))

    def to_uppercase_chunk(
        self, start_index: int | str | Variable, end_index: int | str | Variable
    ) -> Pipeline:
        """Converts a substring between `start_index` and `end_index` (inclusive) to uppercase.
        Returns an error if the indices are invalid.

        Matches Rust ``TextForgeBuilderMethods::to_uppercase_chunk``.
        """
        return self._operation(
            "tucc", _numeric(start_index, "start_index"), _numeric(end_index, "end_index")
        )

    def to_lowercase_chunk(
        self, start_index: int | str | Variable, end_index: int | str | Variable
    ) -> Pipeline:
        """Converts a substring between `start_index` and `end_index` (inclusive) to lowercase.
        Returns an error if the indices are invalid.

        Matches Rust ``TextForgeBuilderMethods::to_lowercase_chunk``.
        """
        return self._operation(
            "tlcc", _numeric(start_index, "start_index"), _numeric(end_index, "end_index")
        )

    def capitalize_first_word(self) -> Pipeline:
        """Capitalizes the first word of the input string. A 'word' is defined as the first
        contiguous sequence of non-whitespace characters.

        Matches Rust ``TextForgeBuilderMethods::capitalize_first_word``.
        """
        return self._operation("cfw")

    def capitalize_last_word(self) -> Pipeline:
        """Capitalizes the last word of the input string.

        Matches Rust ``TextForgeBuilderMethods::capitalize_last_word``.
        """
        return self._operation("clw")

    def split_select(self, pattern: str | Variable, index: int | str | Variable) -> Pipeline:
        """Splits the input string using `pattern` and selects the part at `index`. If the
        index does not exist, returns an empty string.

        Matches Rust ``TextForgeBuilderMethods::split_select``.
        """
        return self._operation("sslt", _text(pattern, "pattern"), _numeric(index, "index"))

    def capitalize_chunk(
        self, start_index: int | str | Variable, end_index: int | str | Variable
    ) -> Pipeline:
        """Capitalizes the substring between `start_index` and `end_index` (inclusive). Returns
        an error if the indices are invalid.

        Matches Rust ``TextForgeBuilderMethods::capitalize_chunk``.
        """
        return self._operation(
            "ctc", _numeric(start_index, "start_index"), _numeric(end_index, "end_index")
        )

    def capitalize_range(
        self, start_index: int | str | Variable, end_index: int | str | Variable
    ) -> Pipeline:
        """Capitalizes all characters in `input` from `start_index` (inclusive) to `end_index`
        (exclusive). If the indices are invalid, an `TextForgeError` is returned at
        build-time.

        Matches Rust ``TextForgeBuilderMethods::capitalize_range``.
        """
        return self._operation(
            "ctr", _numeric(start_index, "start_index"), _numeric(end_index, "end_index")
        )

    def capitalize_single_word(self, index: int | str | Variable) -> Pipeline:
        """Capitalizes the word located at the given `index` in `input`. Words are delimited
        according to Unicode whitespace rules.

        Matches Rust ``TextForgeBuilderMethods::capitalize_single_word``.
        """
        return self._operation("cts", _numeric(index, "index"))

    def to_url_encoded(self) -> Pipeline:
        """Converts the entire `input` string into its URL-encoded form according to RFC 3986
        percent-encoding rules.

        Matches Rust ``TextForgeBuilderMethods::to_url_encoded``.
        """
        return self._operation("urle")

    def to_url_decoded(self) -> Pipeline:
        """Decodes a URL-encoded string into its normal representation. Invalid percent-encoded
        sequences remain unchanged.

        Matches Rust ``TextForgeBuilderMethods::to_url_decoded``.
        """
        return self._operation("urld")

    def to_reverse(self) -> Pipeline:
        """Reverses all characters in the input string.

        Matches Rust ``TextForgeBuilderMethods::to_reverse``.
        """
        return self._operation("rev")

    def split_characters(self) -> Pipeline:
        """Splits the entire input string into individual characters separated by spaces.
        Grapheme clusters are preserved (Unicode-aware).

        Matches Rust ``TextForgeBuilderMethods::split_characters``.
        """
        return self._operation("splc")

    def to_html_escaped(self) -> Pipeline:
        """Escapes HTML special characters such as `<`, `>`, `'`, `'`, `&`. Useful for
        preventing HTML injection or rendering raw text.

        Matches Rust ``TextForgeBuilderMethods::to_html_escaped``.
        """
        return self._operation("htmle")

    def to_html_unescaped(self) -> Pipeline:
        """Converts HTML escaped entities back into their literal characters. Example: `'&lt;'
        → '<'`

        Matches Rust ``TextForgeBuilderMethods::to_html_unescaped``.
        """
        return self._operation("htmlu")

    def to_json_escaped(self) -> Pipeline:
        """Escapes JSON characters of `string``

        Matches Rust ``TextForgeBuilderMethods::to_json_escaped``.
        """
        return self._operation("jsone")

    def to_json_unescaped(self) -> Pipeline:
        """Unescapes JSON characters of `string``

        Matches Rust ``TextForgeBuilderMethods::to_json_unescaped``.
        """
        return self._operation("jsonu")

    def insert(self, index: int | str | Variable, text_to_insert: str | Variable) -> Pipeline:
        """Inserts `text` after `index` of `string`

        Matches Rust ``TextForgeBuilderMethods::insert``.
        """
        return self._operation(
            "ins", _numeric(index, "index"), _text(text_to_insert, "text_to_insert")
        )

    def to_lowercase_word(self, index: int | str | Variable) -> Pipeline:
        """Lowercases a single word of `string`

        Matches Rust ``TextForgeBuilderMethods::to_lowercase_word``.
        """
        return self._operation("tlcw", _numeric(index, "index"))

    def to_uppercase_word(self, index: int | str | Variable) -> Pipeline:
        """Uppercases a single word of `string`

        Matches Rust ``TextForgeBuilderMethods::to_uppercase_word``.
        """
        return self._operation("tucw", _numeric(index, "index"))

    def join_to_kebab_case(self) -> Pipeline:
        """If `input` is a string whose words are separated by spaces, join `input` as a
        lowercased kebab-case string

        Matches Rust ``TextForgeBuilderMethods::join_to_kebab_case``.
        """
        return self._operation("jkbc")

    def join_to_snake_case(self) -> Pipeline:
        """If `input` is a string whose words are separated by spaces, join `input` as a
        lowercased snake_case string

        Matches Rust ``TextForgeBuilderMethods::join_to_snake_case``.
        """
        return self._operation("jsnc")

    def join_to_camel_case(self) -> Pipeline:
        """If `input` is a string whose words are separated by spaces, join `input` as a
        camelCase string

        Matches Rust ``TextForgeBuilderMethods::join_to_camel_case``.
        """
        return self._operation("jcmc")

    def join_to_pascal_case(self) -> Pipeline:
        """If `input` is a string whose words are separated by spaces, join `input` as a
        camelCase string

        Matches Rust ``TextForgeBuilderMethods::join_to_pascal_case``.
        """
        return self._operation("jpsc")

    def pad_left(self, text: str | Variable, times: int | str | Variable) -> Pipeline:
        """Repeats `text` characters until `max_len` is reached, and then insert the result at
        the start of `input`

        Matches Rust ``TextForgeBuilderMethods::pad_left``.
        """
        return self._operation("padl", _text(text, "text"), _numeric(times, "times"))

    def pad_right(self, text: str | Variable, times: int | str | Variable) -> Pipeline:
        """Repeats `text` characters until `max_len` is reached, and then insert the result at
        the end of `input`

        Matches Rust ``TextForgeBuilderMethods::pad_right``.
        """
        return self._operation("padr", _text(text, "text"), _numeric(times, "times"))

    def remove_whitespace(self) -> Pipeline:
        """Removes all whitespaces in `input`

        Matches Rust ``TextForgeBuilderMethods::remove_whitespace``.
        """
        return self._operation("rmws")

    def delete_single(self, index: int | str | Variable) -> Pipeline:
        """Delete's a single character specified by `index` in `input`

        Matches Rust ``TextForgeBuilderMethods::delete_single``.
        """
        return self._operation("dls", _numeric(index, "index"))

    def extract_matches_joined(
        self, pattern: str | Variable, separator: str | Variable
    ) -> Pipeline:
        """Extract all non-overlapping matches in input and join them with a separator,
        discarding the rest of the `input`

        Matches Rust ``TextForgeBuilderMethods::extract_matches_joined``.
        """
        return self._operation("emj", _text(pattern, "pattern"), _text(separator, "separator"))

    def val(self, var_name: str | Variable, var_value: str | int | Variable) -> Pipeline:
        """Store's an Immutable Variable in GlobalExecutionContext

        Matches Rust ``TextForgeBuilderMethods::val``.
        """
        return self._operation("val", _text(var_name, "var_name"), _value(var_value, "var_value"))

    def var(self, var_name: str | Variable, var_value: str | int | Variable) -> Pipeline:
        """Store's an mutable Variable in GlobalExecutionContext

        Matches Rust ``TextForgeBuilderMethods::var``.
        """
        return self._operation("var", _text(var_name, "var_name"), _value(var_value, "var_value"))

    def mut_var(self, var_name: str | Variable, var_value: str | int | Variable) -> Pipeline:
        """Change the mutable variable `var_name` (`mutv {name} = {value};`).

        Matches Rust ``TextForgeBuilderMethods::mut_var``.
        """
        return self._operation("mutv", _text(var_name, "var_name"), _value(var_value, "var_value"))

    def eval(self, expr: str | Variable, var_name: str | Variable) -> Pipeline:
        """Evaluate `expr` and store the result in `var_name` (`eval {expression} in {name};`).

        Matches Rust ``TextForgeBuilderMethods::eval``.
        """
        return self._operation("eval", _text(expr, "expr"), _text(var_name, "var_name"))

    def iter(
        self, times: int | str | Variable, inner: Pipeline | Instruction | Variable
    ) -> Pipeline:
        """Run `inner` `times` times (`iter {times} times {instruction};`); `__COUNTER__` holds
        the iteration, from 0.

        Matches Rust ``TextForgeBuilderMethods::iter``.
        """
        return self._operation("iter", _numeric(times, "times"), _instruction(inner, "inner"))

    def on_line(self, line: int | str | Variable, inner: Pipeline | Instruction) -> Pipeline:
        """Apply one instruction to a single line (base 0). The instruction receives only the
        line content, without its terminator, so its indices are relative to the line. The
        terminator is preserved and the result may contain any number of lines. See
        `docs/on-instructions.md`.

        Matches Rust ``TextForgeBuilderMethods::on_line``.
        """
        return self._operation("onln", _numeric(line, "line"), _token(inner, "inner"))

    def on_chunk(
        self,
        start_index: int | str | Variable,
        end_index: int | str | Variable,
        inner: Pipeline | Instruction,
    ) -> Pipeline:
        """Apply one instruction to characters `start..=end` (base 0). The instruction receives
        only that chunk, so its indices are relative to it. An `end` past the last character
        is clamped, as in `delete_chunk`.

        Matches Rust ``TextForgeBuilderMethods::on_chunk``.
        """
        return self._operation(
            "onck",
            _numeric(start_index, "start_index"),
            _numeric(end_index, "end_index"),
            _token(inner, "inner"),
        )

    def on_line_interval(
        self,
        start_line: int | str | Variable,
        end_line: int | str | Variable,
        inner: Pipeline | Instruction,
    ) -> Pipeline:
        """Apply one instruction to lines `start..=end` (base 0) as one block. The block keeps
        its inner terminators; the terminator of the last selected line is preserved outside
        it. The result may change the line count.

        Matches Rust ``TextForgeBuilderMethods::on_line_interval``.
        """
        return self._operation(
            "onlni",
            _numeric(start_line, "start_line"),
            _numeric(end_line, "end_line"),
            _token(inner, "inner"),
        )

    def try_ignore(self, inner: Pipeline | Instruction) -> Pipeline:
        """Run one instruction and, if it fails, skip it (`tryi {instruction};`). When the
        instruction fails, the pipeline continues with the text and the variables as they
        were before it; a safety limit is never ignored. The debug methods show each ignored
        error. See `Tryi`.

        Matches Rust ``TextForgeBuilderMethods::try_ignore``.
        """
        return self._operation("tryi", _token(inner, "inner"))

    def pipeline_join(self, path: str | Variable) -> Pipeline:
        """Run a whole pipeline from another file (text or bytecode) on the current text, in a
        new execution context, and continue with its result. The path is a literal, relative
        to the working directory; the file is loaded when the pipeline is built. See `Ppjn`.

        Matches Rust ``TextForgeBuilderMethods::pipeline_join``.
        """
        return self._operation("ppjn", _text(path, "path"))

    def write_to_file(self, path: str | Variable) -> Pipeline:
        """Write the current text to a file and keep it unchanged. The file is replaced
        atomically; missing directories are an error. The path may use `{{ }}`/`[[ ]]`
        interpolation. See `docs/file-instructions.md`.

        Matches Rust ``TextForgeBuilderMethods::write_to_file``.
        """
        return self._operation("wtf", _text(path, "path"))

    def append_file(self, path: str | Variable) -> Pipeline:
        """Append the contents of a UTF-8 file to the end of the text.

        Matches Rust ``TextForgeBuilderMethods::append_file``.
        """
        return self._operation("apf", _text(path, "path"))

    def prepend_file(self, path: str | Variable) -> Pipeline:
        """Prepend the contents of a UTF-8 file to the beginning of the text.

        Matches Rust ``TextForgeBuilderMethods::prepend_file``.
        """
        return self._operation("ppf", _text(path, "path"))

    def insert_file(self, index: int | str | Variable, path: str | Variable) -> Pipeline:
        """Insert the contents of a UTF-8 file at the start (index 0) or after the character at
        `index` (base 0), with the index rules and the argument order of `insert`. Up to
        0.3.1 the arguments were `(path, index)`.

        Matches Rust ``TextForgeBuilderMethods::insert_file``.
        """
        return self._operation("inf", _numeric(index, "index"), _text(path, "path"))

    def remove_pattern(self, pattern: str | Variable) -> Pipeline:
        """Remove every match of the regular expression `pattern`.

        Matches Rust ``TextForgeBuilderMethods::remove_pattern``.
        """
        return self._operation("rmp", _text(pattern, "pattern"))

    def end(self) -> Pipeline:
        """Stop the pipeline here (inside a block or loop, stop that block or loop).

        Matches Rust ``TextForgeBuilderMethods::end``.
        """
        return self._operation("end")

    # END GENERATED BUILDER METHODS

    def add(self, name: str, *arguments: Argument) -> Pipeline:
        """Low-level mnemonic escape hatch; prefer named fluent methods for normal use."""
        return self._operation(name, *arguments)

    def block(self, name: str, body: Pipeline) -> Pipeline:
        """Define a reusable block without consuming or modifying its body."""
        if not isinstance(name, str):
            raise TypeError("name must be str")
        if not isinstance(body, Pipeline):
            raise TypeError("body must be a Pipeline")
        return self._append(_Group("block", name, body))

    def contains_each(self, pattern: str, body: Pipeline) -> Pipeline:
        """Re-evaluate containment before each child, as in the portable Rust API."""
        if not isinstance(pattern, str):
            raise TypeError("pattern must be str")
        if not isinstance(body, Pipeline):
            raise TypeError("body must be a Pipeline")
        return self._append(_Group("contains_each", pattern, body))

    def block_assoc(self, block_name: str, f: PipelineBody) -> Pipeline:
        """Define a block using a subplan or a callback returning a subplan.

        Mirrors the Rust block builder; callbacks run once during construction.

        >>> Pipeline().block_assoc("suffix", lambda b: b.add_to_end("!")).call_block(
        ...     "suffix"
        ... ).compile()("é")
        'é!'
        """
        return self.block(block_name, _body(f))

    def if_do_contains_each(self, value: str, f: PipelineBody) -> Pipeline:
        """Check containment before each child, following the Rust conditional builder.

        >>> Pipeline().if_do_contains_each(
        ...     "x", lambda b: b.remove_pattern("x").add_to_end("skipped")
        ... ).compile()("x")
        ''
        """
        return self.contains_each(value, _body(f))

    def call_block(self, block_name: str) -> Pipeline:
        """Call a block, following Rust ``TextForgeBlockMethods::call_block``."""
        if not isinstance(block_name, str):
            raise TypeError("block_name must be str")
        return self._operation("cblk", block_name)

    def _lower(self) -> _native.Plan:
        plan = _native.Plan()
        for node in self._nodes:
            if isinstance(node, Instruction):
                plan.add(node)
            elif isinstance(node, _ReplaceMapDefinition):
                plan.define_replace_map(node.name, node.rules)
            elif node.kind == "block":
                plan.block(node.value, node.body._lower())
            else:
                plan.contains_each(node.value, node.body._lower())
        return plan

    def compile(self) -> CompiledPipeline:
        """Validate atomically and create an executable with fresh context per call."""
        return self._lower().compile()

    def push_token(self, instruction: Instruction) -> Pipeline:
        """Append an owned description, corresponding to Rust's push_token."""
        if not isinstance(instruction, Instruction):
            raise TypeError("instruction must be an Instruction")
        return self._append(instruction)

    def build(self, processor: Processor | None = None) -> str:
        """Validate/register this reusable plan; return a new pipeline ID each time.

        create_pipeline() binds a processor; standalone plans must supply one.
        """
        target = processor if processor is not None else self._processor
        if target is None:
            raise ValueError("build requires a processor; use processor.create_pipeline()")
        return target.register(self)


PipelineBody: TypeAlias = Pipeline | Callable[[Pipeline], Pipeline]


def _body(value: PipelineBody) -> Pipeline:
    if isinstance(value, Pipeline):
        return value
    if not callable(value):
        raise TypeError("body must be a Pipeline or a callback returning a Pipeline")
    result = value(Pipeline())
    if not isinstance(result, Pipeline):
        raise TypeError("body callback must return a Pipeline; fluent edits return new plans")
    return result


def get_var(var_name: str) -> Variable:
    """Reference a context variable, following the Rust ``get_var`` helper.

    >>> Pipeline().val("n", 2).repeat(get_var("n")).compile()("é")
    'éé'
    """
    return Variable(var_name)
