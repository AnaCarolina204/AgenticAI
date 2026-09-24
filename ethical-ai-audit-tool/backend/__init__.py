"""Backend FastAPI: interfaz HTTP adicional sobre el mismo motor determinista
que ya usan `app.py` (Streamlit) y `ethical_audit/main.py` (CLI).

No reemplaza a ninguno de los dos -- es aditiva, para que un frontend React
independiente pueda consumir el mismo `final_report` sin depender de
Streamlit.
"""
