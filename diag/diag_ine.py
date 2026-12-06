# Diagnóstico 13: ¿responde el servicio de carburantes del Ministerio? Alternativas.
import urllib.request, json, ssl
def prueba(u, data=None, ctype=None):
    try:
        h = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36", "Accept": "application/json, */*"}
        if ctype: h["Content-Type"] = ctype
        r = urllib.request.urlopen(urllib.request.Request(u, data=data, headers=h), timeout=90)
        b = r.read(); print("OK", r.status, u, len(b), b[:300])
    except urllib.error.HTTPError as e:
        print("HTTP", e.code, u, dict(e.headers).get("Server"), e.read()[:300])
    except Exception as e:
        print("ERR", u, e)
B = "ServiciosRESTCarburantes/PreciosCarburantes/EstacionesTerrestres/"
for host in ["https://sedeaplicaciones.minetur.gob.es/", "http://sedeaplicaciones.minetur.gob.es/", "https://energia.serviciosmin.gob.es/"]:
    prueba(host + B + "FiltroProducto/1")
prueba("https://geoportalgasolineras.es/geoportal-instalaciones/")
prueba("https://geoportalgasolineras.es/geoportal/rest/busquedaEstaciones", json.dumps({"tipoEstacion": "EESS", "idProvincia": "28", "idProducto": 1}).encode(), "application/json")
