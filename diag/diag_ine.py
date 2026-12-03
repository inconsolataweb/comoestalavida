# Diagnóstico 7: prueba del butano como si fuera el 17 de noviembre de 2026.
import sys, datetime as dt, importlib.util
spec = importlib.util.spec_from_file_location("ad", "actualizar_datos.py"); ad = importlib.util.module_from_spec(spec); spec.loader.exec_module(ad)
ad.HOY = dt.date(2026, 11, 17)
d = {"butano": {"fecha": "2026-09-15", "valor": 18.84, "tope": 19.55, "serie": [["sep", 18.84]]}}
ad.actualizar_butano(d); print("BUTANO", d)
