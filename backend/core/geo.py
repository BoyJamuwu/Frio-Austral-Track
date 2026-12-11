"""Utilidades geográficas: coordenadas de ciudades conocidas, distancia e interpolación.

La ubicación real del camión la entrega el GPS del teléfono del conductor junto con
cada lectura del sensor. Para las lecturas simuladas se estima la posición sobre la
línea recta entre el origen y el destino de la ruta del viaje en curso.
"""
import math
import unicodedata
from decimal import Decimal

# Coordenadas aproximadas (latitud, longitud) de las ciudades que usa la operación.
CIUDADES = {
    "puerto montt": (-41.469300, -72.942400),
    "osorno": (-40.573900, -73.133500),
    "castro": (-42.480000, -73.762400),
    "quellon": (-43.116700, -73.616700),
    "ancud": (-41.869800, -73.827200),
    "puerto varas": (-41.317000, -72.985400),
    "valdivia": (-39.814200, -73.245900),
    "temuco": (-38.735900, -72.590400),
    "concepcion": (-36.827000, -73.050300),
    "santiago": (-33.448900, -70.669300),
    "punta arenas": (-53.163800, -70.917100),
    "puerto natales": (-51.723600, -72.487500),
    "porvenir": (-53.295500, -70.368900),
    "coyhaique": (-45.571200, -72.068500),
    "puerto aysen": (-45.403300, -72.692500),
}


def _normalizar(texto):
    texto = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return " ".join(texto.lower().replace(",", " ").split())


def coordenadas_ciudad(nombre):
    """Devuelve (lat, lng) si el nombre corresponde (o contiene) a una ciudad conocida."""
    n = _normalizar(nombre)
    if n in CIUDADES:
        return CIUDADES[n]
    for ciudad, coords in sorted(CIUDADES.items(), key=lambda x: -len(x[0])):
        if ciudad in n:
            return coords
    return None


def distancia_km(a, b):
    """Distancia en línea recta (fórmula del haversine) entre dos puntos (lat, lng)."""
    lat1, lng1, lat2, lng2 = map(math.radians, (float(a[0]), float(a[1]), float(b[0]), float(b[1])))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def interpolar(a, b, fraccion):
    """Punto a una fracción (0..1) del camino recto entre a y b, como Decimal de 6 decimales."""
    f = min(max(float(fraccion), 0.0), 1.0)
    lat = float(a[0]) + (float(b[0]) - float(a[0])) * f
    lng = float(a[1]) + (float(b[1]) - float(a[1])) * f
    return Decimal(f"{lat:.6f}"), Decimal(f"{lng:.6f}")
