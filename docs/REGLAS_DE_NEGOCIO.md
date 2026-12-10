# Trazabilidad de requerimientos y reglas de negocio

Todas las reglas se validan en el **backend**. La columna «Prueba» indica la prueba automática que la verifica (`python manage.py test`).

## Anexo A — Gestión logística y operacional

| Código | Implementación | Prueba |
|---|---|---|
| RF-A01 Camiones | `core/models.py` (Camion), `/api/camiones/` | `core/tests/test_autenticacion.py` |
| RF-A02 Conductores | `core/models.py` (Conductor), `/api/conductores/` | — |
| RF-A03 Rutas | `logistica/models.py` (Ruta) | — |
| RF-A04 Cargas | `logistica/models.py` (Carga) | — |
| RF-A05 Programación y asignación | `logistica/servicios.py: validar_asignacion` | `test_programar_viaje` |
| RF-A06 Seguimiento con fecha y hora | `logistica/servicios.py: cambiar_estado`, modelo `CambioEstadoViaje` | `test_rn_a06_…` |
| RF-A07 Historial con filtros | `logistica/views.py: FiltroViaje, FiltroCarga` | `test_historial_con_filtros` |
| RF-A08 Dashboard | `logistica/views.py: DashboardLogisticaView` | `test_rn_a10_dashboard_desde_bd` |
| RN-A01 Identificación única | `Camion.patente unique` + validación de formato | `test_patente_unica_y_con_formato` |
| RN-A02 Mantenimiento / fuera de servicio | `validar_asignacion`, `cambiar_estado` | `test_rn_a02_camion_en_mantenimiento` |
| RN-A03 Sin superposición | `validar_asignacion` (camión y conductor) | `test_rn_a03_superposicion_de_camion_y_conductor` |
| RN-A04 Capacidad máxima | `validar_asignacion`; también al editar el peso de una carga | `test_rn_a04_capacidad_maxima` |
| RN-A05 Recursos completos antes de iniciar | `cambiar_estado` (≥ 1 carga) | `test_rn_a05_no_inicia_sin_cargas` |
| RN-A06 Secuencia de estados | `Viaje.TRANSICIONES` | `test_rn_a06_…`, `test_cancelacion_exige_motivo_y_libera_cargas` |
| RN-A07 Finalizado inmutable | transiciones + `destroy` + validación de edición | `test_rn_a07_finalizado_no_retrocede_ni_se_elimina` |
| RN-A08 Conductor sólo sus viajes | `get_queryset` filtrado + `roles_por_accion` | `test_rn_a08_conductor_solo_sus_viajes` |
| RN-A09 Conservación del historial | `on_delete=PROTECT`, sin borrado de viajes/cargas iniciados | `test_rn_a09_…` |
| RN-A10 Indicadores desde la BD | consultas agregadas en el backend | `test_rn_a10_dashboard_desde_bd` |

## Anexo B — Monitoreo térmico y gestión de alertas

| Código | Implementación | Prueba |
|---|---|---|
| RF-B01 Camiones (sede, conductor, estado) | `Camion.conductor_asignado` | — |
| RF-B02 Sensores | `monitoreo/models.py: Sensor` | `test_rn_b01_codigo_unico` |
| RF-B03 Lecturas simuladas | `monitoreo/servicios.py: registrar_lectura, simular_lecturas` | `test_simulacion_genera_alerta_sin_esperar_tiempo_real` |
| RF-B04 Condición actual | `core/termico.py: clasificar`, `EstadoCamionesView` | `test_clasificacion_de_lecturas`, `test_rn_b10_dashboard_y_estado_actual` |
| RF-B05 Alerta automática | `monitoreo/servicios.py: procesar_lectura` | `test_rn_b05_alerta_solo_si_supera_15_minutos` |
| RF-B06 Gestión de incidencias | `cambiar_estado_incidencia`, `SeguimientoIncidencia` | `test_rn_b08_resolucion_de_incidencias` |
| RF-B07 Historial con filtros | `FiltroLectura`, `FiltroAlerta` | — |
| RF-B08 Dashboard y gráficos | `DashboardMonitoreoView` | `test_rn_b10_dashboard_y_estado_actual` |
| RN-B01 Sensor único y en un solo vehículo | `codigo unique`, FK simple a camión | `test_rn_b01_codigo_unico` |
| RN-B02 Sólo sensores activos y asignados | `_validar_sensor` | `test_rn_b02_sensor_inactivo_o_sin_vehiculo` |
| RN-B03 Lectura válida, frecuencia 5 min | rango físico −40…40 °C, ≥ 5 min tras la última, no futura | `test_rn_b03_frecuencia_temperatura_y_fecha` |
| RN-B04 Rango normal −22…−18 inclusive | `core/termico.py` | `test_clasificacion_de_lecturas` |
| RN-B05 > −15 °C por más de 15 min | `core/termico.py: rachas_sobre` + `procesar_lectura` | `test_rn_b05_…`, `test_excursion_corta_no_genera_alerta` |
| RN-B06 > −12 °C por más de 15 min | `riesgo_perdida` en la incidencia | `test_rn_b06_riesgo_de_perdida` |
| RN-B07 Sin alertas duplicadas | restricción única (sensor, inicio_anomalia) | `test_rn_b07_sin_duplicados_y_nueva_anomalia_genera_nueva_alerta` |
| RN-B08 Pendiente → en atención → resuelta | rango normal recuperado + acciones registradas | `test_rn_b08_resolucion_de_incidencias` |
| RN-B09 Conductor sólo su vehículo; historial inmutable | filtros por conductor; sin PUT/DELETE | `test_rn_b09_…` (2 pruebas) |
| RN-B10 Indicadores desde la BD | consultas en el backend | `test_rn_b10_dashboard_y_estado_actual` |

## Anexo C — Trazabilidad y certificación de cadena de frío

| Código | Implementación | Prueba |
|---|---|---|
| RF-C01 Clientes | `core/models.py: Cliente` (RUT validado) | `test_rut_invalido` |
| RF-C02 Productos y lotes | `trazabilidad/models.py` | — |
| RF-C03 Transporte y entregas | `OperacionTransporte`, `servicios.cambiar_estado`, `registrar_entrega` | `test_rn_c07_emision_de_certificado` |
| RF-C04 Lecturas simuladas | `servicios.registrar_lectura`, `simular_lecturas` | `test_simulacion_por_escenario` |
| RF-C05 Evaluación automática | `servicios.analizar`, `evaluar` | `test_rn_c06_…`, `test_rn_c05_…` |
| RF-C06 Certificado PDF dinámico | `servicios.emitir_certificado`, `pdf.py` (ReportLab + QR) | `test_rn_c07_emision_de_certificado` |
| RF-C07 Historial con filtros | `FiltroOperacion`, `FiltroLote`, `FiltroCertificado` | — |
| RF-C08 Dashboard | `DashboardTrazabilidadView` | `test_rn_c10_dashboard` |
| RN-C01 Identificación única | `unique` en cliente (RUT), lote y certificado | — |
| RN-C02 Cliente y ≥ 1 lote propio | `OperacionSerializer.validate` | `test_rn_c02_…` |
| RN-C03 Lectura válida y en el período | `validar_nueva_lectura` | `test_rn_c03_…` |
| RN-C04 Rango normal | `core/termico.py` | `test_rn_c06_no_conforme_con_desviacion` |
| RN-C05 Anomalía crítica / riesgo de pérdida | `rachas_sobre` | `test_rn_c05_anomalia_critica_y_riesgo` |
| RN-C06 Conforme / no conforme / pendiente | `evaluar` | `test_rn_c06_…` (3 pruebas) |
| RN-C07 Requisitos y sin duplicados | `emitir_certificado` + `OneToOne` | `test_rn_c07_…` (2 pruebas) |
| RN-C08 Inmutable y verificable | sin PUT/DELETE, hash SHA-256, `/verificar/{codigo}/` | `test_rn_c08_…`, `test_integridad_detecta_alteracion` |
| RN-C09 Cliente sólo lo suyo; emisión restringida | `solo_cliente`, `roles_por_accion = {"emitir": CALIDAD}` | `test_rn_c09_cliente_solo_lo_suyo_y_no_emite` |
| RN-C10 Indicadores desde la BD | consultas en el backend | `test_rn_c10_dashboard` |
