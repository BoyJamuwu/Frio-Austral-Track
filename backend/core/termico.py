"""Lógica térmica compartida por los Anexos B (monitoreo) y C (trazabilidad).

Toda la evaluación se hace en el backend a partir de las fechas y horas de las
lecturas almacenadas (RN-B05, RN-B06, RN-C05), nunca en el frontend.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Iterable, List, Tuple

from django.conf import settings

CFG = settings.CADENA_FRIO


class Condicion:
    NORMAL = "NORMAL"
    DESVIACION = "DESVIACION"
    CRITICA = "CRITICA"
    CHOICES = [(NORMAL, "Normal"), (DESVIACION, "Desviación"), (CRITICA, "Crítica")]


def en_rango_normal(temp) -> bool:
    return CFG["RANGO_NORMAL_MIN"] <= float(temp) <= CFG["RANGO_NORMAL_MAX"]


def clasificar(temp) -> str:
    """NORMAL: -22..-18 °C inclusive. CRITICA: sobre -15 °C. DESVIACION: el resto."""
    t = float(temp)
    if en_rango_normal(t):
        return Condicion.NORMAL
    if t > CFG["UMBRAL_CRITICO"]:
        return Condicion.CRITICA
    return Condicion.DESVIACION


@dataclass
class Racha:
    """Período continuo de lecturas por sobre un umbral."""

    inicio: datetime
    fin: datetime
    temperatura_maxima: Decimal
    cantidad: int

    @property
    def minutos(self) -> float:
        return (self.fin - self.inicio).total_seconds() / 60

    @property
    def supera_limite(self) -> bool:
        return self.minutos > CFG["MINUTOS_CONTINUOS"]


def rachas_sobre(lecturas: Iterable[Tuple[datetime, Decimal]], umbral: float) -> List[Racha]:
    """Agrupa lecturas (ordenadas por fecha) que superan `umbral` en rachas continuas.

    Una racha se corta cuando una lectura vuelve a estar en o bajo el umbral, o
    cuando hay una brecha mayor a la tolerancia (sin datos no se puede afirmar
    que la condición fue continua).
    """
    tolerancia = timedelta(minutes=CFG["TOLERANCIA_BRECHA_MINUTOS"])
    rachas: List[Racha] = []
    actual = None
    previa = None
    for fecha, temp in lecturas:
        sobre = float(temp) > umbral
        if actual and (not sobre or (previa and fecha - previa > tolerancia)):
            rachas.append(actual)
            actual = None
        if sobre:
            if actual is None:
                actual = Racha(inicio=fecha, fin=fecha, temperatura_maxima=temp, cantidad=1)
            else:
                actual.fin = fecha
                actual.cantidad += 1
                actual.temperatura_maxima = max(actual.temperatura_maxima, temp)
        previa = fecha
    if actual:
        rachas.append(actual)
    return rachas


def humedad_simulada(temperatura):
    """Humedad relativa simulada (%): sube cuando la cámara se calienta (por ejemplo, con la puerta abierta)."""
    import random

    base = random.uniform(55, 68)
    return round(min(base + max(float(temperatura) + 18, 0) * 2.5, 98), 1)
