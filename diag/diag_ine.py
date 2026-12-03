# Diagnóstico 12: contenido del Boletín Petrolero (precios con impuestos).
import re, urllib.request, subprocess
subprocess.run(["pip", "install", "-q", "openpyxl"], check=True)
import openpyxl, io
u = "https://energy.ec.europa.eu/document/download/264c2d0f-f161-4ea3-a777-78faae59bea0_en"
r = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (compatible; comoestalavida/1.0)"})
b = urllib.request.urlopen(r, timeout=90).read(); print("OB", len(b), b[:2])
wb = openpyxl.load_workbook(io.BytesIO(b), read_only=True, data_only=True)
for ws in wb.worksheets:
    print("HOJA", ws.title)
    for i, row in enumerate(ws.iter_rows(values_only=True)):
        if i < 6 or (row and any(isinstance(c, str) and any(k in c for k in ["Spain", "Espa", "EUR", "EU ", "Weighted", "average"]) for c in row if c)):
            print("FILA", i, row[:10])
        if i > 50: break
