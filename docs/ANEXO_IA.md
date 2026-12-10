# Anexo de uso de inteligencia artificial

## 1. Herramienta y propósito

| Herramienta | Uso |
|---|---|
| Claude (Anthropic), modelo Claude Opus 5.5, en claude.ai | Generación del código del backend (Django REST Framework) y del frontend (React), las pruebas automáticas, los datos de prueba y la documentación, a partir de la pauta de la Evaluación 4, los anexos A, B y C y el prototipo de la Evaluación 3 del equipo |

> El equipo es responsable de **leer, comprender, ejecutar y verificar** todo el código antes de entregarlo (punto 10 de las instrucciones). Agregue a este anexo cualquier otra herramienta de IA que hayan usado.

Referencia (APA 7):
Anthropic. (2026). *Claude* (versión Opus 5.5) [Modelo de lenguaje de gran tamaño]. https://claude.ai

## 2. Recomendaciones de la IA incorporadas al proyecto

### Seguridad (criterio 3.1.2)

| Recomendación | Dónde está |
|---|---|
| Tokens de acceso de vida corta (15 min) y refresh con **rotación + lista negra**; logout que invalida el refresh en el servidor | `config/settings.py` (`SIMPLE_JWT`), `core/views.py: LogoutView` |
| Guardar el access token sólo en memoria y el refresh en `sessionStorage`; renovar una sola vez ante un 401 | `frontend/src/api/cliente.js` |
| Denegar por defecto (`IsAuthenticated`) y permisos por rol declarados en cada vista | `core/permisos.py` |
| Filtrar los recursos por propietario y responder 404 a los ajenos (anti-IDOR, OWASP A01) | `get_queryset` de cada ViewSet |
| Límite de intentos de login (5/min) y límites generales de peticiones | `REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]` |
| Secretos en `.env` (fuera del código), con `.env.example` sin valores reales | `backend/.env.example`, `.gitignore` |
| Validadores de robustez de contraseña (mínimo 10 caracteres, no comunes, no sólo números) | `AUTH_PASSWORD_VALIDATORS` |
| CORS restringido al origen del frontend y cabeceras `nosniff`, `X-Frame-Options`, `Referrer-Policy` | `config/settings.py` |
| Manejo global de errores en JSON, sin trazas internas | `core/excepciones.py` |
| Usuario MySQL con privilegios sólo sobre la base del proyecto | `backend/crear_bd.sql` |
| Huella SHA-256 del contenido y del PDF del certificado, y verificación pública de integridad | `trazabilidad/servicios.py`, `/api/trazabilidad/verificar/{codigo}/` |
| No exponer endpoints de modificación o eliminación de registros históricos | ViewSets de sólo lectura y `http_method_names` |

### Diseño RESTful y JSON (criterios 3.1.3 y 3.1.4)

- Recursos en plural y acciones de estado como sub-recursos `POST /{id}/iniciar/` en lugar de cambiar el estado con `PATCH` libre.
- Códigos de estado diferenciados: 400 validación, 403 rol, 404 ajeno o inexistente, 405 método no permitido, **409 conflicto de estado**, 429 límite.
- Respuestas de error con forma única `{"mensaje", "errores"}` para mostrarlas en el frontend.
- Reglas de negocio en una capa de **servicios** separada de las vistas, con `transaction.atomic` y `select_for_update` para evitar condiciones de carrera.
- Filtros de fecha calculados en la hora de Chile sin depender de las tablas de zona horaria de MySQL (problema detectado al probar en MySQL/MariaDB).

## 3. Problemas detectados durante la verificación y corregidos

| Problema | Cómo se detectó | Corrección |
|---|---|---|
| Los filtros por día (`__date`) devolvían vacío en MySQL sin tablas de zona horaria | Pruebas automáticas contra MySQL/MariaDB | Filtros propios `DiaDesdeFilter` / `DiaHastaFilter` (`core/filtros.py`) |
| Unicidad de códigos sensible a mayúsculas en SQLite (`sen-1` vs `SEN-1`) | Pruebas ejecutadas también con SQLite | Normalización a mayúsculas antes de validar (`MayusculasMixin`) |
| Al recargar la página, dos renovaciones simultáneas del token (React StrictMode) invalidaban la sesión | Prueba de navegación en el navegador (Playwright) | La renovación se comparte en una sola petición (`renovarToken`) |
| Error 406 al descargar el PDF con `Accept: application/pdf` | Prueba de descarga en el navegador | Renderer PDF en la acción `pdf` |
| Los errores de contraseña aparecían como error general | Prueba automática | Se asocian al campo `password` |

## 4. Mecanismos de verificación utilizados

1. **56 pruebas automáticas** (`python manage.py test`) que cubren la autenticación JWT (login, refresh con rotación, logout, token alterado, usuario desactivado), los permisos por rol y las reglas de negocio RN-A01…A10, RN-B01…B10 y RN-C01…C10 (detalle en `REGLAS_DE_NEGOCIO.md`). Se ejecutaron en **MySQL (MariaDB 10.11)** y en SQLite, con resultado OK.
2. **Pruebas de extremo a extremo en el navegador** (Playwright, Chromium) con cada rol: login fallido y correcto, programación de un viaje rechazado y uno válido, inicio y fin del viaje, simulación con alerta crítica, emisión y descarga del certificado PDF, verificación pública del certificado y bloqueo de secciones de otro rol. No hubo errores de JavaScript.
3. `python manage.py check --deploy`: las advertencias restantes corresponden a HTTPS (HSTS, cookies seguras), que no aplica en la ejecución local por HTTP. Se documenta su activación para producción (`COOKIES_SEGURAS=True`).
4. Revisión manual del PDF generado y de las respuestas JSON con `curl`.

## 5. Uso responsable

- Los datos (clientes, RUT, patentes, lecturas) son **ficticios** y fueron generados por el comando `seed_demo`.
- La IA no tuvo acceso a credenciales reales; las claves se definen localmente en `.env`.
- **Pendiente del equipo:** registre aquí qué partes revisó cada integrante y cómo comprobó que entiende su funcionamiento (por ejemplo, ejecutando las pruebas, modificando un caso y explicando el resultado).
