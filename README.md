# Frío-Austral Track — Aplicación web (Evaluación Sumativa N° 4, Programación Back End)

Aplicación web de **Distribuidora Alimenticia Frío-Austral S.A.** con arquitectura separada:

- **Backend:** API RESTful con **Django 5.2 LTS + Django REST Framework**, autenticación **JWT** (Simple JWT) y base de datos **MySQL 8**.
- **Frontend:** **React 18** (Vite) que consume la API por HTTP intercambiando **JSON**.

Un solo sistema cubre los **tres escenarios** de la pauta. Comparten los registros maestros (sedes, camiones, conductores, clientes y usuarios):

| Anexo | Módulo (app Django) | Qué resuelve |
|---|---|---|
| A — Gestión logística y operacional | `logistica` | Camiones, conductores, rutas, cargas, programación de viajes, seguimiento de estados, historial y panel operacional |
| B — Monitoreo térmico y alertas | `monitoreo` | Sensores, lecturas simuladas cada 5 min, condición térmica, **alertas automáticas**, incidencias y panel de monitoreo |
| C — Trazabilidad y certificación | `trazabilidad` | Productos, lotes, operaciones de transporte, evaluación de cumplimiento, **certificados PDF** verificables y panel de trazabilidad |

---

## 1. Requisitos

| Software | Versión probada | Descarga |
|---|---|---|
| Python | 3.10 a 3.13 (recomendado 3.12) | https://www.python.org/downloads/ (marcar *Add Python to PATH*) |
| Node.js | 20 LTS o superior (incluye npm) | https://nodejs.org/ |
| MySQL Server | 8.0 / 8.4 | MySQL Installer o MySQL Workbench |

Versiones de las dependencias: `backend/requirements.txt` y `frontend/package.json`.

## 2. Instalación y ejecución (Windows, PowerShell)

> **Ejecución rápida con doble clic (`ejecutar_profe_daniel.bat`).** Para revisar el sistema sin instalar MySQL, haga doble clic en `ejecutar_profe_daniel.bat`, en la raíz del proyecto. El archivo instala las dependencias (pip y npm), crea una base **SQLite** con los datos de prueba, levanta la API y el panel y abre el navegador. Sólo necesita **Python 3.10+** y **Node.js 20+**.
> SQLite se activa únicamente dentro de esa ejecución (`DB_ENGINE=sqlite`). La base oficial del proyecto sigue siendo **MySQL 8**, con los pasos de esta sección: los modelos y las migraciones de Django son los mismos para los dos motores.

> En Linux o macOS los comandos son iguales, salvo que el entorno virtual se activa con `source .venv/bin/activate` y se usa `cp` en lugar de `copy`.

### 2.1 Base de datos MySQL

1. Abra `backend/crear_bd.sql` y cambie `CAMBIE_ESTA_CLAVE` por una contraseña propia.
2. Ejecútelo como administrador de MySQL. Puede abrirlo en MySQL Workbench y ejecutarlo, o usar la terminal:

   ```powershell
   mysql -u root -p < backend\crear_bd.sql
   ```

   El script crea la base `frio_austral_track` (utf8mb4) y el usuario `frio_app`, con permisos **sólo** sobre esa base.

### 2.2 Backend (API Django REST Framework)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"
```

Abra `backend\.env` y complete:

- `DJANGO_SECRET_KEY=` con la clave que imprimió el último comando.
- `DB_PASSWORD=` con la contraseña que puso en `crear_bd.sql`.

Luego cree las tablas, cargue los datos de prueba y levante la API:

```powershell
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

La API queda en **http://127.0.0.1:8000/api/**. Puede comprobarla en http://127.0.0.1:8000/api/salud/.

### 2.3 Frontend (React)

En **otra** terminal:

```powershell
cd frontend
copy .env.example .env
npm install
npm run dev
```

Abra **http://localhost:5173** e inicie sesión con un usuario de prueba.

## 3. Usuarios de prueba

`python manage.py seed_demo` crea un usuario por rol y datos ficticios de los tres anexos. La contraseña de todos es la variable `DEMO_PASSWORD` del `.env`; si está vacía, se usa **`FrioAustral2026!`**.
Con `python manage.py seed_demo --reset` se borra todo y se vuelve a cargar.

| Usuario | Rol | Qué puede revisar |
|---|---|---|
| `admin` | Administrador | Usuarios y roles, sedes y todos los registros maestros. Consulta los tres módulos (también puede entrar a `/admin`, sólo como soporte técnico) |
| `operaciones` | Encargado de operaciones | **Anexo A**: viajes, cargas, rutas, camiones, conductores y panel. **Anexo B**: monitoreo, lecturas, simulación, alertas e incidencias, sensores |
| `calidad` | Encargado de calidad | **Anexo C**: operaciones de transporte, lecturas, evaluación, entrega, **emisión de certificados**, lotes, productos y clientes |
| `conductor1` | Conductor (Juan Pérez, camión KTRF21) | Sus viajes (iniciar y finalizar), su camión, registrar lecturas y observaciones en sus incidencias |
| `conductor3` | Conductora (María Muñoz, camión LCDV45) | Su camión tiene una **alerta crítica activa con riesgo de pérdida** |
| `cliente_hotel` | Cliente (Hotel del Sur S.A.) | Sus entregas, lotes y certificados (descarga del PDF) |
| `cliente_super` | Cliente (Supermercados Patagonia SpA) | Sólo ve lo suyo; sus operaciones son no conformes |

Para crear otros usuarios, entre como `admin` y use **Usuarios y roles**. Para un administrador propio: `python manage.py createsuperuser`.

### Recorrido sugerido para la revisión

1. **Anexo A** (`operaciones`). En *Viajes → Programar viaje*, elija el camión **BBKL55** (en mantenimiento) y verá el rechazo (RN-A02). Luego elija **KTRF21**, que tiene un viaje en curso: queda rechazado por superposición de horario (RN-A03). Si la suma de las cargas supera la capacidad del camión, también se rechaza (RN-A04). Programe un viaje válido, ábralo e **inícielo** y **finalícelo**: el historial muestra las fechas y horas (RF-A06). Un viaje finalizado no se puede cancelar ni eliminar (RN-A07).
2. **Anexo B** (`operaciones`). En *Lecturas → Simular lecturas*, elija el sensor `SEN-CAS-006`, `SEN-CAS-007` o `SEN-PUQ-008` y el escenario *critica* con 6 lecturas: el backend genera la **alerta crítica** automáticamente (RN-B05). En *Alertas e incidencias*, atienda la alerta e intente resolverla: el sistema lo impide hasta que la temperatura vuelva al rango normal (RN-B08). Simule *recuperacion* y luego *normal*, y la podrá resolver.
3. **Anexo C** (`calidad`). En *Operaciones de transporte*, abra la operación **conforme sin certificado** de Hotel del Sur y emita el certificado. Descargue el PDF y verifíquelo en `/verificar/<código>` (no requiere sesión). Intente certificar una operación *no conforme*: queda rechazada (RN-C07).
4. **Control de acceso.** Con `cliente_super` no aparecen los datos de Hotel del Sur. Una URL de otro rol muestra «sin permisos» y la API responde 403/404.

## 4. Estructura del proyecto

```
frio-austral-track-web/
├── README.md
├── docs/
│   ├── API.md                      # Endpoints, métodos, códigos de estado y ejemplos JSON
│   ├── REGLAS_DE_NEGOCIO.md        # Dónde se implementa y prueba cada RF/RN
│   ├── ANEXO_IA.md                 # Uso de inteligencia artificial
│   └── CONTRIBUCIONES.md           # Registro de contribución individual (completar)
├── esp32/frio_austral_sensor/      # Programa del sensor ESP32 (Arduino): DHT22 + Bluetooth
├── backend/
│   ├── manage.py, requirements.txt, requirements-alternativo.txt, .env.example, crear_bd.sql
│   ├── config/                     # settings (DRF, JWT, CORS, MySQL, seguridad), urls
│   ├── core/                       # Usuarios/roles, sedes, camiones, conductores, clientes, autenticación,
│   │                               # permisos por rol, manejo de errores, lógica térmica común, seed_demo
│   ├── logistica/                  # Anexo A: models, serializers, servicios (reglas), views, urls, tests
│   ├── monitoreo/                  # Anexo B
│   └── trazabilidad/               # Anexo C (+ pdf.py: generación del certificado)
└── frontend/
    ├── package.json, vite.config.js, .env.example
    └── src/
        ├── api/cliente.js          # fetch + JWT (renovación automática del token)
        ├── auth/AuthContext.jsx    # login / logout / sesión
        ├── componentes/            # UI reutilizable, formularios, CRUD genérico
        └── paginas/                # core, logistica, monitoreo, trazabilidad
```

Cada módulo separa responsabilidades: los **Models** con sus restricciones, los **Serializers** con la validación de entrada, los **servicios** con las reglas de negocio, las **Views** con el control de acceso y las respuestas HTTP, y las **URLs**.

## 5. Sensor ESP32 por Bluetooth y modo sin conexión

**Pantalla:** *Monitoreo térmico → Sensor del camión* (usuario `conductor1`, también disponible para `operaciones`).

| Función | Dónde está |
|---|---|
| Conectar el sensor con la Web Bluetooth API y recibir temperatura y humedad | `frontend/src/utils/sensorBle.js` |
| Enviar cada lectura a `POST /api/monitoreo/lecturas/` con `desde_sensor: true` | `frontend/src/utils/colaOffline.js` |
| Sin internet: guardar las lecturas en `localStorage` como «Pendiente de sincronizar» | `frontend/src/utils/colaOffline.js` |
| Al volver internet (evento `online`) o al abrir la app: enviar las pendientes en orden cronológico | `frontend/src/componentes/Layout.jsx` |
| Advertencia al cerrar o recargar la página sin internet con el sensor conectado | `frontend/src/paginas/monitoreo/SensorCamion.jsx` |
| Campo `humedad` de la lectura | `backend/monitoreo/models.py` (migración `0002_lectura_humedad`) |
| Programa del ESP32 (DHT22 + BLE + memoria cuando el teléfono no está conectado) | `esp32/frio_austral_sensor/frio_austral_sensor.ino` |

**Requisitos para el Bluetooth:** Chrome o Edge (en computador con Bluetooth o en Android) y la aplicación abierta en **HTTPS** o en **http://localhost**. Desde el celular con la IP del computador (`http://192.168…`) el navegador bloquea el Bluetooth; para probar, active en el celular `chrome://flags/#unsafely-treat-insecure-origin-as-secure` con esa dirección.

**Sin el ESP32:** la misma pantalla tiene un *Registro de prueba* que sigue el mismo camino que una lectura del sensor (envío, cola sin conexión y sincronización). Para simular la falta de internet use las herramientas de desarrollo del navegador (F12 → Network → *Offline*).

**ESP32:** abra el `.ino` en Arduino IDE, instale el paquete de placas *esp32* y la librería *DHT sensor library* (Adafruit), conecte el DHT22 al GPIO 4 y cargue el programa. El dispositivo aparece como `FrioAustral-ESP32`. Mide cada 5 minutos, que es la frecuencia que exige el backend (RN-B03).

### 5.1 Ubicación del camión, fichas de detalle y panel del conductor

| Función | Dónde está |
|---|---|
| Cada lectura del sensor lleva la ubicación GPS del teléfono del conductor (si da permiso); sin internet se guarda con la lectura pendiente | `frontend/src/paginas/monitoreo/SensorCamion.jsx`, campos `latitud`/`longitud` en `backend/monitoreo/models.py` |
| Lecturas simuladas: posición estimada sobre la línea origen → destino del viaje en curso | `backend/monitoreo/ubicacion.py` |
| Coordenadas de origen y destino de las rutas (se completan solas para ciudades conocidas) | `backend/core/geo.py`, `backend/logistica/models.py` |
| **Ficha del camión** (`/monitoreo/camiones/<id>`): camión, conductor, viaje actual, última ubicación en el mapa, temperatura y humedad actuales, gráfico de la ruta actual y alertas | `frontend/src/paginas/monitoreo/DetalleCamion.jsx`, `backend/monitoreo/detalle.py` |
| **Ficha del sensor** (`/monitoreo/sensores/<id>`) | mismo archivo |
| **Panel del conductor** (`/mi-panel`, su página de inicio): viaje asignado con origen, destino, ubicación actual y avance, estado térmico, próximos viajes e indicadores | `frontend/src/paginas/logistica/PanelConductor.jsx`, `MiPanelView` en `backend/logistica/views.py` |
| Indicadores y tablas de los paneles enlazan al listado ya filtrado (los filtros viajan en la URL, p. ej. `/logistica/viajes?estado=EN_CURSO`) | `useListado` en `frontend/src/utils/hooks.js`, `Tarjeta` en `frontend/src/componentes/ui.jsx` |
| Certificado PDF con gráficos de temperatura y humedad de todas las lecturas del pedido | `backend/trazabilidad/pdf.py` |

Los mapas usan Leaflet con mapas base de OpenStreetMap: el navegador necesita acceso a internet para cargar el fondo del mapa (los puntos y la ruta se dibujan igual).
La ubicación del navegador (GPS) también exige HTTPS o `http://localhost`, igual que el Bluetooth.

## 6. Seguridad implementada

- **JWT:** token de acceso de 15 min y refresh de 8 h con **rotación y lista negra**. El *logout* invalida el refresh token en el servidor. En el navegador, el token de acceso vive sólo en memoria y el refresh en `sessionStorage`.
- **Denegar por defecto:** todo endpoint exige autenticación (`IsAuthenticated`) y permisos por **rol** (`core/permisos.py`). Los recursos ajenos se filtran por propietario y responden **404**, lo que protege contra IDOR (OWASP A01).
- **Login con límite de intentos:** 5 por minuto (HTTP 429). Hay límites generales para usuarios anónimos y autenticados.
- **Validación en el backend** de todas las reglas de negocio, independiente del frontend.
- **Errores en JSON uniforme** (`{"mensaje", "errores"}`) sin trazas internas. Se usa 409 para conflictos de estado.
- **CORS** restringido al origen del frontend. Las cabeceras de seguridad son `nosniff`, `X-Frame-Options: DENY` y `Referrer-Policy`.
- **Secretos fuera del código:** `.env` (no se sube; ver `.env.example`). Las contraseñas se guardan con hash PBKDF2 de Django y tienen validadores de robustez.
- **Usuario MySQL de mínimo privilegio**, sólo sobre su base.
- **Integridad de certificados:** huella SHA-256 del contenido y del PDF, inmutables y con verificación pública.
- **Historial protegido:** lecturas, incidencias, cambios de estado y certificados no tienen endpoints de modificación o eliminación (405).

## 7. Pruebas automáticas

```powershell
cd backend
python manage.py test
```

Son 57 pruebas (autenticación JWT, permisos por rol y reglas de negocio de los tres anexos). Usan la base temporal `test_frio_austral_track`, que `crear_bd.sql` ya autoriza.
Sin MySQL disponible, se pueden ejecutar con SQLite: en PowerShell `$env:DB_ENGINE="sqlite"; python manage.py test`.

## 8. Problemas comunes

| Problema | Solución |
|---|---|
| `pip install` falla en **mysqlclient** | Use el driver alternativo: `pip install -r requirements-alternativo.txt` (PyMySQL; el proyecto lo detecta solo) |
| `Access denied for user 'frio_app'` | Revise `DB_PASSWORD` en `backend\.env` y que ejecutó `crear_bd.sql` |
| `Falta DJANGO_SECRET_KEY` | No se creó `backend\.env` o la clave quedó vacía (paso 2.2) |
| El frontend dice «No se pudo conectar con la API» | El backend no está corriendo, o `VITE_API_URL` en `frontend\.env` no apunta a `http://127.0.0.1:8000/api` |
| Error de CORS en el navegador | El frontend debe abrirse en `http://localhost:5173` (o agréguelo a `CORS_ALLOWED_ORIGINS`) |
| «Demasiados intentos» al iniciar sesión | Límite de 5 intentos por minuto: espere un minuto |
| La simulación responde «no hay espacio…» | La simulación continúa desde la última lectura del sensor y no puede pasar la hora actual: use menos lecturas o un sensor sin lecturas recientes (ver recorrido) |

## 9. Decisiones y supuestos del equipo

- La duración de una anomalía se calcula con las fechas y horas registradas, desde la primera hasta la última lectura continua sobre el umbral. Con lecturas cada 5 min, **5 lecturas sobre −15 °C (20 min)** generan la alerta y 4 lecturas (15 min) no, porque la regla exige «más de 15 minutos». Si falta una lectura por más de 10 min, la continuidad se corta.
- En el Anexo C, una operación es **conforme** si está finalizada y todas sus lecturas están en −22…−18 °C. Además, sus antecedentes deben estar completos: lecturas al inicio y al final del viaje y sin brechas de más de 10 minutos. Cualquier lectura fuera de rango la deja **no conforme**; la falta de datos la deja **pendiente**.
- La emisión de certificados está restringida al **Encargado de calidad** (usuario «expresamente autorizado», RN-C09).
- Para que funcione en cualquier instalación de MySQL en Windows, los filtros por fecha se calculan en la hora de Chile sin depender de las tablas de zona horaria de MySQL.
- Los datos de prueba son ficticios.
