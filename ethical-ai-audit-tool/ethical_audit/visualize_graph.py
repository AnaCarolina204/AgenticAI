"""Exporta la topología real del grafo compilado (LangGraph) para documentarla.

Uso:
    python -m ethical_audit.visualize_graph

Genera `graph_architecture.mmd` (fuente Mermaid, se puede pegar en cualquier
visor Mermaid: mermaid.live, extensiones de VS Code, o incluida directamente
en el documento de tesis si el editor soporta bloques ```mermaid```).

Si además hay conexión a internet, intenta generar un PNG usando el servicio
público mermaid.ink (sin dependencias adicionales que instalar).
"""
from __future__ import annotations

from .graph.build_graph import build_audit_graph


def export_mermaid(output_path: str = "graph_architecture.mmd") -> str:
    """Devuelve y guarda la fuente Mermaid de la topología REAL del grafo compilado.

    Se genera a partir del propio `CompiledGraph` (no a mano) para que el
    diagrama nunca quede desincronizado del código: si mañana se agrega un
    nodo o una arista, el diagrama se regenera solo con volver a correr
    este script.
    """
    app = build_audit_graph()
    mermaid_source = app.get_graph().draw_mermaid()

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(mermaid_source)

    print(f"Mermaid guardado en: {output_path}")
    return mermaid_source


def export_png(output_path: str = "graph_architecture.png") -> None:
    """Variante en imagen PNG (requiere conexión a internet: usa mermaid.ink)."""
    app = build_audit_graph()
    png_bytes = app.get_graph().draw_mermaid_png()

    with open(output_path, "wb") as f:
        f.write(png_bytes)

    print(f"PNG guardado en: {output_path}")


if __name__ == "__main__":
    source = export_mermaid()
    print("\n--- Fuente Mermaid ---\n")
    print(source)

    try:
        export_png()
    except Exception as exc:  # noqa: BLE001 - el PNG es opcional (requiere internet)
        print(f"(PNG omitido: {exc})")
