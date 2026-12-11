# API RESTful — Frío-Austral Track

Base: `http://127.0.0.1:8000/api/` · Formato: **JSON** · Autenticación: `Authorization: Bearer <access>`

## Convenciones

| Método | Uso | Código de éxito |
|---|---|---|
| `GET` | Listar o consultar | 200 |
| `POST` | Crear o ejecutar una acción (iniciar, resolver, emitir…) | 201 al crear / 200 en acciones |
| `PUT` / `PATCH` | Modificar (completo / parcial) | 200 |
| `DELETE` | Eliminar | 204 |

| Código de error | Cuándo |
|---|---|
| 400 | Datos inválidos o regla de negocio incumplida (detalle por campo en `errores`) |
| 401 | Sin token, token expirado o inválido |
| 403 | El rol no tiene permiso para la acción |
| 404 | No existe **o pertenece a otro usuario** (no se revela su existencia) |
| 405 | Operación no permitida sobre registros históricos (p. ej. modificar una lectura) |
| 409 | Conflicto con el estado actual (p. ej. finalizar un viaje programado, certificado duplicado) |
| 429 | Demasiadas solicitudes (login: 5 por minuto) |

Formato de error:

```json
{ "mensaje": "El peso total de las cargas (5500 kg) supera la capacidad del camión (5000 kg).",
  "errores": { "cargas": ["El peso total de las cargas (5500 kg) supera la capacidad del camión (5000 kg)."] } }
```

Listados paginados: `?page=2&page_size=50` → `{"count", "next", "previous", "results": [...]}`. Búsqueda: `?search=texto`. Orden: `?ordering=-campo`.

## Autenticación

| Método y ruta | Descripción |
|---|---|
| `POST /auth/login/` | `{"username","password"}` → `{"access","refresh","usuario":{...,"rol"}}` |
| `POST /auth/refresh/` | `{"refresh"}` → nuevo `access` y nuevo `refresh` (el anterior queda en lista negra) |
| `POST /auth/logout/` | `{"refresh"}` → invalida el refresh token |
| `GET /auth/me/` | Perfil del usuario autenticado |
| `POST /auth/cambiar-password/` | `{"password_actual","password_nueva"}` |
| `GET /salud/` | Estado de la API (público) |
| `GET /catalogos/` | Valores de las listas (estados, roles, tipos) |

## Registros maestros (`core`)

| Recurso | Métodos | Lectura | Escritura |
|---|---|---|---|
| `/usuarios/` | GET, POST, PUT, PATCH (no DELETE: se desactivan) | Admin (Operaciones/Calidad sólo listan conductores/clientes) | Admin |
| `/sedes/` | CRUD | Internos y conductor | Admin |
| `/camiones/` | CRUD · filtros `sede`, `estado` | Internos; conductor sólo el suyo | Admin, Operaciones |
| `/conductores/` | CRUD · filtros `sede`, `disponibilidad` | Admin, Operaciones; conductor sólo su ficha | Admin, Operaciones |
| `/clientes/` | CRUD | Todos (cliente sólo su ficha) | Admin, Calidad |

## Anexo A — `logistica/`

| Método y ruta | Descripción |
|---|---|
| `GET/POST /logistica/rutas/` · `GET/PUT/PATCH/DELETE /logistica/rutas/{id}/` | Rutas (RF-A03). Campos opcionales `origen_lat`, `origen_lng`, `destino_lat`, `destino_lng` para el mapa: si se dejan vacíos y el origen/destino es una ciudad conocida, se completan solos |
| `GET/POST /logistica/cargas/` · `…/{id}/` | Cargas (RF-A04). Filtros: `cliente`, `tipo_producto`, `sin_viaje`, `camion`, `conductor`, `sede`, `estado_viaje`, `fecha_desde`, `fecha_hasta` |
| `GET/POST /logistica/viajes/` | Listado/historial (RF-A07) y programación (RF-A05). Filtros: `estado`, `camion`, `conductor`, `sede`, `ruta`, `fecha_desde`, `fecha_hasta` |
| `GET/PUT/PATCH/DELETE /logistica/viajes/{id}/` | Modificar/eliminar sólo si está **programado** |
| `POST /logistica/viajes/{id}/iniciar/` | Programado → En curso (conductor asignado u operaciones) |
| `POST /logistica/viajes/{id}/finalizar/` | En curso → Finalizado |
| `POST /logistica/viajes/{id}/cancelar/` | `{"motivo"}` Programado → Cancelado (operaciones) |
| `GET /logistica/viajes/{id}/historial/` | Cambios de estado con fecha y hora (RF-A06) |
| `GET /logistica/dashboard/?sede=` | Indicadores (RF-A08) |
| `GET /logistica/mi-panel/` | **Sólo conductor.** Viaje en curso (o el próximo programado) con origen, destino y coordenadas, ficha de su camión (última ubicación, estado térmico, serie de la ruta actual), próximos viajes e indicadores de los últimos 30 días |

Ejemplo — programar un viaje:

```http
POST /api/logistica/viajes/
{ "camion": 2, "conductor": 2, "ruta": 1, "salida_programada": "2026-12-15T08:00:00-03:00", "cargas": [21, 22] }
```

## Anexo B — `monitoreo/`

| Método y ruta | Descripción |
|---|---|
| `GET/POST /monitoreo/sensores/` · `…/{id}/` | Sensores y su asignación (RF-B02) |
| `GET /monitoreo/sensores/{id}/detalle/` | Ficha del sensor: datos, última lectura y la ficha del camión donde está instalado, con la serie sólo de ese sensor |
| `GET /monitoreo/camiones/{id}/?sensor=` | Ficha del camión: vehículo, conductor, sensores, viaje actual (o último), última ubicación (`km_al_destino`), estado térmico actual (temperatura y humedad), alertas y la **serie de lecturas de la ruta actual** (`serie.alcance`: `viaje_actual`, `ultimo_viaje` o `ultimas_horas`). El conductor sólo ve su camión |
| `GET/POST /monitoreo/lecturas/` | Historial (filtros `sensor`, `camion`, `sede`, `condicion`, `fecha_desde`, `fecha_hasta`, `dia_desde`, `dia_hasta`) y registro (RF-B03): `{"sensor","temperatura","humedad?","latitud?","longitud?","fecha_hora","desde_sensor?"}`. La ubicación viene del GPS del teléfono del conductor; en las lecturas simuladas sin ubicación se estima sobre la ruta del viaje en curso. `desde_sensor: true` indica que la lectura llegó del ESP32 por Bluetooth (queda con `simulada: false`). **Sin PUT/PATCH/DELETE** |
| `POST /monitoreo/lecturas/simular/` | `{"sensor","escenario","cantidad","inicio?"}` genera lecturas cada 5 min |
| `GET /monitoreo/lecturas/escenarios/` | Escenarios: normal, desviacion, critica, riesgo, recuperacion |
| `GET /monitoreo/estado-camiones/` | Última temperatura y condición de cada vehículo (RF-B04) |
| `GET /monitoreo/alertas/` · `…/{id}/` | Alertas/incidencias (sólo lectura; las crea el sistema). Filtros `estado`, `abiertas` (pendientes o en atención), `camion`, `sensor`, `sede`, `riesgo_perdida`, `anomalia_activa`, `fecha_desde`, `fecha_hasta` |
| `POST /monitoreo/alertas/{id}/atender/` | Pendiente → En atención |
| `POST /monitoreo/alertas/{id}/resolver/` | `{"acciones_correctivas"}` En atención → Resuelta |
| `POST /monitoreo/alertas/{id}/seguimiento/` | `{"tipo":"ACCION"|"OBSERVACION","texto"}` (conductor del vehículo u operaciones) |
| `GET /monitoreo/dashboard/?horas=24&sede=&camion=` | Indicadores y serie de temperaturas (RF-B08) |

Respuesta al registrar una lectura:

```json
{ "mensaje": "Lectura registrada. ¡Se generó una ALERTA CRÍTICA automática!",
  "lectura": { "id": 812, "sensor": 3, "temperatura": -13.4, "fecha_hora": "2026-12-10T10:20:00-03:00", "condicion": "CRITICA" },
  "procesamiento": { "alerta_generada": true, "alerta_id": 4, "riesgo_perdida": false, "anomalia_cerrada": false } }
```

## Anexo C — `trazabilidad/`

| Método y ruta | Descripción |
|---|---|
| `GET/POST /trazabilidad/productos/` · `…/{id}/` | Productos (RF-C02) |
| `GET/POST /trazabilidad/lotes/` · `…/{id}/` | Lotes (RF-C02). Filtros `producto`, `cliente`, `sin_operacion`, `fecha_desde`, `fecha_hasta` |
| `GET/POST /trazabilidad/operaciones/` · `…/{id}/` | Operaciones de transporte (RF-C03). Filtros `cliente`, `estado`, `estado_cumplimiento`, `lote`, `producto`, `camion`, fechas |
| `POST /trazabilidad/operaciones/{id}/iniciar/` · `/finalizar/` | `{"fecha_hora?"}` (al finalizar se evalúa automáticamente) |
| `POST /trazabilidad/operaciones/{id}/cancelar/` | `{"motivo"}` |
| `POST /trazabilidad/operaciones/{id}/entrega/` | `{"receptor_nombre","receptor_rut?","fecha_entrega?","observaciones?"}` |
| `GET/POST /trazabilidad/operaciones/{id}/lecturas/` | Lecturas del viaje (RF-C04) |
| `POST /trazabilidad/operaciones/{id}/simular-lecturas/` | `{"escenario"}`: conforme, desviacion, critica, riesgo, incompleta |
| `POST /trazabilidad/operaciones/{id}/evaluar/` · `GET …/evaluaciones/` | Evaluación de cumplimiento e historial (RF-C05) |
| `GET /trazabilidad/certificados/` · `…/{id}/` | Certificados (sin PUT/PATCH/DELETE) |
| `POST /trazabilidad/certificados/emitir/` | `{"operacion"}` sólo Encargado de calidad (RF-C06) |
| `GET /trazabilidad/certificados/{id}/pdf/` | Descarga del PDF |
| `GET /trazabilidad/verificar/{codigo}/` | **Pública**: existencia, contenido registrado e integridad (RN-C08) |
| `GET /trazabilidad/dashboard/?cliente=` | Indicadores (RF-C08); el cliente ve sólo los suyos |
