# Diagnóstico 6: dónde encontrar la nota mensual de pensiones; texto de la resolución del butano.
import re, urllib.request
def raw(u, t=60):
    r = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (compatible; comoestalavida/1.0)"})
    return urllib.request.urlopen(r, timeout=t).read().decode("utf-8", "replace")
for u in ["https://www.lamoncloa.gob.es/serviciosdeprensa/notasprensa/inclusion/Paginas/index.aspx",
          "https://www.inclusion.gob.es/web/guest/noticias",
          "https://www.inclusion.gob.es/noticias",
          "https://revista.seg-social.es/",
          "https://revista.seg-social.es/estadisticas",
          "https://www.seg-social.es/wps/portal/wss/internet/EstadisticasPresupuestosEstudios/Estadisticas/EST23/EST24"]:
    try:
        h = raw(u); ls = sorted(set(re.findall(r'href="([^"]+)"', h)))
        print("LIST", u, len(h), [l for l in ls if "pensi" in l.lower()][:8])
    except Exception as e:
        print("LIST", u, "ERR", e)
try:
    x = re.sub(r"<[^>]+>", " ", raw("https://www.boe.es/diario_boe/txt.php?id=BOE-A-2026-23896"))
    x = re.sub(r"\s+", " ", x); i = x.find("Resolución")
    print("BOE", x[i:i+2500])
except Exception as e: print("BOE ERR", e)
