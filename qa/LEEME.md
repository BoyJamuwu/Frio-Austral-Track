# Cómo repetir las pruebas en Windows

Estos pasos repiten las pruebas del informe (CP-01 a CP-21 y PE-01) en un computador con Windows,
usando la base de pruebas SQLite (no hace falta MySQL). Se usan dos terminales de PowerShell.

## 1. Preparar el backend (terminal 1)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-alternativo.txt
pip install requests playwright
python -m playwright install chromium
copy .env.example .env
python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"
```

Abra `backend\.env`, pegue la clave en `DJANGO_SECRET_KEY=` y agregue al final esta línea:

```
DB_ENGINE=sqlite
```

Cree la base de pruebas con los datos ficticios y levante la API:

```powershell
python manage.py migrate
python manage.py seed_demo --reset
python manage.py runserver 127.0.0.1:8000
```

## 2. Levantar el frontend (terminal 2)

```powershell
cd frontend
copy .env.example .env
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

## 3. Ejecutar las pruebas (terminal 3, desde la carpeta backend)

```powershell
cd backend
.venv\Scripts\activate
$env:PYTHONUTF8="1"
python ../qa/ejecutar_casos.py ../qa/resultados_nuevos.json
python ../qa/ejecutar_casos_navegador.py ../qa/resultados_nuevos.json ../qa/capturas_nuevas
python ../qa/generar_evidencias.py ../qa/resultados_nuevos.json ../qa/capturas_nuevas ../qa/evidencias_nuevas "Ejecución propia"
```

Notas:

- Cada script tarda varios minutos: entre algunos casos espera 62 segundos a propósito, porque la API
  limita a 5 los intentos de inicio de sesión por minuto (eso mismo se prueba en el CP-21).
- Antes de repetir una ejecución, detenga la API y vuelva a correr `python manage.py seed_demo --reset`.
- El resultado de cada caso aparece en la consola y en `resultados_nuevos.json`; las imágenes quedan en
  `evidencias_nuevas`.

## 4. Pruebas automáticas de Django

```powershell
python manage.py test
```

Con el código corregido deben aparecer **59 pruebas** y `OK`. Una captura de esta consola sirve como
evidencia propia para la sección 8.2 del informe.

## 5. Probar con Postman (opcional)

Si el profesor pide evidencias en Postman, repita a mano, por ejemplo, el CP-04 d):

1. `POST http://127.0.0.1:8000/api/auth/login/` con `{"username": "operaciones", "password": "FrioAustral2026!"}`
   y copie el token `access`.
2. Revise con `GET http://127.0.0.1:8000/api/monitoreo/sensores/` (misma cabecera del paso 3) el `id` de un sensor activo.
3. `POST http://127.0.0.1:8000/api/monitoreo/lecturas/` con la cabecera `Authorization: Bearer <token>` y el cuerpo
   `{"sensor": <id>, "temperatura": -20, "humedad": 120, "fecha_hora": "<fecha y hora actual, ej. 2026-12-10T18:00:00-03:00>"}`.
   Con el código corregido debe responder **400** con el mensaje sobre la humedad.
