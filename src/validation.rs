//! Pipeline validation and function discovery: static checks that never run a pipeline.
use super::*;
use crate::paths::FilePath;
use textforge::api::portable::{PortableProcessor, PortableValidation};

/// `(severity, line, instruction, error)`; see `textforge.Diagnostic`.
type DiagnosticValues = (String, Option<u64>, Option<u64>, Py<PyAny>);
/// `(valid, instructions, diagnostics)`; see `textforge.ValidationReport`.
pub(super) type ReportValues = (bool, u64, Vec<DiagnosticValues>);

/// Copies a portable report, turning each problem into a `TextForgeError` value.
pub(super) fn report_values(py: Python<'_>, report: PortableValidation) -> ReportValues {
    let diagnostics = report
        .diagnostics
        .into_iter()
        .map(|diagnostic| {
            let severity = diagnostic.severity.to_string();
            let problem = error(py, diagnostic.error).into_value(py).into_any();
            (severity, diagnostic.line, diagnostic.instruction, problem)
        })
        .collect();
    (report.valid, report.instructions, diagnostics)
}

/// Python: `Processor.validate_text("tua;")`.
#[pyfunction]
#[pyo3(signature = (source, base_dir=None))]
pub(super) fn validate_text(
    py: Python<'_>,
    source: &str,
    base_dir: Option<&FilePath>,
) -> ReportValues {
    let base_dir = base_dir.map(|path| &path.inner);
    let report = py.detach(|| PortableProcessor::validate_text(source, base_dir));
    report_values(py, report)
}

/// Python: `Processor.validate_file("pipeline.textforge")`.
#[pyfunction]
pub(super) fn validate_file(py: Python<'_>, path: &FilePath) -> PyResult<ReportValues> {
    py.detach(|| PortableProcessor::validate_file(&path.inner))
        .map(|report| report_values(py, report))
        .map_err(|e| error(py, e))
}

/// Python: `Processor.validate_bytecode(data)`.
#[pyfunction]
pub(super) fn validate_bytecode(py: Python<'_>, data: &[u8]) -> ReportValues {
    let report = py.detach(|| PortableProcessor::validate_bytecode(data));
    report_values(py, report)
}

/// Python: `Processor.function_names()`.
#[pyfunction]
pub(super) fn function_names() -> Vec<String> {
    PortableProcessor::function_names()
}

/// Python: `Processor.function_signature("getck")`.
#[pyfunction]
pub(super) fn function_signature(name: &str) -> Option<String> {
    PortableProcessor::function_signature(name)
}
