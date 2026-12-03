# Diagnóstico 8: cómo viene el precio en la resolución del butano.
import re, urllib.request
r = urllib.request.Request("https://www.boe.es/diario_boe/txt.php?id=BOE-A-2026-23896", headers={"User-Agent": "Mozilla/5.0"})
h = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", urllib.request.urlopen(r, timeout=60).read().decode("utf-8", "replace")))
i = h.find("TEXTO ORIGINAL")
for m in re.finditer(r"(c[ée]ntimo|euros?/|kg|Precio|precio)", h[i:]):
    pass
print("TXT", h[i+1800:i+6000])
