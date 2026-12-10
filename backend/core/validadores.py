from django.core.exceptions import ValidationError


def normalizar_rut(rut: str) -> str:
    """'12.345.678-k' -> '12345678-K'."""
    rut = str(rut or "").replace(".", "").replace(" ", "").upper()
    if "-" not in rut and len(rut) > 1:
        rut = f"{rut[:-1]}-{rut[-1]}"
    return rut


def validar_rut(valor: str):
    """Valida un RUT chileno con su dígito verificador (módulo 11)."""
    rut = normalizar_rut(valor)
    try:
        cuerpo, dv = rut.split("-")
        if not cuerpo.isdigit() or not (7 <= len(cuerpo) <= 8):
            raise ValueError
    except ValueError:
        raise ValidationError("RUT inválido. Formato esperado: 12345678-9.")
    suma, factor = 0, 2
    for d in reversed(cuerpo):
        suma += int(d) * factor
        factor = 2 if factor == 7 else factor + 1
    resto = 11 - (suma % 11)
    esperado = {11: "0", 10: "K"}.get(resto, str(resto))
    if dv != esperado:
        raise ValidationError("RUT inválido: el dígito verificador no corresponde.")
