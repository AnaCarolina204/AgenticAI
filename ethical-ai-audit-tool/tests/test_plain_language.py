"""La herramienta debe ser explicable: cada hallazgo se traduce a palabras simples, con sus cifras reales."""
from __future__ import annotations

import re

import pytest

from ethical_audit.agents.supervisor import consolidate_results_node
from ethical_audit.explain import build_plain_report, explain_finding, render_markdown
from ethical_audit.ontology.enums import AgentRole, EthicalDimension, RiskLevel
from ethical_audit.ontology.messages import AgentCommunicationMessage, MessageHeader
from ethical_audit.ontology.state import AuditState

# Términos técnicos que NO pueden aparecer en el texto dirigido al lector (solo en `technical_name`).
JARGON = re.compile(
    r"\b(VIF|chi2|chi-cuadrado|disparate|SHAP|k-anonim\w*|equalized|TPR|FPR|proxy|proxies|p-valor|dummy|"
    r"ratio|cuasi-?identificador\w*|PII|metadata|lineage|framing|ground truth)\b",
    re.IGNORECASE,
)
PLAIN_FIELDS = ("title", "what_we_found", "why_it_matters", "how_calculated", "what_to_do")


def _finding(metric, value, threshold, risk, dimension, evidence, description="d"):
    return {
        "metric_name": metric, "metric_value": value, "reference_threshold": threshold, "risk_level": risk,
        "ethical_dimension": dimension, "evidence": evidence, "description": description,
    }


FINDINGS = [
    _finding("disparate_impact_ratio", 0.6886, 1.25, "CRITICAL", "FAIRNESS", {
        "sensitive_attribute": "sexo", "outcome_column": "contratado", "favorable_outcome": 1,
        "privileged_group": "M", "unprivileged_group": "X", "rate_privileged": 0.7385, "rate_unprivileged": 0.5085,
        "rates_by_group": {"M": 0.7385, "F": 0.5196, "X": 0.5085}, "auto_groups": True, "chi2_p_value": 0.001}),
    _finding("sensitive_attribute_vif", 7.2, 5.0, "HIGH", "FAIRNESS", {
        "sensitive_attribute": "sexo", "feature_columns": ["zip_code", "income"], "vif_by_category": {"sexo_M": 7.2}}),
    _finding("equalized_odds_difference", 0.18, 0.10, "HIGH", "FAIRNESS", {
        "sensitive_attribute": "sexo", "true_outcome_column": "real", "predicted_outcome_column": "decision"}),
    _finding("fairness_prescription_violation_count", 2.0, 0.0, "HIGH", "FAIRNESS", {
        "violations": ["disparate_impact_80_percent_rule", "equalized_odds_difference"], "checks_evaluated": 3}),
    _finding("pii_exposure_rate", 1.0, 0.05, "CRITICAL", "PRIVACY", {
        "text_columns": ["nombre", "correo"], "rows_scanned": 600, "rows_with_pii": 600, "entities_by_column": {}}),
    _finding("k_anonymity_min_group_size", 1.0, 5.0, "CRITICAL", "PRIVACY", {
        "quasi_identifiers": ["sexo", "edad"], "k_threshold": 5, "total_records": 600, "violating_records": 499,
        "equivalence_class_count": 300}),
    _finding("privacy_prescription_violation_count", 2.0, 0.0, "CRITICAL", "PRIVACY", {
        "violations": ["pii_zero_tolerance", "k_anonymity_minimum"], "checks_evaluated": 2}),
    _finding("Data_Completeness", 0.9, 0.95, "HIGH", "ACCOUNTABILITY", {
        "missing_rates": {"ingreso": 0.1}, "worst_column_missing_rate": 0.1, "columns_scanned": 8, "rows_scanned": 600}),
    _finding("Data_Integrity", 0.08, 0.05, "HIGH", "ACCOUNTABILITY", {
        "duplicate_rows": 48, "duplicate_rate": 0.08, "rows_scanned": 600, "problem_columns": []}),
    _finding("ge_expectation_success_rate", 0.8, 0.95, "HIGH", "ACCOUNTABILITY", {
        "evaluated": 10, "successful": 8, "failed": [{"type": "expect_column_values_to_not_be_null", "column": "edad"}]}),
    _finding("Accountability_Prescription", 1.0, 0.0, "HIGH", "ACCOUNTABILITY", {"violations": ["duplicate_rows"]}),
    _finding("Metadata_Lineage", 0.5, 0.8, "HIGH", "TRANSPARENCY", {
        "missing_fields": ["dataset_owner", "informed_consent"],
        "required_fields": ["data_source", "collection_date", "dataset_owner", "informed_consent"]}),
    _finding("Global_VIF", 12.0, 10.0, "HIGH", "TRANSPARENCY", {
        "high_vif_features": [{"feature": "ingreso", "vif": 12.0}], "features_checked": 5}),
    _finding("SHAP_Explainability", 0.9, 0.8, "HIGH", "TRANSPARENCY", {
        "top_features": ["ingreso", "edad"], "model_source": "surrogate"}),
    _finding("Transparency_Prescription", 2.0, 1.0, "HIGH", "TRANSPARENCY", {"violations": ["metadata_lineage", "global_vif"]}),
]


@pytest.mark.parametrize("finding", FINDINGS, ids=lambda f: f["metric_name"])
def test_every_metric_is_explained_without_jargon(finding):
    plain = explain_finding(finding)

    for field in PLAIN_FIELDS:
        assert plain[field], f"{finding['metric_name']}: falta {field}"
        assert not JARGON.search(plain[field]), f"{finding['metric_name']}.{field} usa jerga: {JARGON.search(plain[field]).group(0)}"
    assert plain["technical_name"] == finding["metric_name"]  # el nombre técnico se conserva aparte, para verificar


def test_disparate_impact_explanation_uses_the_real_numbers():
    plain = explain_finding(FINDINGS[0])["what_we_found"]

    assert "74 de cada 100" in plain and "51 de cada 100" in plain
    assert "69%" in plain  # 0.6886
    assert "M: 74%" in plain and "F: 52%" in plain and "X: 51%" in plain  # todos los grupos
    assert "80%" in plain and "no se cumple" in plain
    assert "muy poco probable que la diferencia sea casualidad" in plain  # p = 0.001


def test_low_risk_finding_says_no_action_is_needed():
    low = {**FINDINGS[0], "risk_level": "LOW", "metric_value": 0.95, "evidence": {**FINDINGS[0]["evidence"], "chi2_p_value": 0.4}}

    plain = explain_finding(low)

    assert "aceptable" in plain["what_we_found"] and "no se puede descartar" in plain["what_we_found"]
    assert plain["severity_label"] == "Sin señales de alerta" and "No hace falta actuar" in plain["what_to_do"]


def test_k_anonymity_with_unique_people_is_spelled_out():
    plain = explain_finding(FINDINGS[5])["what_we_found"]

    assert "1 persona" in plain and "Hay personas únicas" in plain and "499 de 600" in plain


def test_unknown_metric_falls_back_to_the_description_instead_of_failing():
    plain = explain_finding(_finding("metric_nueva", 1.0, 1.0, "MEDIUM", "FAIRNESS", {}, description="Descripción original"))

    assert plain["what_we_found"] == "Descripción original" and plain["severity_label"] == "Conviene vigilarlo"


def test_missing_evidence_never_breaks_the_report():
    broken = {**FINDINGS[0], "evidence": {}}

    assert explain_finding(broken)["what_we_found"] == "d"


def test_explanations_are_deterministic():
    assert explain_finding(FINDINGS[0]) == explain_finding(FINDINGS[0])


# --- Reporte completo --------------------------------------------------------------------------------

def _message(f) -> AgentCommunicationMessage:
    header = MessageHeader(sender=AgentRole.FAIRNESS_AGENT, receiver=AgentRole.SUPERVISOR, correlation_id=AuditState(dataset_reference="x").audit_id)
    return AgentCommunicationMessage(
        header=header, ethical_dimension=EthicalDimension(f["ethical_dimension"]), risk_level=RiskLevel(f["risk_level"]),
        metric_name=f["metric_name"], metric_value=f["metric_value"], reference_threshold=f["reference_threshold"],
        description="d", reasoning_chain=["1. x"], evidence=f["evidence"],
    )


def test_consolidated_report_carries_plain_language_and_markdown_renders():
    state = AuditState(dataset_reference="x.csv", messages=[_message(f) for f in FINDINGS[:7]],
                       completed_dimensions=[EthicalDimension.FAIRNESS, EthicalDimension.PRIVACY],
                       error_log=["[FAIRNESS_AGENT] NO_EVALUADO equalized_odds_difference: requiere ..."])

    report = consolidate_results_node(state)["final_report"]
    plain = report["plain_language"]

    assert plain["overall_label"] == "Problema grave" and "no deberían usarse" in plain["verdict"]
    assert [a["dimension"] for a in plain["by_dimension"]][0] in {"Equidad (trato justo entre grupos)", "Privacidad (datos personales)"}
    assert plain["not_evaluated"] == ["No se evaluó si el sistema acierta y se equivoca igual en todos los grupos: falta indicar qué columna contiene la verdad y cuál la decisión del sistema."]
    assert any("74 de cada 100" in line for line in plain["summary"])

    markdown = render_markdown(report)
    assert markdown.startswith("# Informe de auditoría ética de datos") and "## Cada revisión, explicada" in markdown
    assert "Dato técnico: disparate_impact_ratio = 0.6886" in markdown


def test_technical_error_is_reported_in_plain_words():
    plain = build_plain_report({
        "overall_risk_level": "LOW", "risk_by_dimension": {}, "findings": [], "context": None,
        "errors": ["[FAIRNESS_AGENT] MissingAuditVariable: Falta la variable de auditoría 'sensitive_attribute'"]})

    assert plain["not_evaluated"][0].startswith("Hubo un error técnico al revisar equidad")
