"""Capa de explicación: traduce los hallazgos técnicos a palabras simples, de forma determinista."""
from .plain_report import build_plain_report, render_markdown
from .templates import explain_finding

__all__ = ["build_plain_report", "explain_finding", "render_markdown"]
