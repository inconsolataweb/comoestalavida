# Diagnóstico 15: servicio de carburantes del Ministerio.
import urllib.request, socket
for h in ["energia.serviciosmin.gob.es", "sedeaplicaciones.minetur.gob.es", "geoportalgasolineras.es"]:
    try: print("DNS", h, socket.gethostbyname(h))
    except Exception as e: print("DNS", h, "ERR", e)
for u in ["https://energia.serviciosmin.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/Listados/ProductosPetroliferos/",
          "https://sedeaplicaciones.minetur.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/Listados/ProductosPetroliferos/",
          "https://geoportalgasolineras.es/"]:
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131"}), timeout=90)
        print("OK", r.status, u, r.read()[:120])
    except urllib.error.HTTPError as e: print("HTTP", e.code, u)
    except Exception as e: print("ERR", u, e)
