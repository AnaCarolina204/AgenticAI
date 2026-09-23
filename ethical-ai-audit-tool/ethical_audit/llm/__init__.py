"""Capa opcional de Lenguaje Natural (LLM) sobre el pipeline determinista de auditoría.

Todo lo que vive en este paquete es ESTRICTAMENTE ADITIVO y OPCIONAL: ni
importar `ethical_audit` ni ejecutar una auditoría (`run_demo_audit`)
requiere que `ANTHROPIC_API_KEY` esté configurada. Si no lo está, estas
funciones simplemente reportan la característica como no disponible (o,
en el caso del chat sobre el reporte, lo dicen explícitamente al
invocarse) -- el núcleo determinista (`classify_risk_level`,
`generate_reasoning_chain`, los 4 agentes especialistas) no depende de
nada de este paquete ni cambia su comportamiento por su presencia.
"""
