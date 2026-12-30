"""Features of TextForge 0.5.0 exposed through the portable API.

Pipeline validation, function calls, booleans and ``to_ascii``. Expected results
come from the Rust oracle (``processor_reference.json``) wherever it has a case.
"""

from __future__ import annotations

import dataclasses
import json
import pickle
from pathlib import Path
from typing import Any

import pytest
from textforge import (
    Diagnostic,
    Instruction,
    Observers,
    Pipeline,
    Processor,
    TextForgeError,
    ValidationReport,
    get_var,
)

ROOT = Path(__file__).resolve().parents[1]
CASES: dict[str, Any] = json.loads(
    (ROOT / "tests/fixtures/processor_reference.json").read_text(encoding="utf-8")
)["cases"]
VALIDATED = [name.removeprefix("validate_source_") for name in CASES if "validate_source_" in name]
CALLS = [name.removeprefix("call_source_") for name in CASES if "call_source_" in name]


def render(report: ValidationReport) -> str:
    """Write a report as the Rust oracle does."""
    lines = [f"{str(report.valid).lower()} {report.instructions}"]
    for item in report.diagnostics:
        line = "-" if item.line is None else item.line
        instruction = "-" if item.instruction is None else item.instruction
        error = item.error
        lines.append(
            f"{item.severity}|{line}|{instruction}|{error.code}|{error.kind}"
            f"|{error.message}|{error.instruction}"
        )
    return "\n".join(lines) + "\n"


def assert_error(error: TextForgeError, case: str) -> None:
    expected = CASES[case]["error"]
    assert {key: getattr(error, key) for key in expected} == expected


def test_reference_has_the_expected_cases() -> None:
    assert len(VALIDATED) == 6
    assert len(CALLS) == 14


@pytest.mark.parametrize("name", VALIDATED)
def test_validate_text_matches_rust(name: str) -> None:
    report = Processor.validate_text(CASES[f"validate_source_{name}"]["ok"])
    assert render(report) == CASES[f"validate_{name}"]["ok"]
    assert report.valid is (not report.errors)
    assert set(report.errors) | set(report.warnings) == set(report.diagnostics)


def test_diagnostics_hold_complete_unraised_errors() -> None:
    (diagnostic,) = Processor.validate_text("raw '(' 'x';").diagnostics
    assert isinstance(diagnostic, Diagnostic)
    assert isinstance(diagnostic.error, TextForgeError)
    assert_error(diagnostic.error, "validate_details")
    assert diagnostic.error.__traceback__ is None
    restored = pickle.loads(pickle.dumps(diagnostic))
    assert (restored.line, restored.error.report) == (1, diagnostic.error.report)
    with pytest.raises(dataclasses.FrozenInstanceError):
        diagnostic.line = 2  # type: ignore[misc]


def test_validate_registered_pipelines() -> None:
    processor = Processor()
    id = processor.create_pipeline().add_to_end("{{missing}}").build()
    assert render(processor.validate_pipeline(id)) == CASES["validate_registered"]["ok"]
    with pytest.raises(TextForgeError) as raised:
        processor.validate_pipeline("missing")
    assert_error(raised.value, "validate_missing_id")


def test_validate_files_and_bytecode_without_running_them(tmp_path: Path) -> None:
    processor = Processor()
    output = tmp_path / "output.txt"
    id = processor.create_pipeline().write_to_file(str(output)).add_to_end("{{nope}}").build()
    text, bytecode = tmp_path / "é.textforge", tmp_path / "é.textforgebc"
    processor.write_pipeline_to_file(id, text)
    processor.write_to_bytecode_file(id, bytecode)

    (from_text,) = Processor.validate_file(text).errors
    (from_file,) = Processor.validate_file(bytecode).errors
    (from_bytes,) = Processor.validate_bytecode(bytecode.read_bytes()).errors
    assert (from_text.line, from_text.error.kind) == (2, "VariableNotFound")
    for item in (from_file, from_bytes):
        assert (item.line, item.instruction, item.error.kind) == (None, 1, "VariableNotFound")
    assert not output.exists()

    assert not Processor.validate_bytecode(b"not bytecode").valid
    with pytest.raises(TextForgeError) as raised:
        Processor.validate_file(tmp_path / "missing.textforge")
    assert raised.value.stage == "persistence"


def test_validate_text_resolves_joined_pipelines_from_base_dir(tmp_path: Path) -> None:
    (tmp_path / "joined.textforge").write_text("tua;\n", encoding="utf-8")
    source = "ppjn 'joined.textforge';\n"
    assert Processor.validate_text(source, tmp_path).valid
    assert Processor.validate_text(source, base_dir=str(tmp_path)).valid
    assert not Processor.validate_text(source, tmp_path / "elsewhere").valid


def test_validation_rejects_wrong_python_types() -> None:
    with pytest.raises(TypeError):
        Processor.validate_text(b"tua;")  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        Processor.validate_bytecode("tua;")  # type: ignore[arg-type]


@pytest.mark.parametrize("name", CALLS)
def test_function_calls_match_rust(name: str) -> None:
    text = CASES["call_input"]["ok"]
    plan = Pipeline().add_to_end(CASES[f"call_source_{name}"]["ok"])
    expected = CASES[f"call_{name}"]
    if "ok" in expected:
        assert plan.compile()(text) == expected["ok"]
        return
    with pytest.raises(TextForgeError) as raised:
        plan.compile()(text)
    assert_error(raised.value, f"call_{name}")


def test_unknown_functions_fail_before_any_text_is_processed() -> None:
    with pytest.raises(TextForgeError) as raised:
        Pipeline().add_to_end("<<nope>>").compile()
    assert raised.value.kind == "FunctionNotFound"


def test_numeric_parameters_accept_calls() -> None:
    plan = Pipeline().on_line('<<findln "^b">>', Pipeline().to_uppercase_all())
    assert plan.compile()("a\nbé\nc") == "a\nBÉ\nc"
    with pytest.raises(TextForgeError) as raised:
        Pipeline().delete_single('<<findpt "zzz">>').compile()("abc")
    assert_error(raised.value, "boolean_in_number")


def test_variables_keep_booleans() -> None:
    plan = Pipeline().val("ok", '<<has "é">>').add_to_end(" [[ ok && 1 < 2 ]]")
    assert plan.compile()("é") == "é true"
    evaluated = Pipeline().eval("1 == 1", "same").add_to_end(get_var("same"))
    assert evaluated.compile()("") == "true"
    # Python booleans stay rejected: the core has no literal boolean parameter.
    with pytest.raises(TypeError):
        Pipeline().val("ok", True)


def test_function_discovery() -> None:
    names = Processor.function_names()
    assert len(names) == len(set(names)) == 20
    for name in names:
        signature = Processor.function_signature(name)
        assert signature is not None and signature.split()[0] == name
    assert Processor.function_signature("cuont") is None


def test_to_ascii_round_trips_through_files(tmp_path: Path) -> None:
    processor = Processor()
    id = processor.create_pipeline().to_ascii().build()
    assert processor.process_all(id, "e\u0301 ß ﬁ Ж") == "e ss fi Ж"
    (described,) = processor.get_transform_vec(id)
    assert (described.name, described.arguments) == ("tasc", ())
    path = tmp_path / "ascii.textforgebc"
    processor.write_to_bytecode_file(id, path)
    assert processor.process_all(processor.read_from_bytecode_file(path), "ção") == "cao"
    assert processor.process_single(Instruction("tasc"), "Æ") == "AE"


def test_line_count_metric_follows_logical_lines(tmp_path: Path) -> None:
    processor = Processor()
    id = processor.create_pipeline().add_to_end("").build()
    observers = Observers()
    observers.set_builtin("lines", "line_count")
    observers.schedule_all("lines")
    report = tmp_path / "report.json"
    processor.process_all_with_watchers(id, "a\rb", observers, report)
    assert '"2"' in report.read_text(encoding="utf-8")
