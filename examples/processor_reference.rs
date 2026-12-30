//! Independent processor/error oracle. Run scripts/generate_processor_reference.py.
//! Production adapters never enable test-reference or use core internals.
use textforge::api::validation::{self, ValidationReport};
use textforge::api::{
    TextForgeBuilderMethods,
    portable::{self, Argument, BindingError, ErrorStage, InstructionSpec, PipelinePlan},
    processor::{TextForgeProcessor, TextForgeProcessorMethods},
};
use textforge::errors::TextForgeError;

fn hex(text: &str) -> String {
    text.as_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect()
}
/// Every field the Python exception carries, from a portable or a core error.
struct Fields {
    code: u16,
    stage: ErrorStage,
    message: String,
    instruction: String,
    input: String,
    kind: String,
    cause: Option<String>,
    hint: Option<String>,
    ignorable: bool,
    report: String,
}
impl From<BindingError> for Fields {
    fn from(e: BindingError) -> Self {
        Fields {
            code: e.code,
            stage: e.stage,
            message: e.message,
            instruction: e.instruction,
            input: e.input,
            kind: e.details.kind.clone(),
            cause: e.details.cause.clone(),
            hint: e.details.hint.clone(),
            ignorable: e.details.ignorable,
            report: e.details.report.clone(),
        }
    }
}
fn optional(value: &Option<String>) -> String {
    value.as_deref().map_or_else(|| "-".to_owned(), hex)
}
fn record<E: Into<Fields>>(name: &str, result: Result<String, E>) {
    match result.map_err(Into::into) {
        Ok(text) => println!("REF\t{name}\tok\t{}", hex(&text)),
        Err(e) => println!(
            "REF\t{name}\terror\t{}\t{:?}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
            e.code,
            e.stage,
            hex(&e.message),
            hex(&e.instruction),
            hex(&e.input),
            hex(&e.kind),
            optional(&e.cause),
            optional(&e.hint),
            e.ignorable,
            hex(&e.report),
        ),
    }
}
/// The fields `BindingError` takes from a core error (independently of the adapter).
fn core_error(stage: ErrorStage, e: TextForgeError) -> Fields {
    Fields {
        stage,
        code: e.error_code.get_error_code(),
        message: e.error_code.message().to_string(),
        kind: e.error_code.name().to_owned(),
        cause: e.cause().map(str::to_owned),
        hint: e.error_code.hint().map(str::to_owned),
        ignorable: e.is_ignorable(),
        report: e.report().color(false).to_string(),
        instruction: e.instruction.into_owned(),
        input: e.input.into_owned(),
    }
}
/// One line per diagnostic, from the core report (independently of the portable one).
fn report_text(report: &ValidationReport) -> String {
    let optional = |value: Option<usize>| value.map_or("-".to_owned(), |n| n.to_string());
    let mut text = format!("{} {}\n", report.is_valid(), report.instructions);
    for item in &report.diagnostics {
        text += &format!(
            "{}|{}|{}|{}|{}|{}|{}\n",
            item.severity,
            optional(item.line),
            optional(item.instruction),
            item.error.error_code.get_error_code(),
            item.error.error_code.name(),
            item.error.error_code.message(),
            item.error.instruction,
        );
    }
    text
}
/// Pipelines written as text, shared with Python through the fixture itself.
const VALIDATED: [(&str, &str); 6] = [
    ("clean", "tua;\nate <<count \"a\">>;\n"),
    (
        "problems",
        "// é\nnope;\nraw '(' 'x';\nate '{{m}}';\nate <<cuont \"a\">>;\nate <<count>>;\n",
    ),
    (
        "order",
        "ate '{{n}}';\nvar n = 1;\nval a = 1;\nval a = 2;\n",
    ),
    ("expressions", "ate '[[ 1 + ]]';\nate '[[ 1 / 0 ]]';\n"),
    ("warnings", "end;\ntua;\n"),
    ("empty", ""),
];
/// `<<function>>` calls and booleans, run on [`CALLS_INPUT`].
const CALLS: [(&str, &str); 14] = [
    ("count", "<<count \"a\">>"),
    ("nested", "<<getck 0 <<findpt \",\">>>>"),
    ("line", "<<getln 1>>"),
    ("group", "<<getgp \"(b)(é)\" 2>>"),
    ("predicate", "<<has \"é\">>"),
    ("no_match", "<<findpt \"zzz\">>"),
    ("expression", "[[ <<count \"a\">> + 3 ]]"),
    ("boolean", "[[ 1 < 2 ]]"),
    ("escaped", "\\<<count>>"),
    ("not_a_call", "<< x >>"),
    ("unknown", "<<cuont \"a\">>"),
    ("arity", "<<count>>"),
    ("type_error", "[[ 1 && true ]]"),
    ("missing_line", "<<getln 9>>"),
];
const CALLS_INPUT: &str = "a,bé\nsecond a";

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let dir = std::path::PathBuf::from(
        std::env::args()
            .nth(1)
            .ok_or("expected temporary directory")?,
    );
    let mut core = TextForgeProcessor::new();
    let id = core
        .create_pipeline()
        .add_to_beginning("🍌")?
        .add_to_end("é")?
        .build()?;
    for (name, input) in [("unicode", "e\u{301}\0"), ("empty", "")] {
        record(
            name,
            core.process_all(&id, input)
                .map_err(|e| core_error(ErrorStage::Execution, e)),
        );
    }
    record(
        "missing_id",
        core.process_all("missing", "x")
            .map_err(|e| core_error(ErrorStage::Execution, e)),
    );
    record(
        "missing_snapshot",
        core.get_transform_vec("missing")
            .map(|v| v.len().to_string())
            .map_err(|e| core_error(ErrorStage::Execution, e)),
    );
    record(
        "missing_remove",
        core.remove_transform("missing")
            .map(|()| String::new())
            .map_err(|e| core_error(ErrorStage::Execution, e)),
    );
    let missing_var = core
        .create_pipeline()
        .repeat(textforge::api::get_var("missing"))?
        .build()?;
    record(
        "missing_variable",
        core.process_all(&missing_var, "é")
            .map_err(|e| core_error(ErrorStage::Execution, e)),
    );
    let invalid_regex = core.create_pipeline().remove_pattern("[")?.build()?;
    record(
        "invalid_regex",
        core.process_all(&invalid_regex, "é")
            .map_err(|e| core_error(ErrorStage::Execution, e)),
    );
    let mut plan = PipelinePlan::new();
    record(
        "unknown",
        plan.add(InstructionSpec::new("unknown".into(), vec![]))
            .map(|()| String::new()),
    );
    plan.add(InstructionSpec::new("atb".into(), vec![]))?;
    record("arity", plan.compile().map(|_| String::new()));
    let mut typed = PipelinePlan::new();
    typed.add(InstructionSpec::new(
        "atb".into(),
        vec![Argument::Number(1)],
    ))?;
    record("parameter_type", typed.compile().map(|_| String::new()));
    let text_path = dir.join("pipeline.textforge");
    std::fs::write(&text_path, "")?;
    core.write_pipeline_to_file(&id, &text_path)?;
    record(
        "persistence_missing",
        core.write_pipeline_to_file("missing", &text_path)
            .map(|()| String::new())
            .map_err(|e| core_error(ErrorStage::Persistence, e)),
    );
    let restored = core.get_pipeline_from_file(&text_path)?;
    record(
        "text_roundtrip",
        core.process_all(&restored, "x")
            .map_err(|e| core_error(ErrorStage::Execution, e)),
    );
    let byte_path = dir.join("pipeline.textforgebc");
    std::fs::write(&byte_path, "")?;
    core.write_to_bytecode_file(&id, &byte_path)?;
    let restored = core.read_from_bytecode_file(&byte_path)?;
    record(
        "bytecode_roundtrip",
        core.process_all(&restored, "x")
            .map_err(|e| core_error(ErrorStage::Execution, e)),
    );
    let options = textforge::api::TextBufferOptions::new(1, &dir);
    record(
        "buffered",
        core.process_all_buffered(&id, textforge::api::TextBuffer::from_text("x", options)?)
            .and_then(|b| b.into_string())
            .map_err(|e| core_error(ErrorStage::Execution, e)),
    );
    let mut watchers = textforge::watchers::WatcherList::new();
    watchers.set_watcher(
        "size",
        textforge::watchers::default_watchers::current_len_chars,
    );
    watchers.schedule_watcher("size", textforge::watchers::ExecutionWindows::All)?;
    let report = dir.join("report.json");
    record(
        "watched",
        core.process_all_with_watchers(&id, "x", &mut watchers, &report)
            .map_err(|e| core_error(ErrorStage::Execution, e)),
    );
    record::<Fields>("report", Ok(std::fs::read_to_string(report)?));
    let mut observers = portable::Observers::new();
    observers.set(
        "bad".into(),
        Box::new(|_: portable::Observation| Err("ValueError: boom".into())),
    );
    observers.schedule_all("bad")?;
    let mut processor = portable::PortableProcessor::new();
    let id = processor.add_transform(vec![InstructionSpec::new(
        "atb".into(),
        vec![Argument::Text("🍌".into())],
    )])?;
    record(
        "callback_error",
        processor.process_all_with_watchers(
            &id,
            "x",
            &mut observers,
            &portable::FilePath::from_text(
                dir.join("failed.json")
                    .to_str()
                    .ok_or("temporary path is not Unicode")?
                    .to_owned(),
            ),
        ),
    );
    record(
        "builtin_error",
        observers
            .set_builtin("x".into(), "missing")
            .map(|()| String::new()),
    );
    let mut sent = false;
    let options = portable::BufferOptions {
        memory_threshold: 1,
        spill_directory: portable::FilePath::from_text(
            dir.to_str()
                .ok_or("temporary path is not Unicode")?
                .to_owned(),
        ),
    };
    record(
        "invalid_utf8",
        portable::PortableBuffer::from_reader(
            Box::new(move |_| {
                if sent {
                    Ok(vec![])
                } else {
                    sent = true;
                    Ok(vec![0xff])
                }
            }),
            options,
        )
        .map(|_| String::new()),
    );
    for (name, source) in VALIDATED {
        record::<Fields>(&format!("validate_source_{name}"), Ok(source.to_owned()));
        let report = validation::validate_text(source, None);
        record::<Fields>(&format!("validate_{name}"), Ok(report_text(&report)));
    }
    let first = validation::validate_text("raw '(' 'x';", None)
        .diagnostics
        .remove(0);
    record::<Fields>(
        "validate_details",
        Err(core_error(ErrorStage::Validation, first.error)),
    );
    let registered = core.create_pipeline().add_to_end("{{missing}}")?.build()?;
    record::<Fields>(
        "validate_registered",
        Ok(report_text(&core.validate_pipeline(&registered)?)),
    );
    record(
        "validate_missing_id",
        core.validate_pipeline("missing")
            .map(|report| report_text(&report))
            .map_err(|e| core_error(ErrorStage::Execution, e)),
    );
    record::<Fields>("call_input", Ok(CALLS_INPUT.to_owned()));
    for (name, call) in CALLS {
        record::<Fields>(&format!("call_source_{name}"), Ok(call.to_owned()));
        // Calls are checked by build(), before any text is processed.
        let (stage, result) = match core.create_pipeline().add_to_end(call)?.build() {
            Ok(id) => (ErrorStage::Execution, core.process_all(&id, CALLS_INPUT)),
            Err(e) => (ErrorStage::Validation, Err(e)),
        };
        record(
            &format!("call_{name}"),
            result.map_err(|e| core_error(stage, e)),
        );
    }
    let boolean = core
        .create_pipeline()
        .delete_single("<<findpt \"zzz\">>")?
        .build()?;
    record(
        "boolean_in_number",
        core.process_all(&boolean, "abc")
            .map_err(|e| core_error(ErrorStage::Execution, e)),
    );
    // BEGIN GENERATED LINE ERROR ORACLE
    {
        let mut native = TextForgeProcessor::new();
        let id = native.create_pipeline().append_line("x\ny")?.build()?;
        record(
            "line_append_line_multiline",
            native
                .process_all(&id, "a\nb")
                .map_err(|error| core_error(ErrorStage::Execution, error)),
        );
    }
    {
        let mut native = TextForgeProcessor::new();
        let id = native.create_pipeline().prepend_line("x\ny")?.build()?;
        record(
            "line_prepend_line_multiline",
            native
                .process_all(&id, "a\nb")
                .map_err(|error| core_error(ErrorStage::Execution, error)),
        );
    }
    {
        let mut native = TextForgeProcessor::new();
        let id = native.create_pipeline().insert_line(1, "x\ny")?.build()?;
        record(
            "line_insert_line_multiline",
            native
                .process_all(&id, "a\nb")
                .map_err(|error| core_error(ErrorStage::Execution, error)),
        );
    }
    {
        let mut native = TextForgeProcessor::new();
        let id = native.create_pipeline().replace_line(1, "x\ny")?.build()?;
        record(
            "line_replace_line_multiline",
            native
                .process_all(&id, "a\nb")
                .map_err(|error| core_error(ErrorStage::Execution, error)),
        );
    }
    {
        let mut native = TextForgeProcessor::new();
        let id = native.create_pipeline().keep_lines_matching("[")?.build()?;
        record(
            "line_keep_lines_matching_regex",
            native
                .process_all(&id, "a\nb")
                .map_err(|error| core_error(ErrorStage::Execution, error)),
        );
    }
    {
        let mut native = TextForgeProcessor::new();
        let id = native
            .create_pipeline()
            .delete_lines_matching("[")?
            .build()?;
        record(
            "line_delete_lines_matching_regex",
            native
                .process_all(&id, "a\nb")
                .map_err(|error| core_error(ErrorStage::Execution, error)),
        );
    }
    {
        let mut native = TextForgeProcessor::new();
        let id = native.create_pipeline().delete_line(2)?.build()?;
        record(
            "line_delete_line_past_end",
            native
                .process_all(&id, "a\nb")
                .map_err(|error| core_error(ErrorStage::Execution, error)),
        );
    }
    {
        let mut native = TextForgeProcessor::new();
        let id = native.create_pipeline().delete_line(100)?.build()?;
        record(
            "line_delete_line_missing",
            native
                .process_all(&id, "a\nb")
                .map_err(|error| core_error(ErrorStage::Execution, error)),
        );
    }
    {
        let mut native = TextForgeProcessor::new();
        let id = native.create_pipeline().delete_lines_after(2)?.build()?;
        record(
            "line_delete_lines_after_past_end",
            native
                .process_all(&id, "a\nb")
                .map_err(|error| core_error(ErrorStage::Execution, error)),
        );
    }
    {
        let mut native = TextForgeProcessor::new();
        let id = native.create_pipeline().delete_lines_after(100)?.build()?;
        record(
            "line_delete_lines_after_missing",
            native
                .process_all(&id, "a\nb")
                .map_err(|error| core_error(ErrorStage::Execution, error)),
        );
    }
    {
        let mut native = TextForgeProcessor::new();
        let id = native.create_pipeline().delete_lines_before(2)?.build()?;
        record(
            "line_delete_lines_before_past_end",
            native
                .process_all(&id, "a\nb")
                .map_err(|error| core_error(ErrorStage::Execution, error)),
        );
    }
    {
        let mut native = TextForgeProcessor::new();
        let id = native.create_pipeline().delete_lines_before(100)?.build()?;
        record(
            "line_delete_lines_before_missing",
            native
                .process_all(&id, "a\nb")
                .map_err(|error| core_error(ErrorStage::Execution, error)),
        );
    }
    {
        let mut native = TextForgeProcessor::new();
        let id = native.create_pipeline().insert_line(3, "x")?.build()?;
        record(
            "line_insert_line_past_end",
            native
                .process_all(&id, "a\nb")
                .map_err(|error| core_error(ErrorStage::Execution, error)),
        );
    }
    {
        let mut native = TextForgeProcessor::new();
        let id = native.create_pipeline().insert_line(100, "x")?.build()?;
        record(
            "line_insert_line_missing",
            native
                .process_all(&id, "a\nb")
                .map_err(|error| core_error(ErrorStage::Execution, error)),
        );
    }
    {
        let mut native = TextForgeProcessor::new();
        let id = native.create_pipeline().replace_line(2, "x")?.build()?;
        record(
            "line_replace_line_past_end",
            native
                .process_all(&id, "a\nb")
                .map_err(|error| core_error(ErrorStage::Execution, error)),
        );
    }
    {
        let mut native = TextForgeProcessor::new();
        let id = native.create_pipeline().replace_line(100, "x")?.build()?;
        record(
            "line_replace_line_missing",
            native
                .process_all(&id, "a\nb")
                .map_err(|error| core_error(ErrorStage::Execution, error)),
        );
    }
    {
        let mut native = TextForgeProcessor::new();
        let id = native.create_pipeline().select_lines(2, 2)?.build()?;
        record(
            "line_select_lines_past_end",
            native
                .process_all(&id, "a\nb")
                .map_err(|error| core_error(ErrorStage::Execution, error)),
        );
    }
    {
        let mut native = TextForgeProcessor::new();
        let id = native.create_pipeline().select_lines(100, 101)?.build()?;
        record(
            "line_select_lines_missing",
            native
                .process_all(&id, "a\nb")
                .map_err(|error| core_error(ErrorStage::Execution, error)),
        );
    }
    {
        let mut native = TextForgeProcessor::new();
        let id = native.create_pipeline().select_lines(1, 0)?.build()?;
        record(
            "line_select_lines_inverted",
            native
                .process_all(&id, "a\nb")
                .map_err(|error| core_error(ErrorStage::Execution, error)),
        );
    }
    {
        let mut native = TextForgeProcessor::new();
        let id = native
            .create_pipeline()
            .delete_lines_interval(2, 2)?
            .build()?;
        record(
            "line_delete_lines_interval_past_end",
            native
                .process_all(&id, "a\nb")
                .map_err(|error| core_error(ErrorStage::Execution, error)),
        );
    }
    {
        let mut native = TextForgeProcessor::new();
        let id = native
            .create_pipeline()
            .delete_lines_interval(100, 101)?
            .build()?;
        record(
            "line_delete_lines_interval_missing",
            native
                .process_all(&id, "a\nb")
                .map_err(|error| core_error(ErrorStage::Execution, error)),
        );
    }
    {
        let mut native = TextForgeProcessor::new();
        let id = native
            .create_pipeline()
            .delete_lines_interval(1, 0)?
            .build()?;
        record(
            "line_delete_lines_interval_inverted",
            native
                .process_all(&id, "a\nb")
                .map_err(|error| core_error(ErrorStage::Execution, error)),
        );
    }
    // END GENERATED LINE ERROR ORACLE
    Ok(())
}
