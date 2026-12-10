"""Filtros de fecha independientes de las tablas de zonas horarias de MySQL.

Los lookups `__date` de Django usan CONVERT_TZ, que en MySQL para Windows
devuelve NULL si no se cargaron las tablas de zonas horarias. Para que el
proyecto funcione en cualquier instalación, el día se convierte aquí a un
rango [00:00, 24:00) en la hora local de Chile.
"""
from datetime import datetime, time, timedelta

import django_filters
from django.utils import timezone


def inicio_dia(fecha):
    return timezone.make_aware(datetime.combine(fecha, time.min))


class DiaDesdeFilter(django_filters.DateFilter):
    def filter(self, qs, value):
        if value in (None, ""):
            return qs
        return self.get_method(qs)(**{f"{self.field_name}__gte": inicio_dia(value)})


class DiaHastaFilter(django_filters.DateFilter):
    def filter(self, qs, value):
        if value in (None, ""):
            return qs
        return self.get_method(qs)(**{f"{self.field_name}__lt": inicio_dia(value + timedelta(days=1))})


def dia_local(dt):
    return timezone.localtime(dt).date()
