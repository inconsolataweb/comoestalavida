# Diagnóstico 5: ETCL en el INE, notas de pensiones en La Moncloa y sumario del BOE.
import json, re, urllib.request
def raw(u, t=90):
    r = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (compatible; comoestalavida/1.0)", "Accept": "application/json, */*"})
    return urllib.request.urlopen(r, timeout=t).read().decode("utf-8", "replace")
try:
    ts = json.loads(raw("https://servicios.ine.es/wstempus/js/ES/TABLAS_OPERACION/ETCL"))
    for t in ts:
        print("TABLA", t.get("Id"), "|", t.get("Nombre"))
except Exception as e: print("ETCL ERR", e)
for tid in [6030, 6061, 6062]:
    try:
        d = json.loads(raw(f"https://servicios.ine.es/wstempus/js/ES/DATOS_TABLA/{tid}?nult=1"))
        for s in d[:40]:
            n = s.get("Nombre","")
            if "Total Nacional" in n or "Nacional" in n:
                print("S", tid, s.get("COD"), "|", n, "|", s["Data"][-1] if s.get("Data") else "-")
    except Exception as e: print("TABLA", tid, "ERR", e)
try:
    h = raw("https://www.lamoncloa.gob.es/serviciosdeprensa/notasprensa/inclusion/Paginas/index.aspx")
    for u in sorted(set(re.findall(r'href="([^"]+\.aspx)"', h))):
        if "pensi" in u.lower(): print("INCL", u)
except Exception as e: print("INCL ERR", e)
try:
    j = json.loads(raw("https://www.boe.es/datosabiertos/api/boe/sumario/20261116"))
    txt = json.dumps(j, ensure_ascii=False)
    i = txt.find("licuados")
    print("BOE OK", len(txt), txt[max(0,i-600):i+400] if i>=0 else "sin GLP")
except Exception as e: print("BOE ERR", e)
