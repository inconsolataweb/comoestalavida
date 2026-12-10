# Diagnóstico 14: INE y Ministerio dan 503.
import urllib.request
for u in ["https://servicios.ine.es/wstempus/js/ES/DATOS_SERIE/IPC290750?nult=1",
          "https://servicios.ine.es/wstempus/jsCache/ES/DATOS_SERIE/IPC290750?nult=1",
          "https://www.ine.es/",
          "https://energia.serviciosmin.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/Listados/ProductosPetroliferos/",
          "https://sedeaplicaciones.minetur.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/Listados/ProductosPetroliferos/"]:
    for ua in ["Mozilla/5.0 (compatible; comoestalavida/1.0)", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36"]:
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": ua}), timeout=60)
            print("OK", r.status, u, ua[:20], r.read()[:150])
        except urllib.error.HTTPError as e:
            print("HTTP", e.code, u, ua[:20], dict(e.headers).get("Server"))
        except Exception as e:
            print("ERR", u, ua[:20], e)
