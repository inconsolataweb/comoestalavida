# Diagnóstico 10: Boletín Petrolero de la UE (precios con impuestos) e idealista.
import re, urllib.request, io
def raw(u, t=90):
    r = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (compatible; comoestalavida/1.0)"})
    x = urllib.request.urlopen(r, timeout=t); return x.geturl(), x.read()
for u in ["https://ec.europa.eu/energy/observatory/reports/latest_prices_with_taxes.xlsx",
          "https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en"]:
    try:
        fu, b = raw(u); print("OB", u, "->", fu, len(b), b[:4])
        if b[:2] == b"PK":
            open("/tmp/ob.xlsx", "wb").write(b)
        else:
            h = b.decode("utf-8", "replace")
            for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', h, re.S):
                t = re.sub(r"<[^>]+>|\s+", " ", m.group(2)).strip()
                if "xls" in m.group(1).lower() or "price" in t.lower() or "history" in t.lower():
                    print("OBL", t[:80], "|", m.group(1)[:160])
    except Exception as e: print("OB", u, "ERR", e)
try:
    import subprocess; subprocess.run(["pip", "install", "-q", "openpyxl"], check=True)
    import openpyxl
    wb = openpyxl.load_workbook("/tmp/ob.xlsx", read_only=True, data_only=True)
    for ws in wb.worksheets[:2]:
        print("HOJA", ws.title)
        for i, row in enumerate(ws.iter_rows(values_only=True)):
            if i < 8 or (row and any(isinstance(c, str) and ("Spain" in c or "España" in c or "EU" == c.strip() or "Weighted" in c) for c in row if c)):
                print("FILA", i, row[:10])
            if i > 60: break
except Exception as e: print("XLS ERR", e)
for u in []: #/sala-de-prensa/informes-precio-vivienda/venta/report/", "https://www.idealista.com/sala-de-prensa/informes-precio-vivienda/alquiler/report/"]:
    try:
        fu, b = raw(u); h = b.decode("utf-8", "replace")
        print("IDEA", u, len(h), re.findall(r"(\d[\d\.]*,?\d* ?€/m2)", h)[:6], re.findall(r"<title>(.*?)</title>", h)[:1])
    except Exception as e: print("IDEA", u, "ERR", e)
