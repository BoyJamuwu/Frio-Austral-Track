"""Prepara backend/.env para la ejecución rápida con ejecutar_profe_daniel.bat.

- Si .env no existe, lo crea con una clave secreta nueva y SQLite.
- Si .env existe pero DJANGO_SECRET_KEY está vacía o falta, sólo completa la clave
  (no toca el resto de la configuración, por ejemplo la de MySQL).
"""
import secrets
from pathlib import Path

ENV = Path(__file__).resolve().parent / ".env"
clave = secrets.token_urlsafe(50)

if not ENV.exists():
    ENV.write_text(
        "# Creado por ejecutar_profe_daniel.bat (revisión con SQLite). Ver .env.example.\n"
        f"DJANGO_SECRET_KEY={clave}\n"
        "DJANGO_DEBUG=False\n"
        "DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost\n"
        "DB_ENGINE=sqlite\n"
        "CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173\n"
        "FRONTEND_URL=http://localhost:5173\n"
        "DEMO_PASSWORD=FrioAustral2026!\n",
        encoding="utf-8",
    )
    print("      Archivo backend\\.env creado.")
else:
    lineas = ENV.read_text(encoding="utf-8-sig").splitlines()
    tiene_clave = False
    for i, linea in enumerate(lineas):
        if linea.strip().startswith("DJANGO_SECRET_KEY="):
            tiene_clave = bool(linea.split("=", 1)[1].strip())
            if not tiene_clave:
                lineas[i] = f"DJANGO_SECRET_KEY={clave}"
                tiene_clave = None
            break
    if tiene_clave is False and not any(l.strip().startswith("DJANGO_SECRET_KEY=") for l in lineas):
        lineas.append(f"DJANGO_SECRET_KEY={clave}")
        tiene_clave = None
    if tiene_clave is None:
        ENV.write_text("\n".join(lineas) + "\n", encoding="utf-8")
        print("      Clave secreta agregada a backend\\.env.")
