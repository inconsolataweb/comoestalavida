#!/usr/bin/env python3
"""
Actualiza data.js de «Cómo está la vida» con las fuentes oficiales que tienen API pública.

  Luz (PVPC hora a hora) ... Red Eléctrica, apidatos.ree.es
  Gasolina 95 y diésel ..... Ministerio (Geoportal de Hidrocarburos), API REST de precios por estación
  IPC ...................... INE, API Tempus3
  Brent .................... EIA, vía FRED (serie DCOILBRENTEU)

  Euríbor y tipo del BCE .. BCE, data-api.ecb.europa.eu
  Depósitos e hipotecas ... BCE (estadísticas MIR de España)
  Servicios e IPC por productos (agua, basuras, telefonía, transporte, seguros, carne, pescado…)
                            INE, API Tempus3 (IPC base 2025, códigos en SERIES_INE)

Lo que solo sale en notas de prensa (recibo y cesta de FACUA, idealista, butano, TUR del gas,
paro, salario mínimo, sello) lo actualiza la tarea diaria de Claude o se cambia a mano.

Uso:  python3 actualizar_datos.py            (lee y reescribe ./data.js)
Solo usa la biblioteca estándar de Python 3.9+.
"""
import csv, io, json, os, re, ssl, sys, datetime as dt, urllib.parse, urllib.request
from zoneinfo import ZoneInfo

DATA = "data.js"
MADRID = ZoneInfo("Europe/Madrid")
HOY = dt.datetime.now(MADRID).date()

# Código de la serie del INE «Índice general nacional. Variación anual» (IPC base 2021).
# Compruébalo una vez en https://servicios.ine.es/wstempus/js/ES/SERIES_OPERACION/IPC?page=1
# buscando "Total Nacional. Índice general. Variación anual." y pon aquí su COD.
INE_SERIE_IPC = "IPC290750"   # IPC base 2025 (ECOICOP ver.2), tabla 76125
INE_SERIE_SUBYACENTE = "IPC292510"   # opcional: "Índice general sin alimentos no elaborados ni productos energéticos. Variación anual."

MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def _ctx_tls12():
    # El servidor del Ministerio corta a veces la conexión con TLS 1.3: se reintenta con TLS 1.2.
    c = ssl.create_default_context()
    c.maximum_version = ssl.TLSVersion.TLSv1_2
    try:
        c.set_ciphers("DEFAULT@SECLEVEL=1")
    except ssl.SSLError:
        pass
    return c


def get(url, timeout=60, intentos=4, ua="Mozilla/5.0 (compatible; comoestalavida/1.0)"):
    """Descarga con reintentos: el BCE y el INE a veces dan 504 al primer intento."""
    import time
    url = urllib.parse.quote(url, safe=":/?&=%#+,;@-._~!$'()*[]")   # direcciones con tildes
    for i in range(intentos):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "application/json, text/csv, */*"})
            ctx = _ctx_tls12() if i % 2 == 1 else None
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
                return r.read()
        except Exception:
            if i == intentos - 1:
                raise
            time.sleep(8 * (i + 1))


def cargar():
    txt = open(DATA, encoding="utf-8").read()
    m = re.search(r"^window\.CELV\s*=", txt, re.M)  # la asignación real, no la del comentario
    cuerpo = txt[m.end():].strip().rstrip(";")
    cabecera = txt[:m.start()]
    return cabecera, json.loads(cuerpo)


def guardar(cabecera, d):
    with open(DATA, "w", encoding="utf-8") as f:
        d.pop("_boletin_es", None)
        f.write(cabecera + "window.CELV = " + json.dumps(d, ensure_ascii=False, indent=2) + ";\n")


def pvpc_dia(fecha):
    url = ("https://apidatos.ree.es/es/datos/mercados/precios-mercados-tiempo-real"
           f"?start_date={fecha}T00:00&end_date={fecha}T23:59&time_trunc=hour")
    j = json.loads(get(url))
    for inc in j.get("included", []):
        if inc.get("type", "").upper().startswith("PVPC"):
            vals = inc["attributes"]["values"]
            horas = [None] * 24
            cuentas = [0] * 24
            for v in vals:  # puede venir por cuartos de hora: se promedia por hora
                h = int(v["datetime"][11:13])
                horas[h] = (horas[h] or 0) + v["value"] / 1000.0
                cuentas[h] += 1
            return [round(horas[h] / cuentas[h], 5) if cuentas[h] else None for h in range(24)]
    raise RuntimeError("REE no devolvió la serie PVPC")


def actualizar_luz(d):
    L = d["luz"]
    horas = pvpc_dia(HOY.isoformat())
    if None in horas:
        raise RuntimeError("faltan horas del PVPC de hoy")
    media = sum(horas) / 24
    ayer = (HOY - dt.timedelta(days=1)).isoformat()
    previa = dict((k, v) for k, v in L["dias"]).get(ayer)
    if previa is None:
        try:
            h_ayer = pvpc_dia(ayer)
            previa = round(sum(h_ayer) / 24, 4)
        except Exception:
            previa = L.get("media_ayer")
    dias = [x for x in L["dias"] if x[0] != HOY.isoformat()]
    if ayer not in dict(dias):
        dias.append([ayer, previa])
    dias.append([HOY.isoformat(), round(media, 4)])
    hist = L.setdefault("historico", {})
    hist[HOY.isoformat()] = horas
    for k in sorted(hist)[:-7]:
        del hist[k]
    L.update(fecha=HOY.isoformat(), actualizado=HOY.isoformat(), horas=horas,
             media_ayer=previa, dias=sorted(dias)[-15:])
    # media del mes en curso
    mes = HOY.strftime("%Y-%m")
    del_mes = [v for k, v in L["dias"] if k.startswith(mes) and v is not None]
    etiqueta = MESES[HOY.month - 1] + (" " + HOY.strftime("%y") if HOY.month in (1, 11) else "")
    if L["meses"] and L["meses"][-1][0].split()[0] == MESES[HOY.month - 1]:
        L["meses"][-1] = [L["meses"][-1][0], round(sum(del_mes) / len(del_mes), 3)]
    else:
        L["meses"] = (L["meses"] + [[etiqueta, round(sum(del_mes) / len(del_mes), 3)]])[-13:]
    L["fuente"] = {"nombre": "Red Eléctrica (apidatos.ree.es)", "url": "https://www.ree.es/es/apidatos"}


def actualizar_carburantes(d):
    # El Ministerio movió el servicio a energia.serviciosmin.gob.es en diciembre de 2026; se prueba también el antiguo.
    RUTA = "ServiciosRESTCarburantes/PreciosCarburantes/EstacionesTerrestres/"
    HOSTS = ["https://energia.serviciosmin.gob.es/", "https://sedeaplicaciones.minetur.gob.es/"]
    def media(lista, campo):
        v = [float(e[campo].replace(",", ".")) for e in lista if e.get(campo)]
        return round(sum(v) / len(v), 3)
    fuente = {"nombre": "Geoportal de Hidrocarburos (Ministerio)", "url": "https://geoportalgasolineras.es/"}
    g = di = None
    e1 = None
    for host in HOSTS:
        try:
            g = media(json.loads(get(host + RUTA + "FiltroProducto/1", timeout=120, intentos=2))["ListaEESSPrecio"], "PrecioProducto")
            di = media(json.loads(get(host + RUTA + "FiltroProducto/4", timeout=120, intentos=2))["ListaEESSPrecio"], "PrecioProducto")
            break
        except Exception as e:
            e1 = e
            g = di = None
    if g is None:
        # último recurso: precios de España del Boletín Petrolero de la UE (semanal)
        B = d.get("_boletin_es")
        if not B or B["fecha"] <= d["carburantes"].get("fecha", ""):
            raise e1
        g, di = B["gasolina"], B["diesel"]
        fuente = {"nombre": "Boletín Petrolero de la UE (el Ministerio no respondía)", "url": "https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en"}
    C = d["carburantes"]
    etiqueta = f"{HOY.day} {MESES[HOY.month - 1]}"
    ultima = C["serie"][-1]
    if ultima[1] != g or ultima[2] != di:
        # una entrada por semana: si la última es de hace menos de 7 días se sustituye
        if C.get("fecha") and (HOY - dt.date.fromisoformat(C["fecha"])).days < 7:
            C["serie"][-1] = [etiqueta, g, di]
        else:
            C["serie"] = (C["serie"] + [[etiqueta, g, di]])[-12:]
        C["actualizado"] = HOY.isoformat()
    C["fecha"] = HOY.isoformat() if "Boletín" not in fuente["nombre"] else d["_boletin_es"]["fecha"]
    C["fuente"] = fuente


def serie_ine(cod, n=8):
    j = json.loads(get(f"https://servicios.ine.es/wstempus/js/ES/DATOS_SERIE/{cod}?nult={n}"))
    return [(int(x["Anyo"]), int(x["FK_Periodo"]), round(float(x["Valor"]), 1)) for x in j["Data"] if x.get("Valor") is not None]


def actualizar_ipc(d):
    gen = serie_ine(INE_SERIE_IPC, 13)
    sub = dict(((a, m), v) for a, m, v in serie_ine(INE_SERIE_SUBYACENTE, 13)) if INE_SERIE_SUBYACENTE else {}
    gen.sort()
    ult = gen[-1]
    hace_un_anio = [v for a, m, v in gen if a == ult[0] - 1 and m == ult[1]]
    nueva = [[MESES[m - 1], v, sub.get((a, m))] for a, m, v in gen[-8:]]
    if nueva != d["ipc"]["serie"]:
        d["ipc"]["serie"] = nueva
        d["ipc"]["actualizado"] = HOY.isoformat()
    d["ipc"]["fecha"] = f"{ult[0]}-{ult[1]:02d}-28"
    d["ipc"]["provisional"] = False
    if hace_un_anio:
        d["ipc"]["hace_un_anio"] = hace_un_anio[0]
    d["ipc"]["fuente"] = {"nombre": "INE", "url": "https://www.ine.es/"}


def _brent_fred():
    txt = get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=DCOILBRENTEU", timeout=40, intentos=2).decode()
    filas = [r for r in csv.reader(io.StringIO(txt)) if r and r[1] not in (".", "DCOILBRENTEU")]
    return filas[-1][0], round(float(filas[-1][1]), 2), {"nombre": "EIA vía FRED (spot)", "url": "https://fred.stlouisfed.org/series/DCOILBRENTEU"}


def _brent_yahoo():
    # Futuro del Brent (ICE, primer vencimiento): cierre diario
    j = json.loads(get("https://query1.finance.yahoo.com/v8/finance/chart/BZ=F?range=10d&interval=1d", timeout=40, intentos=3))
    r = j["chart"]["result"][0]
    pares = [(t, c) for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]) if c is not None]
    t, c = pares[-1]
    if dt.datetime.fromtimestamp(t, MADRID).date() == HOY and len(pares) > 1 and dt.datetime.now(MADRID).hour < 23:
        t, c = pares[-2]          # el de hoy aún no ha cerrado: se usa el último cierre
    return dt.datetime.fromtimestamp(t, MADRID).date().isoformat(), round(float(c), 2), {"nombre": "ICE Brent (futuro, cierre) vía Yahoo Finanzas", "url": "https://finance.yahoo.com/quote/BZ=F/"}


def actualizar_brent(d):
    """Primero el futuro (diario, sin retraso); si falla, el spot de FRED (lleva una semana de retraso)."""
    err = None
    for fuente in (_brent_yahoo, _brent_fred):
        try:
            fecha, valor, src = fuente()
            break
        except Exception as e:
            err = e
    else:
        raise err
    B = d["brent"]
    if fecha > (B.get("fecha") or ""):
        f = dt.date.fromisoformat(fecha)
        B["serie"] = (B["serie"] + [[f"{f.day} {MESES[f.month - 1]}", valor]])[-12:]
        B.update(fecha=fecha, actualizado=HOY.isoformat())
        B["fuente"] = src


# ---------------------------------------------------------------------------------------------
# OMIE: precio medio diario del mercado mayorista, vía la API de REE (indicador «precio mercado spot»)
# ---------------------------------------------------------------------------------------------
def actualizar_omie(d):
    """Media diaria del precio spot (OMIE) a partir de los datos horarios de REE, día a día."""
    medias = {}
    for k in range(14, -1, -1):   # hasta hoy (el de mañana lo da OMIE por la tarde)
        dia = HOY - dt.timedelta(days=k)
        url = ("https://apidatos.ree.es/es/datos/mercados/precios-mercados-tiempo-real"
               f"?start_date={dia.isoformat()}T00:00&end_date={dia.isoformat()}T23:59&time_trunc=hour")
        try:
            j = json.loads(get(url, timeout=40, intentos=2))
        except Exception:
            continue
        for inc in j.get("included", []):
            t = (inc.get("attributes", {}).get("title") or inc.get("type") or "").lower()
            if "spot" in t:
                vals = [float(v["value"]) for v in inc["attributes"]["values"] if v.get("value") is not None]
                if len(vals) >= 20:
                    medias[dia] = round(sum(vals) / len(vals), 2)
    if not medias:
        raise RuntimeError("REE no ha devuelto el precio spot")
    O = d["omie"]
    viejos = {}
    for et, v in O.get("serie", []):
        viejos[et] = v
    puntos = sorted(medias.items())
    ult = puntos[-1][0].isoformat()
    if ult != O.get("fecha"):
        O["serie"] = [[f"{f.day} {MESES[f.month - 1]}", v] for f, v in puntos[-14:]]
        O.update(fecha=ult, actualizado=HOY.isoformat(),
                 fuente={"nombre": "OMIE vía REE (precio mercado spot, media diaria)", "url": "https://www.ree.es/es/datos/mercados"})


# ---------------------------------------------------------------------------------------------
# Paro registrado: nota de prensa mensual del Ministerio de Trabajo en La Moncloa (primeros de mes)
# ---------------------------------------------------------------------------------------------
MESES_LARGOS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
                "septiembre", "octubre", "noviembre", "diciembre"]


def _num(txt):
    return int(txt.replace(".", "").replace("\u00a0", ""))


def actualizar_paro(d):
    base = "https://www.lamoncloa.gob.es"
    html = get(base + "/serviciosdeprensa/notasprensa/trabajo14/Paginas/index.aspx", timeout=60).decode("utf-8", "replace")
    enlaces = []
    for u in re.findall(r'href="([^"]+\.aspx)"', html):
        if "paro" in u.lower() and "/notasprensa/trabajo14/" in u.lower() and u not in enlaces:
            enlaces.append(u if u.startswith("http") else base + u)
    P = d["paro"]
    for url in enlaces[:4]:
        nota = re.sub(r"<[^>]+>", " ", get(url, timeout=60).decode("utf-8", "replace"))
        nota = re.sub(r"\s+", " ", nota)
        tit = re.search(r"El paro (baja|sube|aumenta|desciende|bajó|subió|aumentó|descendió)[^.]{0,80}? en ([\d\.]+) personas en (" + "|".join(MESES_LARGOS) + r")", nota, re.I)
        tot = re.search(r"paro registrado se (?:ha situado|sitúa) en ([\d\.]+)", nota, re.I)
        ia = re.search(r"interanual[^.]{0,40}?(descendido|bajado|disminuido|reducido|aumentado|subido|crecido|incrementado) en ([\d\.]+) personas", nota, re.I)
        anio = re.search(r"/(20\d\d)/", url)
        if not (tit and tot and anio):
            continue
        mes = MESES_LARGOS.index(tit.group(3).lower()) + 1
        a = int(anio.group(1)) - (1 if mes == 12 and HOY.month == 1 else 0)
        import calendar
        fecha = dt.date(a, mes, calendar.monthrange(a, mes)[1]).isoformat()
        if fecha <= P.get("fecha", ""):
            return            # ya lo tenemos
        valor = _num(tot.group(1))
        if not (1_000_000 < valor < 6_000_000):
            continue
        signo = 1 if tit.group(1).lower().startswith(("sub", "aument")) else -1
        anterior = valor - signo * _num(tit.group(2))
        P.update(fecha=fecha, actualizado=HOY.isoformat(), valor=valor, anterior=anterior,
                 fuente={"nombre": "Ministerio de Trabajo y Economía Social", "url": url})
        if ia:
            s2 = -1 if ia.group(1).lower().startswith(("desc", "baj", "dismi", "redu")) else 1
            P["hace_un_anio"] = valor - s2 * _num(ia.group(2))
        et = f"{MESES[mes - 1]} {str(a)[2:]}"
        serie = [x for x in P.get("serie", []) if x[0] != et]
        P["serie"] = (serie + [[et, valor]])[-14:]
        if mes == 10:
            P["octubres"] = [x for x in P.get("octubres", []) if x[0] != str(a)] + [[str(a), valor]]
        return
    raise RuntimeError("no he encontrado la nota del paro en La Moncloa")


# ---------------------------------------------------------------------------------------------
# Pensión media: nota mensual de la Seguridad Social (revista.seg-social.es, hacia el día 25)
# ---------------------------------------------------------------------------------------------
def _eur(txt):
    return float(txt.replace(".", "").replace(",", "."))


def actualizar_pension(d):
    base = "https://revista.seg-social.es"
    enlaces = []
    for pag in ("/estadisticas", "/"):
        try:
            h = get(base + pag, timeout=60).decode("utf-8", "replace")
        except Exception:
            continue
        for u in re.findall(r'href="(https://revista\.seg-social\.es/-/[^"?#]+)', h):
            ul = urllib.parse.unquote(u).lower()
            if ("pension" in ul or "pensión" in ul) and "revaloriz" not in ul and "subir" not in ul and u not in enlaces:
                enlaces.append(u)
    # también las notas de prensa del Ministerio en La Moncloa (la revista a veces no publica la nota del mes)
    mb = "https://www.lamoncloa.gob.es"
    try:
        h = get(mb + "/serviciosdeprensa/notasprensa/inclusion/Paginas/index.aspx", timeout=60, intentos=2).decode("utf-8", "replace")
        for u in re.findall(r'href="([^"]+\.aspx)"', h):
            ul = u.lower()
            if "/notasprensa/inclusion/" in ul and "pensi" in ul and "revaloriz" not in ul:
                u = u if u.startswith("http") else mb + u
                if u not in enlaces:
                    enlaces.append(u)
    except Exception:
        pass
    # además, la dirección habitual de la nota mensual («nomina-pensiones-<mes>-<año>»), por si ya no sale en portada
    for k in (0, 1):
        f = (HOY.replace(day=1) - dt.timedelta(days=1)) if k else HOY
        for pre in ("nomina-pensiones", "pensiones"):
            u = f"{base}/-/{pre}-{MESES_LARGOS[f.month - 1]}-{f.year}"
            if u not in enlaces:
                enlaces.insert(0, u)
    P = d["pension"]
    mejor = None
    leidas = 0
    for url in enlaces[:16]:
        try:
            t = re.sub(r"<[^>]+>", " ", get(url, timeout=60, intentos=2).decode("utf-8", "replace"))
        except Exception:
            continue
        t = re.sub(r"\s+", " ", t).replace("&nbsp;", " ")
        jub = re.search(r"pensi[oó]n media de jubilaci[oó]n[^.]{0,120}?([\d\.]+,\d{1,2}) euros", t, re.I)
        sis = re.search(r"pensi[oó]n media del sistema[^.]{0,120}?([\d\.]+,\d{1,2}) euros", t, re.I)
        mes = (re.search(r"n[oó]mina de (" + "|".join(MESES_LARGOS) + r")(?: de (20\d\d))?", t, re.I)
               or (re.search(r"en (" + "|".join(MESES_LARGOS) + r")(?: de (20\d\d))?", (sis or jub).string[(sis or jub).start():(sis or jub).start() + 300], re.I) if (sis or jub) else None))
        ia = re.search(r"pensi[oó]n media de jubilaci[oó]n[^%]{0,160}?un ([\d,]+) ?% m[aá]s", t, re.I)
        mu = re.search(r"(" + "|".join(MESES_LARGOS) + r")-(20\d\d)", urllib.parse.unquote(url).lower())
        if not (jub and (mes or mu)):
            continue
        if mu:
            m, a = MESES_LARGOS.index(mu.group(1)) + 1, int(mu.group(2))
        else:
            m = MESES_LARGOS.index(mes.group(1).lower()) + 1
            a = int(mes.group(2)) if mes.group(2) else (HOY.year - 1 if m > HOY.month else HOY.year)
        fecha = f"{a}-{m:02d}-25"
        v = _eur(jub.group(1))
        if not (900 < v < 3000):
            continue
        leidas += 1
        if mejor is None or fecha > mejor[0]:
            mejor = (fecha, v, sis, ia, url)
    if not leidas:
        print("  (pensiones: no hay nota nueva a la vista; normal entre la nota de un mes y la del siguiente)")
        return
    fecha, v, sis, ia, url = mejor
    if fecha <= P.get("fecha", ""):
        return
    P.update(fecha=fecha, actualizado=HOY.isoformat(), valor=v, fuente={"nombre": "Seguridad Social", "url": url})
    if sis:
        P["media_sistema"] = _eur(sis.group(1))
    if ia:
        P["hace_un_anio"] = round(v / (1 + _eur(ia.group(1)) / 100), 1)


# ---------------------------------------------------------------------------------------------
# Butano: resolución bimestral del BOE (precio máximo antes de impuestos de la bombona de 8-20 kg)
# ---------------------------------------------------------------------------------------------
def actualizar_butano(d):
    B = d["butano"]
    for k in range(0, 12):
        dia = HOY - dt.timedelta(days=k)
        if dia.weekday() == 6:
            continue
        try:
            j = json.loads(get(f"https://www.boe.es/datosabiertos/api/boe/sumario/{dia:%Y%m%d}", timeout=60, intentos=2))
        except Exception:
            continue
        txt = json.dumps(j, ensure_ascii=False)
        m = re.search(r'"identificador": "(BOE-A-\d{4}-\d+)"[^{}]*?"titulo": "[^"]*butano comercial envasado[^"]*"', txt)
        if not m:
            continue
        ide = m.group(1)
        h = re.sub(r"<[^>]+>", " ", get(f"https://www.boe.es/diario_boe/txt.php?id={ide}", timeout=60).decode("utf-8", "replace"))
        h = re.sub(r"\s+", " ", h)
        p = (re.search(r"ser[áa] de (\d{2,3},\d{2,4}) ?(?:cts\.? ?€|c[ée]ntimos de euro) ?/ ?kg", h)
             or re.search(r"(\d{2,3},\d{2,4}) ?(?:cts\.? ?€|c[ée]ntimos de euro) ?/ ?kg", h))
        if not p:
            raise RuntimeError(f"no encuentro el precio en {ide}")
        pre = _eur(p.group(1)) / 100                    # €/kg antes de impuestos
        precio = round((pre + 0.015) * 12.5 * 1.21, 2)  # + impuesto especial (15 €/t) e IVA, bombona de 12,5 kg
        if B.get("tope"):
            precio = min(precio, B["tope"])
        # entra en vigor «desde las cero horas del día N de mes de año» (el tercer martes)
        ef = re.search(r"cero horas del d[ií]a (\d{1,2}) de (" + "|".join(MESES_LARGOS) + r") de (20\d\d)", h)
        if ef:
            efecto = dt.date(int(ef.group(3)), MESES_LARGOS.index(ef.group(2)) + 1, int(ef.group(1))).isoformat()
        else:
            pm = dia.replace(day=1)
            martes = [pm + dt.timedelta(days=i) for i in range(31) if (pm + dt.timedelta(days=i)).month == pm.month and (pm + dt.timedelta(days=i)).weekday() == 1]
            efecto = martes[2].isoformat()
        if efecto <= B.get("fecha", "") or efecto > (HOY + dt.timedelta(days=7)).isoformat():
            return
        if efecto > HOY.isoformat():
            return                                       # aún no ha entrado en vigor
        B["anterior"] = B.get("valor")
        B.update(valor=precio, fecha=efecto, actualizado=HOY.isoformat(),
                 fuente={"nombre": f"BOE ({ide})", "url": f"https://www.boe.es/diario_boe/txt.php?id={ide}"})
        et = MESES[dia.month - 1]
        B["serie"] = [x for x in B.get("serie", []) if x[0] != et][-7:] + [[et, precio]]
        return


# ---------------------------------------------------------------------------------------------
# Salario medio: coste salarial por trabajador y mes, Encuesta Trimestral de Coste Laboral (INE)
# ---------------------------------------------------------------------------------------------
def actualizar_salario(d):
    j = json.loads(get("https://servicios.ine.es/wstempus/js/ES/DATOS_SERIE/ETCL67?nult=6", timeout=60))
    datos = sorted([(int(x["Anyo"]), int(x["FK_Periodo"]), float(x["Valor"])) for x in j["Data"] if x.get("Valor") is not None])
    a, per, v = datos[-1]
    trim = per - 18                                      # 19..22 -> T1..T4
    if not 1 <= trim <= 4:
        raise RuntimeError(f"periodo raro {per}")
    fecha = f"{a}-{[3, 6, 9, 12][trim - 1]:02d}-{[31, 30, 30, 31][trim - 1]}"
    S = d["salario_medio"]
    if fecha <= S.get("fecha", ""):
        return
    prev = [x for x in datos if x[0] == a - 1 and x[1] == per]
    S.update(valor=round(v, 2), fecha=fecha, actualizado=HOY.isoformat())
    if prev:
        S["interanual"] = round((v / prev[0][2] - 1) * 100, 1)
    S["fuente"] = {"nombre": f"INE: Encuesta Trimestral de Coste Laboral ({trim}.º trimestre de {a}) y Encuesta Anual de Estructura Salarial",
                   "url": "https://www.ine.es/dyngs/INEbase/es/operacion.htm?c=Estadistica_C&cid=1254736045053&menu=ultiDatos&idp=1254735976596"}


# ---------------------------------------------------------------------------------------------
# Boletín Petrolero de la UE (lunes): gasóleo de calefacción en España y media europea de carburantes
# ---------------------------------------------------------------------------------------------
def actualizar_boletin(d):
    import openpyxl
    b = get("https://energy.ec.europa.eu/document/download/264c2d0f-f161-4ea3-a777-78faae59bea0_en", timeout=90)
    ws = openpyxl.load_workbook(io.BytesIO(b), read_only=True, data_only=True).worksheets[0]
    filas = list(ws.iter_rows(values_only=True))
    fecha = filas[1][0]
    fecha = (fecha.date() if hasattr(fecha, "date") else dt.date.fromisoformat(str(fecha)[:10]))
    es = next(r for r in filas if r and isinstance(r[0], str) and r[0].strip() == "Spain")
    ue = next(r for r in filas if r and isinstance(r[0], str) and "EUR27" in r[0])
    d["_boletin_es"] = {"fecha": fecha.isoformat(), "gasolina": round(float(es[1]) / 1000, 3), "diesel": round(float(es[2]) / 1000, 3)}
    G = d["gasoleo_c"]
    if es[3] and fecha.isoformat() > G.get("fecha", ""):
        v = round(float(es[3]) / 1000, 3)
        et = f"{fecha.day} {MESES[fecha.month - 1]}"
        G["serie"] = (G.get("serie", []) + [[et, v]])[-12:]
        G.update(valor=v, fecha=fecha.isoformat(), actualizado=HOY.isoformat(),
                 fuente={"nombre": "Boletín Petrolero de la Comisión Europea (con impuestos)",
                         "url": "https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en"})
    E = d["carburantes"].setdefault("europa", {})
    if fecha.isoformat() > E.get("fecha", ""):
        E.update(fecha=fecha.isoformat(), gasolina=round(float(ue[1]) / 1000, 3), diesel=round(float(ue[2]) / 1000, 3),
                 fuente={"nombre": "Boletín Petrolero de la Comisión Europea (media ponderada UE-27)",
                         "url": "https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en"})


# ---------------------------------------------------------------------------------------------
# BCE: euríbor a 12 meses (media mensual), tipo de la facilidad de depósito y tipos de los bancos
# en España. API pública: https://data-api.ecb.europa.eu
# ---------------------------------------------------------------------------------------------
BCE_EURIBOR = "FM/M.U2.EUR.RT.MM.EURIBOR1YD_.HSTA"
BCE_DFR = "FM/B.U2.EUR.4F.KR.DFR.LEV"
# Estadísticas MIR (operaciones nuevas, España). Si una clave no responde, búscala en
# https://data.ecb.europa.eu/data/datasets/MIR  (filtro: Spain, households).
BCE_DEPOSITO_ES = "MIR/M.ES.B.L22.F.R.A.2250.EUR.N"     # depósitos a plazo hasta 1 año, hogares
BCE_HIPOTECA_ES = "MIR/M.ES.B.A2C.A.R.A.2250.EUR.N"     # préstamos para vivienda, hogares
BCE_CONSUMO_ES = "MIR/M.ES.B.A2B.A.R.A.2250.EUR.N"      # crédito al consumo, hogares


def bce(clave, n=14):
    txt = get(f"https://data-api.ecb.europa.eu/service/data/{clave}?lastNObservations={n}&format=csvdata", timeout=180).decode()
    filas = list(csv.DictReader(io.StringIO(txt)))
    return [(f["TIME_PERIOD"], round(float(f["OBS_VALUE"]), 3)) for f in filas if f.get("OBS_VALUE")]


def etiqueta_mes(periodo):  # "2026-10" -> "oct 26"
    a, m = periodo[:4], int(periodo[5:7])
    return f"{MESES[m - 1]} {a[2:]}"


def actualizar_euribor(d):
    obs = bce(BCE_EURIBOR, 13)
    E = d["euribor"]
    nueva = [[etiqueta_mes(p), v] for p, v in obs]
    if nueva and nueva != E["serie"]:
        E["serie"] = nueva
        E["fecha"] = obs[-1][0] + "-28"
        E["actualizado"] = HOY.isoformat()
    E["fuente"] = {"nombre": "Banco Central Europeo", "url": "https://data.ecb.europa.eu/"}


def actualizar_bce(d):
    obs = bce(BCE_DFR, 400)
    cambios = [obs[0]] + [obs[i] for i in range(1, len(obs)) if obs[i][1] != obs[i - 1][1]]
    B = d["bce"]
    ult = cambios[-1]
    if ult[1] != B["valor"]:
        B["anterior"] = B["valor"]
        B["valor"] = ult[1]
        B["fecha"] = ult[0]
        B["actualizado"] = HOY.isoformat()
        B.setdefault("serie", []).append([ult[0][:7], ult[1]])


def actualizar_depositos(d):
    dep, hip, con = bce(BCE_DEPOSITO_ES, 2), bce(BCE_HIPOTECA_ES, 2), bce(BCE_CONSUMO_ES, 2)
    P = d["depositos"]
    if dep and round(dep[-1][1], 2) != P["valor"]:
        P.update(valor=round(dep[-1][1], 2), anterior=round(dep[-2][1], 2), fecha=dep[-1][0] + "-28",
                 actualizado=HOY.isoformat(), zona="España")
        if hip:
            P.update(hipoteca=round(hip[-1][1], 2), hipoteca_anterior=round(hip[-2][1], 2))
        if con:
            P.update(consumo=round(con[-1][1], 2), consumo_anterior=round(con[-2][1], 2))
        P["fuente"] = {"nombre": "BCE, tipos de interés de los bancos en España (MIR)", "url": "https://data.ecb.europa.eu/data/datasets/MIR"}


# ---------------------------------------------------------------------------------------------
# INE: IPC por subclases y rúbricas (agua, basuras, transporte, seguros, alimentos…)
# ---------------------------------------------------------------------------------------------
# Códigos de las series «Variación anual» del IPC base 2025 (ECOICOP ver.2), comprobados en noviembre de 2026.
# Tablas: 76125 general, 76130 grupos especiales, 76129 rúbricas, 76128 subclases.
# La «Variación mensual» de cada serie es el código + 2 (p. ej. IPC292242 anual -> IPC292244 mensual).
# Si el INE cambia de base, busca los nuevos en https://servicios.ine.es/wstempus/js/ES/DATOS_TABLA/76128?nult=1
SERIES_INE = {
    "agua": "IPC291826", "basuras": "IPC291830", "alquiler_ipc": "IPC291806", "comunidad": "IPC291838",
    "telefonia": "IPC292046", "bus_metro": "IPC291546", "tren": "IPC291990",
    "seguro_coche": "IPC292166", "seguro_salud": "IPC292162", "electricidad": "IPC291482",
    # alimentos que FACUA no sigue
    "filete": "IPC292222", "chuleta": "IPC292226", "jamon": "IPC292230", "muslo": "IPC292234",
    "pescado": "IPC292362", "gamba": "IPC292366", "huevos": "IPC292242", "leche": "IPC292246",
    "queso": "IPC291434", "manzana": "IPC292258", "lechuga": "IPC292262", "pan": "IPC292218",
    "cafe": "IPC292274", "azucar": "IPC292270",
}
NOMBRES_SERVICIOS = [("agua", "agua", "Agua del grifo"), ("basuras", "basura", "Recogida de basuras"),
                     ("comunidad", "casa", "Gastos de comunidad"), ("telefonia", "telefono", "Teléfono e internet"),
                     ("bus_metro", "metro", "Autobús y metro"), ("tren", "tren", "Tren"),
                     ("seguro_salud", "pension", "Seguro de salud"), ("alquiler_ipc", "llave", "Alquileres (IPC)")]


def mensual(cod):
    return "IPC" + str(int(cod[3:]) + 2)


def codigos_ine():
    return dict(SERIES_INE)


def ultimos_ine(cod, n=13):
    j = json.loads(get(f"https://servicios.ine.es/wstempus/js/ES/DATOS_SERIE/{cod}?nult={n}"))
    return sorted((int(x["Anyo"]), int(x["FK_Periodo"]), round(float(x["Valor"]), 1)) for x in j["Data"] if x.get("Valor") is not None)


def actualizar_ine(d):
    cods = codigos_ine()
    # Servicios de la casa
    items, fecha = [], None
    for clave, icono, nombre in NOMBRES_SERVICIOS:
        if clave in cods:
            datos = ultimos_ine(cods[clave], 13)
            if datos:
                a, m, v = datos[-1]
                items.append([icono, nombre, v, [[MESES[mm - 1] + " " + str(aa)[2:], vv] for aa, mm, vv in datos]])
                fecha = f"{a}-{m:02d}-28"
    if items:
        S = d.setdefault("servicios", {})
        if [i[:3] for i in items] != [i[:3] for i in S.get("items", [])]:
            S.update(items=items, fecha=fecha, actualizado=HOY.isoformat(),
                     fuente={"nombre": "INE, IPC por subclases", "url": "https://www.ine.es/"})
    # Seguro del coche
    if "seguro_coche" in cods:
        datos = ultimos_ine(cods["seguro_coche"], 6)
        fnueva = f"{datos[-1][0]}-{datos[-1][1]:02d}-28" if datos else None
        if datos and fnueva > d["seguro_coche"].get("fecha", ""):
            sc = d["seguro_coche"]
            sc.update(anterior=sc["valor"], valor=datos[-1][2], fecha=f"{datos[-1][0]}-{datos[-1][1]:02d}-28", actualizado=HOY.isoformat())
            sc["serie"] = [[MESES[m - 1], v] for a, m, v in datos[-4:]]
    # Alimentos del mercado (rúbricas)
    R = d["rubricas"]
    cambio = False
    for it in R["items"]:
        if it[0] in cods:
            datos = ultimos_ine(cods[it[0]], 2)
            mens = ultimos_ine(mensual(cods[it[0]]), 2)
            if datos and (datos[-1][2] != it[2] or (mens and mens[-1][2] != it[3])):
                it[2] = datos[-1][2]
                if mens:
                    it[3] = mens[-1][2]
                cambio = True
                R["fecha"] = f"{datos[-1][0]}-{datos[-1][1]:02d}-28"
                R["mes"] = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
                            "octubre", "noviembre", "diciembre"][datos[-1][1] - 1] + f" {datos[-1][0]}"
    if cambio:
        R["actualizado"] = HOY.isoformat()


def main():
    cab, d = cargar()
    errores = []
    pasos = [("luz", actualizar_luz), ("boletin", actualizar_boletin), ("carburantes", actualizar_carburantes), ("brent", actualizar_brent), ("omie", actualizar_omie), ("paro", actualizar_paro), ("pension", actualizar_pension), ("butano", actualizar_butano), ("salario", actualizar_salario),
             ("euribor", actualizar_euribor), ("bce", actualizar_bce), ("depositos", actualizar_depositos),
             ("ine", actualizar_ine), ("ipc", actualizar_ipc)]
    for nombre, f in pasos:
        try:
            f(d)
            print(f"ok  {nombre}")
        except Exception as e:  # una fuente caída no debe impedir actualizar las demás
            errores.append(nombre)
            print(f"ERR {nombre}: {e}", file=sys.stderr)
    d["generado"] = dt.datetime.now(MADRID).isoformat(timespec="seconds")
    guardar(cab, d)
    sys.exit(1 if len(errores) == len(pasos) else 0)


if __name__ == "__main__":
    main()
