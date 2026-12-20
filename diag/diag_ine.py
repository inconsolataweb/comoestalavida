# Diagnóstico 17: qué enlaces de pensiones ve el programa en la revista de la Seguridad Social.
import re, urllib.request, urllib.parse
UA = {"User-Agent": "Mozilla/5.0 (compatible; comoestalavida/1.0)"}
def get(u):
    u = urllib.parse.quote(u, safe=":/?&=%#+,;@-._~!$'()*[]")
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read().decode("utf-8", "replace")
for pag in ("/estadisticas", "/"):
    try:
        h = get("https://revista.seg-social.es" + pag)
    except Exception as e:
        print("PAG", pag, "ERR", e); continue
    todos = re.findall(r'href="([^"]+)"', h)
    print("PAG", pag, len(h), "enlaces", len(todos))
    for u in todos:
        if "pensi" in urllib.parse.unquote(u).lower():
            print("  L", u[:160])
