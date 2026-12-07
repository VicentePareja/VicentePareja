"""La ciudad del perfil: los últimos 100 días de contribuciones de Vicente como edificios en 3D (isométrico).

Cada día es un edificio, ubicado como en el calendario de GitHub (semanas × días de la semana), con altura según sus
contribuciones. El día récord es una torre como el Costanera Center: se angosta hacia arriba, fachada de vidrio con
montantes verticales y la corona abierta. Genera dos imágenes, para el modo claro y el oscuro de GitHub:

    GH_TOKEN=<token> python .github/ciudad.py            -> ciudad-claro.svg y ciudad-oscuro.svg

El token puede ser uno clásico SIN NINGÚN permiso: el calendario trae lo privado como números porque el perfil tiene
activado «Include private contributions». Nunca se lee el nombre de un repo. Solo usa la biblioteca estándar; las
fuentes (Bricolage Grotesque e Inter, licencia OFL, en .github/fuentes/) van incrustadas en el SVG.
Lo mantiene TI (VicentePareja/infraestructura).
"""
import base64
import hashlib
import datetime as dt
import json
import os
import sys
import urllib.request

USUARIO = "VicentePareja"
DIAS = 100
MESES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]  # la imagen va en inglés
AQUI = os.path.dirname(os.path.abspath(__file__))

TEMAS = {
    "oscuro": {"fondo": "#0d1117", "borde": "#30363d", "texto": "#e6edf3", "suave": "#8b949e",
               "suelo": ("#161b22", "#0b0f14", "#10151c"), "verdes": ["#0e4429", "#006d32", "#26a641", "#39d353"],
               "torre": "#56d364", "lineas": "rgba(255,255,255,.09)", "corona": "#aff5b4",
               "agua": "#123a63", "ola": "rgba(165,214,255,.45)",
               "ventana": "#e6ffd9", "apagada": "#0a2e1a", "encendidas": 0.62, "pasto": "#1d3324", "arbol": "#2f7a43", "tronco": "#4d3b2a"},
    "claro": {"fondo": "#ffffff", "borde": "#d0d7de", "texto": "#1f2328", "suave": "#59636e",
              "suelo": ("#ebedf0", "#c9d1d9", "#d8dee4"), "verdes": ["#9be9a8", "#40c463", "#30a14e", "#216e39"],
              "torre": "#2ea043", "lineas": "rgba(0,0,0,.08)", "corona": "#1a7f37",
              "agua": "#a5d6ff", "ola": "rgba(255,255,255,.85)",
              "ventana": "#ffffff", "apagada": None, "encendidas": 1.0, "pasto": "#d3ecc9", "arbol": "#4fa35f", "tronco": "#8a6a4a"},
}


# --- Datos -------------------------------------------------------------------------------------------------------
def contribuciones(token, desde, hasta):
    """[(fecha, cantidad)] entre dos fechas, con lo privado incluido como número."""
    q = """query($u:String!,$d:DateTime!,$h:DateTime!){user(login:$u){contributionsCollection(from:$d,to:$h){
           contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}"""
    cuerpo = json.dumps({"query": q, "variables": {"u": USUARIO, "d": desde.isoformat() + "T00:00:00Z",
                                                   "h": hasta.isoformat() + "T23:59:59Z"}}).encode()
    pedido = urllib.request.Request("https://api.github.com/graphql", cuerpo,
                                    {"Authorization": "bearer " + token, "User-Agent": "ciudad-perfil"})
    with urllib.request.urlopen(pedido, timeout=30) as r:
        datos = json.load(r)
    if datos.get("errors"):
        raise SystemExit("GitHub respondió con errores: %s" % datos["errors"])
    semanas = datos["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [(dt.date.fromisoformat(d["date"]), d["contributionCount"]) for s in semanas for d in s["contributionDays"]]


def resumen(dias):
    serie = [c for _, c in dias]
    racha = 0
    for i, c in enumerate(reversed(serie)):
        if c:
            racha += 1
        elif i == 0:  # hoy recién empieza: la racha se cuenta desde ayer
            continue
        else:
            break
    mejor_racha = actual = 0
    for n in serie:
        actual = actual + 1 if n else 0
        mejor_racha = max(mejor_racha, actual)
    fecha_mejor, mejor = max(dias, key=lambda x: x[1])
    return {"total": sum(serie), "racha": racha, "mejor_racha": mejor_racha, "mejor": mejor, "fecha_mejor": fecha_mejor,
            "promedio": sum(serie) / len(serie)}


def miles(n):
    return f"{n:,}"  # en inglés: 2,352


def fecha_corta(f):
    return f"{MESES[f.month - 1]} {f.day}"


# --- Dibujo ------------------------------------------------------------------------------------------------------
def mezclar(color, otro, t):
    a = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(otro[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


class Iso:
    """Proyección isométrica: x = semanas (hacia la derecha), y = días (hacia la izquierda), z = altura en píxeles."""
    def __init__(self, ancho_celda):
        self.w, self.h = ancho_celda, ancho_celda / 2

    def p(self, x, y, z=0):
        return ((x - y) * self.w / 2, (x + y) * self.h / 2 - z)


def poligono(puntos, relleno, extra=""):
    return f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in puntos)}" fill="{relleno}"{extra}/>'


def linea(a, b, color, ancho=0.8):
    return f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" stroke="{color}" stroke-width="{ancho}"/>'


def torre(iso, gx, gy, h, t):
    """La Gran Torre Santiago (Costanera Center), según sus fotos: planta cuadrada y esbelta, recta hasta un poco más
    de la mitad y después se angosta en curva hacia la cima; una franja clara vertical en el centro de cada fachada;
    cima plana con la fachada de vidrio que sobresale y mástiles finos en las esquinas."""
    P = iso.p
    m, curva, desde = 0.2, 0.11, 0.5  # retiro de la planta, cuánto se angosta arriba y desde qué altura

    def retiro(z):
        f = max(0.0, (z / h - desde) / (1 - desde))
        return m + curva * f ** 1.6

    base = t["torre"]
    izq, techo, franja = mezclar(base, "#000000", 0.28), mezclar(base, "#ffffff", 0.25), mezclar(base, "#ffffff", 0.55)
    s = []
    tramos = 14
    cx, cy = gx + 0.5, gy + 0.5
    for k in range(tramos):
        z0, z1 = h * k / tramos, h * (k + 1) / tramos
        r0, r1 = 0.5 - retiro(z0), 0.5 - retiro(z1)  # medio ancho de la planta
        # Cara derecha (x = cx + r) y cara izquierda (y = cy + r).
        s.append(poligono([P(cx + r0, cy - r0, z0), P(cx + r0, cy + r0, z0), P(cx + r1, cy + r1, z1), P(cx + r1, cy - r1, z1)], base))
        s.append(poligono([P(cx - r0, cy + r0, z0), P(cx + r0, cy + r0, z0), P(cx + r1, cy + r1, z1), P(cx - r1, cy + r1, z1)], izq))
        a0, a1 = 0.045 * r0 / 0.3, 0.045 * r1 / 0.3  # la franja central, que se angosta con la torre
        s.append(poligono([P(cx + r0, cy - a0, z0), P(cx + r0, cy + a0, z0), P(cx + r1, cy + a1, z1), P(cx + r1, cy - a1, z1)], franja, ' fill-opacity=".85"'))
        s.append(poligono([P(cx - a0, cy + r0, z0), P(cx + a0, cy + r0, z0), P(cx + a1, cy + r1, z1), P(cx - a1, cy + r1, z1)], franja, ' fill-opacity=".6"'))
        for zz in (z0 + (z1 - z0) / 3, z0 + 2 * (z1 - z0) / 3):  # pisos, muy suaves
            r = 0.5 - retiro(zz)
            s.append(linea(P(cx + r, cy - r, zz), P(cx + r, cy + r, zz), t["lineas"], 0.6))
            s.append(linea(P(cx - r, cy + r, zz), P(cx + r, cy + r, zz), t["lineas"], 0.6))
    r = 0.5 - retiro(h)
    s.append(poligono([P(cx - r, cy - r, h), P(cx + r, cy - r, h), P(cx + r, cy + r, h), P(cx - r, cy + r, h)], techo))
    # La fachada sobresale del techo como un antepecho de vidrio, y los mástiles de las esquinas.
    alto_vidrio, alto_mastil = 7, 15
    for pts in ([P(cx + r, cy - r, h), P(cx + r, cy + r, h), P(cx + r, cy + r, h + alto_vidrio), P(cx + r, cy - r, h + alto_vidrio)],
                [P(cx - r, cy + r, h), P(cx + r, cy + r, h), P(cx + r, cy + r, h + alto_vidrio), P(cx - r, cy + r, h + alto_vidrio)]):
        s.append(poligono(pts, base, f' fill-opacity=".35" stroke="{t["corona"]}" stroke-width=".6"'))
    for ex, ey in ((cx - r, cy - r), (cx + r, cy - r), (cx + r, cy + r), (cx - r, cy + r)):
        s.append(linea(P(ex, ey, h), P(ex, ey, h + alto_mastil), t["corona"], 1.0))
    return s, P(cx - r, cy - r, h + alto_mastil)


def ventanas(P, cara, x0, y0, x1, y1, z0, z1, base, t, semilla):
    """Ventanas en una fachada, solo en modo oscuro (la ciudad de noche): filas cada 7 px, algunas encendidas.
    De día (modo claro) las fachadas van lisas: Vicente las prefirió así."""
    s = []
    if not t["apagada"]:
        return s
    filas = int((z1 - z0 - 5) // 7)
    if filas < 1:
        return s
    columnas = 3
    for f in range(filas):
        za, zb = z0 + 4 + f * 7, z0 + 4 + f * 7 + 3.6
        for k in range(columnas):
            u0, u1 = (k + 0.22) / columnas, (k + 0.78) / columnas
            if cara == "derecha":  # x = x1, a lo largo de y
                pts = [P(x1, y0 + (y1 - y0) * u0, za), P(x1, y0 + (y1 - y0) * u1, za), P(x1, y0 + (y1 - y0) * u1, zb), P(x1, y0 + (y1 - y0) * u0, zb)]
            else:  # y = y1, a lo largo de x
                pts = [P(x0 + (x1 - x0) * u0, y1, za), P(x0 + (x1 - x0) * u1, y1, za), P(x0 + (x1 - x0) * u1, y1, zb), P(x0 + (x1 - x0) * u0, y1, zb)]
            azar = (semilla >> ((f * columnas + k) % 120)) & 0xFF
            if t["apagada"] and azar / 255 > t["encendidas"]:
                color, op = t["apagada"], 0.55
            else:
                color = t["ventana"]
                op = (0.55 + 0.4 * (azar / 255)) if t["apagada"] else (0.38 if cara == "derecha" else 0.22)
            s.append(poligono(pts, color, f' fill-opacity="{op:.2f}"'))
    return s


def prisma(P, x0, y0, x1, y1, z0, z1, base, t, semilla=0):
    """Una caja entre z0 y z1: caras derecha e izquierda con ventanas, y un techo plano con borde fino."""
    izq, techo = mezclar(base, "#000000", 0.25), mezclar(base, "#ffffff", 0.22)
    s = [poligono([P(x1, y0, z0), P(x1, y1, z0), P(x1, y1, z1), P(x1, y0, z1)], base),
         poligono([P(x0, y1, z0), P(x1, y1, z0), P(x1, y1, z1), P(x0, y1, z1)], izq)]
    s += ventanas(P, "derecha", x0, y0, x1, y1, z0, z1, base, t, semilla)
    s += ventanas(P, "izquierda", x0, y0, x1, y1, z0, z1, base, t, semilla >> 7)
    s.append(poligono([P(x0, y0, z1), P(x1, y0, z1), P(x1, y1, z1), P(x0, y1, z1)], techo,
                      f' stroke="{mezclar(base, "#000000", 0.12)}" stroke-width=".7"'))
    return s


def variante(fecha):
    """Un número fijo por fecha: la forma de cada edificio no cambia de un día para otro."""
    return int(hashlib.md5(fecha.isoformat().encode()).hexdigest(), 16)


def casa(iso, gx, gy, h, base, t, v):
    """Una casa con techo a dos aguas, puerta y ventana. La cumbrera va a lo largo o a lo ancho según la fecha."""
    P = iso.p
    m = 0.2
    x0, y0, x1, y1 = gx + m, gy + m, gx + 1 - m, gy + 1 - m
    muro, alza = max(6.0, h * 0.55), max(6.0, h * 0.5)
    der, izq = base, mezclar(base, "#000000", 0.25)
    sol, sombra = mezclar(base, "#000000", 0.22), mezclar(base, "#000000", 0.42)
    s = []
    if v % 2 == 0:  # cumbrera a lo largo de las semanas
        ym, cima = (y0 + y1) / 2, muro + alza
        s.append(poligono([P(x0, y0, muro), P(x1, y0, muro), P(x1, ym, cima), P(x0, ym, cima)], sombra))
        s.append(poligono([P(x1, y0, 0), P(x1, y1, 0), P(x1, y1, muro), P(x1, ym, cima), P(x1, y0, muro)], der))
        s.append(poligono([P(x0, y1, 0), P(x1, y1, 0), P(x1, y1, muro), P(x0, y1, muro)], izq))
        s.append(poligono([P(x0, y1, muro), P(x1, y1, muro), P(x1, ym, cima), P(x0, ym, cima)], sol))
    else:  # cumbrera a lo largo de los días
        xm, cima = (x0 + x1) / 2, muro + alza
        s.append(poligono([P(x0, y0, muro), P(x0, y1, muro), P(xm, y1, cima), P(xm, y0, cima)], sombra))
        s.append(poligono([P(x1, y0, 0), P(x1, y1, 0), P(x1, y1, muro), P(x1, y0, muro)], der))
        s.append(poligono([P(x0, y1, 0), P(x1, y1, 0), P(x1, y1, muro), P(xm, y1, cima), P(x0, y1, muro)], izq))
        s.append(poligono([P(x1, y0, muro), P(x1, y1, muro), P(xm, y1, cima), P(xm, y0, cima)], sol))
    if not t["apagada"]:  # de día, sin ventanas
        return s
    vy = y0 + (y1 - y0) * 0.38
    ventana = t["ventana"]
    s.append(poligono([P(x1, vy, muro * 0.3), P(x1, vy + 0.18, muro * 0.3), P(x1, vy + 0.18, muro * 0.72), P(x1, vy, muro * 0.72)], ventana, ' fill-opacity=".8"'))
    return s


def edificio(iso, gx, gy, h, base, t, v):
    """Un edificio: la variedad está en la planta (ancha, normal o esbelta) y, en los altos, un retranqueo limpio arriba."""
    P = iso.p
    m = (0.1, 0.15, 0.21)[v % 3]
    x0, y0, x1, y1 = gx + m, gy + m, gx + 1 - m, gy + 1 - m
    semilla = v >> 8
    if h > 75 and (v >> 4) % 3 == 0 and m < 0.2:
        corte, r = round(h * 0.72 / 7) * 7, 0.1
        return (prisma(P, x0, y0, x1, y1, 0, corte, base, t, semilla)
                + prisma(P, x0 + r, y0 + r, x1 - r, y1 - r, corte, h, base, t, semilla >> 40))
    return prisma(P, x0, y0, x1, y1, 0, h, base, t, semilla)


def plaza(iso, gx, gy, t, v):
    """Árboles o, de vez en cuando, una pileta."""
    P = iso.p
    s = []
    if v % 3 == 0:
        X, Y = P(gx + 0.5, gy + 0.5)
        rx = iso.w * 0.24
        s.append(f'<ellipse cx="{X:.1f}" cy="{Y:.1f}" rx="{rx:.1f}" ry="{rx / 2:.1f}" fill="{t["agua"]}" stroke="{mezclar(t["pasto"], "#000000", 0.25)}" stroke-width="2"/>')
        s.append(linea((X, Y), (X, Y - 9), t["ola"], 1.4))
        s.append(f'<circle cx="{X:.1f}" cy="{Y - 10:.1f}" r="2.2" fill="{t["ola"]}"/>')
        return s
    for ox, oy, alto_arbol in ((0.32, 0.36, 9), (0.66, 0.62, 12), (0.3, 0.7, 7)):
        pie, copa = P(gx + ox, gy + oy), P(gx + ox, gy + oy, alto_arbol)
        s.append(linea(pie, copa, t["tronco"], 1.4))
        s.append(f'<circle cx="{copa[0]:.1f}" cy="{copa[1]:.1f}" r="{3.2 + alto_arbol / 6:.1f}" fill="{t["arbol"]}"/>')
    return s


def fuentes():
    def b64(nombre):
        with open(os.path.join(AQUI, "fuentes", nombre), "rb") as f:
            return base64.b64encode(f.read()).decode()
    return ("@font-face{font-family:Bric;src:url(data:font/woff2;base64,%s) format('woff2');font-weight:800}"
            "@font-face{font-family:Int;src:url(data:font/woff2;base64,%s) format('woff2');font-weight:400}"
            "@font-face{font-family:Int;src:url(data:font/woff2;base64,%s) format('woff2');font-weight:600}"
            % (b64("bricolage-800.woff2"), b64("inter-400.woff2"), b64("inter-600.woff2")))


def ciudad(dias, e, hoy, t, css):
    ancho, alto = 860, 470
    iso = Iso(40)
    primero = dias[0][0] - dt.timedelta(days=(dias[0][0].weekday() + 1) % 7)  # el domingo de la primera semana
    celdas = [((f - primero).days // 7, (f.weekday() + 1) % 7, f, c) for f, c in dias]
    semanas = max(c[0] for c in celdas) + 1
    tope = max(c for _, c in dias) or 1
    alto_max = 165

    # Primero se dibuja todo con origen (0, 0) y después se centra en la mitad derecha de la tarjeta.
    dibujo = []
    g = t["suelo"]
    grosor = 10
    P = iso.p
    sx0, sy0, sx1, sy1 = -0.25, -0.25, semanas + 0.25, 7.25
    dibujo.append(poligono([P(sx1, sy0), P(sx1, sy1), P(sx1, sy1, -grosor), P(sx1, sy0, -grosor)], g[2]))
    dibujo.append(poligono([P(sx0, sy1), P(sx1, sy1), P(sx1, sy1, -grosor), P(sx0, sy1, -grosor)], g[1]))
    dibujo.append(poligono([P(sx0, sy0), P(sx1, sy0), P(sx1, sy1), P(sx0, sy1)], g[0]))
    # Los días sin contribuciones: solos son plazas; si tocan a otro día sin contribuciones, son agua (una laguna).
    vacios = {(gx, gy) for gx, gy, _, c in celdas if not c}
    def agua(gx, gy):
        return any((gx + a, gy + b) in vacios for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    for gx, gy in sorted(vacios, key=lambda k: (k[0] + k[1], k[0])):
        if agua(gx, gy):
            # Celdas de agua vecinas se tocan, para que se lea como una sola laguna.
            pegado = lambda a, b: 0.0 if (gx + a, gy + b) in vacios else 0.08
            x0, x1, y0, y1 = gx + pegado(-1, 0), gx + 1 - pegado(1, 0), gy + pegado(0, -1), gy + 1 - pegado(0, 1)
            dibujo.append(poligono([P(x0, y0, -1), P(x1, y0, -1), P(x1, y1, -1), P(x0, y1, -1)], t["agua"]))
            for ox, oy in ((0.3, 0.35), (0.55, 0.65)):
                dibujo.append(linea(P(gx + ox, gy + oy, -1), P(gx + ox + 0.18, gy + oy - 0.04, -1), t["ola"], 1.1))
        else:
            dibujo.append(poligono([P(gx + .08, gy + .08), P(gx + .92, gy + .08), P(gx + .92, gy + .92), P(gx + .08, gy + .92)], t["pasto"]))

    etiqueta = None
    for gx, gy, fecha, c in sorted(celdas, key=lambda k: (k[0] + k[1], k[0])):
        if not c:
            if not agua(gx, gy):
                dibujo += plaza(iso, gx, gy, t, variante(fecha))
            continue
        nivel = min(3, int(4 * c / tope - 1e-9))
        if fecha == e["fecha_mejor"]:
            partes, etiqueta = torre(iso, gx, gy, alto_max * 1.15, t)
            dibujo += partes
        else:
            h = 6 + (alto_max * 0.82 - 6) * (c / tope) ** 0.8
            if h < 22:  # los días chicos son casas
                dibujo += casa(iso, gx, gy, h, t["verdes"][nivel], t, variante(fecha))
            else:
                dibujo += edificio(iso, gx, gy, h, t["verdes"][nivel], t, variante(fecha))

    # Encuadre: la ciudad a la derecha, centrada en su espacio.
    xs, ys = [], []
    for s in dibujo:
        if "points=" in s:
            for par in s.split('points="')[1].split('"')[0].split():
                x, y = map(float, par.split(","))
                xs.append(x); ys.append(y)
    zona_x0, zona_x1, zona_y0, zona_y1 = 330, ancho - 30, 40, alto - 30
    dx = zona_x0 + (zona_x1 - zona_x0 - (max(xs) - min(xs))) / 2 - min(xs)
    dy = zona_y0 + (zona_y1 - zona_y0 - (max(ys) - min(ys))) / 2 - min(ys)

    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{ancho}" height="{alto}" viewBox="0 0 {ancho} {alto}" role="img" '
         f'aria-label="My last {DIAS} days on GitHub: {miles(e["total"])} contributions, as a city">',
         f"<defs><style>{css}</style></defs>",
         f'<rect x="0.5" y="0.5" width="{ancho - 1}" height="{alto - 1}" rx="14" fill="{t["fondo"]}" stroke="{t["borde"]}"/>',
         f'<g transform="translate({dx:.1f},{dy:.1f})">', *dibujo]
    if etiqueta:
        ex, ey = etiqueta
        s.append(linea((ex, ey - 4), (ex - 26, ey - 26), t["suave"], 0.8))
        s.append(f'<text x="{ex - 30:.1f}" y="{ey - 30:.1f}" text-anchor="end" font-family="Int" font-weight="600" '
                 f'font-size="12" fill="{t["texto"]}">{miles(e["mejor"])} in a day · {fecha_corta(e["fecha_mejor"])}</text>')
    s.append("</g>")

    x = 40
    s.append(f'<text x="{x}" y="62" font-family="Int" font-weight="600" font-size="14" fill="{t["suave"]}">'
             f'My last {DIAS} days on GitHub</text>')
    cifras = [(miles(e["total"]), "contributions"), (f'{e["mejor_racha"]} days', "best streak"),
              (miles(e["mejor"]), "most in a day"), (f'{e["promedio"]:.1f}', "daily average")]
    for i, (num, rot) in enumerate(cifras):
        y = 128 + i * 76
        s.append(f'<text x="{x}" y="{y}" font-family="Bric" font-weight="800" font-size="46" fill="{t["texto"]}">{num}</text>')
        s.append(f'<text x="{x + 2}" y="{y + 26}" font-family="Int" font-weight="400" font-size="13" fill="{t["suave"]}">{rot}</text>')
    s.append(f'<text x="{x}" y="{alto - 26}" font-family="Int" font-weight="400" font-size="11" fill="{t["suave"]}">'
             f'Includes private repos · {fecha_corta(hoy)}, {hoy.year}</text>')
    s.append("</svg>")
    return "\n".join(s) + "\n"


def main():
    token = os.environ.get("GH_TOKEN") or sys.exit("Falta GH_TOKEN")
    carpeta = sys.argv[1] if len(sys.argv) > 1 else "."
    try:
        from zoneinfo import ZoneInfo
        zona = ZoneInfo("America/Santiago")
    except Exception:  # sin base de zonas horarias (Windows sin tzdata): la hora de verano de Chile
        zona = dt.timezone(dt.timedelta(hours=-3))
    hoy = dt.datetime.now(zona).date()
    desde = hoy - dt.timedelta(days=DIAS - 1)
    dias = [d for d in contribuciones(token, desde, hoy) if desde <= d[0] <= hoy]
    e = resumen(dias)
    css = fuentes()
    for nombre, t in TEMAS.items():
        ruta = os.path.join(carpeta, f"ciudad-{nombre}.svg")
        with open(ruta, "w", encoding="utf-8", newline="\n") as f:
            f.write(ciudad(dias, e, hoy, t, css))
        print(f"{ruta}: {os.path.getsize(ruta) // 1024} KB")
    print(f"{len(dias)} días, {e['total']} contribuciones, mejor racha {e['mejor_racha']}, récord {e['mejor']} el {e['fecha_mejor']}")


if __name__ == "__main__":
    main()
