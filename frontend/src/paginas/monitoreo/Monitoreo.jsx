import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  Bar, BarChart, CartesianGrid, ComposedChart, Legend, Line, LineChart, ReferenceArea, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { api } from "../../api/cliente";
import { useAuth } from "../../auth/AuthContext";
import Filtros from "../../componentes/Filtros";
import PaginaCrud from "../../componentes/PaginaCrud";
import {
  Campo, Cargando, Confirmar, Encabezado, Insignia, Modal, Paginacion, Tarjeta, Vacio, useAvisos, useManejarError,
} from "../../componentes/ui";
import { R } from "../../menu";
import { aInputFechaHora, desdeInputFechaHora, fechaHora, grados, hora, numero } from "../../utils/formato";
import { useListado, useOpciones, useRecurso } from "../../utils/hooks";
import { Dato } from "../logistica/Logistica";

const SEDES = { endpoint: "/sedes/", etiqueta: "nombre" };
const CONDICIONES = [
  { valor: "NORMAL", nombre: "Normal (-22 a -18 °C)" },
  { valor: "DESVIACION", nombre: "Desviación" },
  { valor: "CRITICA", nombre: "Crítica (sobre -15 °C)" },
];

/** Gráfico de temperaturas con la banda normal y los umbrales de la cadena de frío. */
export function GraficoTemperaturas({ datos, alto = 280 }) {
  const serie = datos.map((l) => ({ ...l, t: hora(l.fecha_hora), temperatura: Number(l.temperatura) }));
  return (
    <ResponsiveContainer width="100%" height={alto}>
      <LineChart data={serie} margin={{ top: 10, right: 20, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="t" minTickGap={30} />
        <YAxis domain={[-26, (max) => Math.max(-8, Math.ceil(max + 1))]} unit="°" />
        <Tooltip formatter={(v) => [`${v} °C`, "Temperatura"]} labelFormatter={(_, p) => (p?.[0] ? fechaHora(p[0].payload.fecha_hora) : "")} />
        <ReferenceArea y1={-22} y2={-18} fill="#2e9e6b" fillOpacity={0.1} />
        <ReferenceLine y={-15} stroke="#d97706" strokeDasharray="5 4" label={{ value: "-15 °C crítico", position: "insideTopRight", fontSize: 11 }} />
        <ReferenceLine y={-12} stroke="#c0392b" strokeDasharray="5 4" label={{ value: "-12 °C pérdida", position: "insideTopRight", fontSize: 11 }} />
        <Line dataKey="temperatura" stroke="#0b3a5b" dot={false} strokeWidth={2} isAnimationActive={false} />
      </LineChart>
    </ResponsiveContainer>
  );
}

/**
 * Gráfico de temperatura (eje izquierdo) y humedad relativa (eje derecho) de las lecturas
 * registradas, con la banda normal y los umbrales de la cadena de frío.
 */
export function GraficoTempHumedad({ datos, alto = 300 }) {
  const varios = datos.length > 1 && new Date(datos[datos.length - 1].fecha_hora).toDateString() !== new Date(datos[0].fecha_hora).toDateString();
  const serie = datos.map((l) => ({
    ...l,
    t: varios ? fechaHora(l.fecha_hora).slice(0, -3) : hora(l.fecha_hora),
    temperatura: Number(l.temperatura),
    humedad: l.humedad === null || l.humedad === undefined ? null : Number(l.humedad),
  }));
  const conHumedad = serie.some((l) => l.humedad !== null);
  return (
    <ResponsiveContainer width="100%" height={alto}>
      <ComposedChart data={serie} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="t" minTickGap={30} />
        <YAxis yAxisId="t" domain={[-26, (max) => Math.max(-8, Math.ceil(max + 1))]} unit="°" />
        {conHumedad && <YAxis yAxisId="h" orientation="right" domain={[0, 100]} unit="%" />}
        <Tooltip
          formatter={(v, n) => (n === "Humedad (%)" ? [`${numero(v)} %`, "Humedad"] : [`${numero(v)} °C`, "Temperatura"])}
          labelFormatter={(_, p) => (p?.[0] ? fechaHora(p[0].payload.fecha_hora) : "")}
        />
        <Legend />
        <ReferenceArea yAxisId="t" y1={-22} y2={-18} fill="#2e9e6b" fillOpacity={0.1} />
        <ReferenceLine yAxisId="t" y={-15} stroke="#d97706" strokeDasharray="5 4" label={{ value: "-15 °C crítico", position: "insideTopLeft", fontSize: 11 }} />
        <ReferenceLine yAxisId="t" y={-12} stroke="#c0392b" strokeDasharray="5 4" label={{ value: "-12 °C pérdida", position: "insideTopLeft", fontSize: 11 }} />
        {conHumedad && <Line yAxisId="h" dataKey="humedad" name="Humedad (%)" stroke="#5fa8d3" strokeDasharray="4 3" dot={false} strokeWidth={1.5} isAnimationActive={false} connectNulls />}
        <Line yAxisId="t" dataKey="temperatura" name="Temperatura (°C)" stroke="#0b3a5b" dot={false} strokeWidth={2} isAnimationActive={false} />
      </ComposedChart>
    </ResponsiveContainer>
  );
}

/* ------------------------------------------------------------------ */
export function Sensores() {
  const { tieneRol } = useAuth();
  const navegar = useNavigate();
  return (
    <PaginaCrud
      titulo="Sensores térmicos"
      alClicFila={(f) => navegar(`/monitoreo/sensores/${f.id}`)}
      descripcion="Registro y asignación de sensores a vehículos. Un sensor sólo puede estar en un vehículo a la vez (RF-B02, RN-B01)."
      endpoint="/monitoreo/sensores/"
      nombreRegistro="sensor"
      puedeEscribir={tieneRol(R.ADMIN, R.OPERACIONES)}
      columnas={[
        { titulo: "Código", render: (f) => <strong>{f.codigo}</strong> },
        { titulo: "Modelo", campo: "modelo" },
        { titulo: "Vehículo", render: (f) => f.camion_patente || <Insignia valor="PENDIENTE" texto="sin asignar" /> },
        { titulo: "Última lectura", render: (f) => (f.ultima_lectura ? <>{grados(f.ultima_lectura.temperatura)} <small>{fechaHora(f.ultima_lectura.fecha_hora)}</small></> : "—") },
        { titulo: "Estado", render: (f) => <Insignia valor={f.estado} texto={f.estado_nombre} /> },
      ]}
      filtros={[
        { nombre: "search", etiqueta: "Buscar", tipo: "texto" },
        { nombre: "estado", etiqueta: "Estado", catalogo: "estados_sensor" },
        { nombre: "camion", etiqueta: "Camión", api: { endpoint: "/camiones/", etiqueta: "patente" } },
      ]}
      campos={[
        { nombre: "codigo", etiqueta: "Código", requerido: true },
        { nombre: "modelo", etiqueta: "Modelo", requerido: true },
        { nombre: "camion", etiqueta: "Vehículo asignado", tipo: "select", vacio: "— Sin asignar —", api: { endpoint: "/camiones/", etiqueta: "patente" } },
        { nombre: "estado", etiqueta: "Estado", tipo: "select", catalogo: "estados_sensor", defecto: "ACTIVO" },
        { nombre: "fecha_instalacion", etiqueta: "Fecha de instalación", tipo: "fecha" },
        { nombre: "observaciones", etiqueta: "Observaciones" },
      ]}
    />
  );
}

/* ------------------------------------------------------------------ */
export function EstadoFlota() {
  const { tieneRol } = useAuth();
  const [params] = useSearchParams();
  const [sede, setSede] = useState(params.get("sede") || "");
  const { datos, recargar } = useRecurso("/monitoreo/estado-camiones/", { sede });
  const sedes = useOpciones("/sedes/", "nombre");
  const conductor = tieneRol(R.CONDUCTOR);
  return (
    <div>
      <Encabezado titulo={conductor ? "Mi camión" : "Estado térmico de la flota"} descripcion="Última temperatura registrada y condición térmica de cada vehículo (RF-B04). Haga clic en un camión para ver su detalle.">
        {!conductor && (
          <select value={sede} onChange={(e) => setSede(e.target.value)}>
            <option value="">Todas las sedes</option>
            {sedes.map((s) => <option key={s.valor} value={s.valor}>{s.nombre}</option>)}
          </select>
        )}
        <button className="btn" onClick={recargar}>Actualizar</button>
      </Encabezado>
      {!datos ? <Cargando /> : datos.length === 0 ? <Vacio texto={conductor ? "No tiene un vehículo con sensores asignado." : "No hay vehículos con sensores."} /> : (
        <div className="flota">
          {datos.map((c) => (
            <Link key={c.camion} to={`/monitoreo/camiones/${c.camion}`} title="Ver detalle del camión" className={`camion-tarjeta condicion-${(c.condicion || "sin").toLowerCase()}`}>
              <div className="camion-cab">
                <strong>{c.patente}</strong>
                <Insignia valor={c.condicion} />
              </div>
              <div className="camion-temp">
                {c.ultima_lectura ? grados(c.ultima_lectura.temperatura) : "Sin lecturas"}
                {c.ultima_lectura?.humedad !== null && c.ultima_lectura?.humedad !== undefined && <small> · {numero(c.ultima_lectura.humedad)} % HR</small>}
              </div>
              <div className="texto-suave">{c.ultima_lectura ? `${fechaHora(c.ultima_lectura.fecha_hora)} · ${c.ultima_lectura.sensor}` : ""}</div>
              <div className="texto-suave">{c.sede}{c.conductor ? ` · ${c.conductor}` : ""}</div>
              {c.alerta_activa && (
                <div className="alerta-banda">
                  ⚠ Alerta {c.alerta_activa.codigo}: {numero(c.alerta_activa.minutos)} min sobre -15 °C
                  {c.alerta_activa.riesgo_perdida && <strong> · RIESGO DE PÉRDIDA</strong>}
                </div>
              )}
              {c.incidencias_abiertas > 0 && !c.alerta_activa && <div className="texto-suave">{c.incidencias_abiertas} incidencia(s) por cerrar</div>}
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
export function Lecturas() {
  const { tieneRol } = useAuth();
  const listado = useListado("/monitoreo/lecturas/", {});
  const [modo, setModo] = useState(null);
  const sensores = useOpciones("/monitoreo/sensores/", (s) => `${s.codigo} · ${s.camion_patente || "sin vehículo"}`, { estado: "ACTIVO" });
  const conductor = tieneRol(R.CONDUCTOR);
  const sensorGrafico = listado.filtros.sensor;
  const { datos: serie } = useRecurso(sensorGrafico ? "/monitoreo/lecturas/" : null, { sensor: sensorGrafico, page_size: 200, ordering: "-fecha_hora", v: listado.datos?.count });

  return (
    <div>
      <Encabezado titulo="Lecturas térmicas" descripcion="Lecturas del sensor ESP32 y lecturas simuladas cada 5 minutos, con historial y filtros (RF-B03, RF-B07). Las lecturas no se modifican ni eliminan.">
        <button className="btn" onClick={() => setModo("manual")}>+ Registrar lectura</button>
        <button className="btn btn-primario" onClick={() => setModo("simular")}>Simular lecturas</button>
      </Encabezado>
      <Filtros
        valores={listado.filtros}
        alCambiar={listado.setFiltros}
        definicion={[
          { nombre: "sensor", etiqueta: "Sensor", api: { endpoint: "/monitoreo/sensores/", etiqueta: "codigo" } },
          ...(conductor ? [] : [
            { nombre: "camion", etiqueta: "Camión", api: { endpoint: "/camiones/", etiqueta: "patente" } },
            { nombre: "sede", etiqueta: "Sede", api: SEDES },
          ]),
          { nombre: "condicion", etiqueta: "Condición", opciones: CONDICIONES },
          { nombre: "dia_desde", etiqueta: "Desde", tipo: "fecha" },
          { nombre: "dia_hasta", etiqueta: "Hasta", tipo: "fecha" },
        ]}
      />
      {sensorGrafico && serie?.results?.length > 0 && (
        <div className="tarjeta">
          <h3>Últimas {serie.results.length} lecturas del sensor</h3>
          <GraficoTempHumedad datos={[...serie.results].reverse()} />
        </div>
      )}
      {!sensorGrafico && <p className="nota">Seleccione un sensor en los filtros para ver el gráfico de temperaturas.</p>}
      <div className="tarjeta">
        {listado.cargando && !listado.datos ? <Cargando /> : listado.filas.length === 0 ? <Vacio /> : (
          <table className="tabla">
            <thead><tr><th>Fecha y hora</th><th>Camión</th><th>Sensor</th><th>Sede</th><th>Temperatura</th><th>Humedad</th><th>Origen</th><th>Condición</th></tr></thead>
            <tbody>
              {listado.filas.map((l) => (
                <tr key={l.id}>
                  <td>{fechaHora(l.fecha_hora)}</td>
                  <td><Link to={`/monitoreo/camiones/${l.camion}`}>{l.camion_patente}</Link></td>
                  <td>{conductor ? l.sensor_codigo : <Link to={`/monitoreo/sensores/${l.sensor}`}>{l.sensor_codigo}</Link>}</td>
                  <td>{l.sede_nombre}</td>
                  <td><strong>{grados(l.temperatura)}</strong></td>
                  <td>{l.humedad === null || l.humedad === undefined ? "—" : `${numero(l.humedad)} %`}</td>
                  <td>{l.simulada ? "Simulada / manual" : "Sensor ESP32"}</td>
                  <td><Insignia valor={l.condicion} texto={l.condicion_nombre} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <Paginacion datos={listado.datos} pagina={listado.pagina} setPagina={listado.setPagina} />
      </div>
      <Modal titulo={modo === "simular" ? "Simular lecturas" : "Registrar lectura"} abierto={Boolean(modo)} alCerrar={() => setModo(null)}>
        {modo && <FormLectura modo={modo} sensores={sensores} alTerminar={() => { setModo(null); listado.recargar(); }} />}
      </Modal>
    </div>
  );
}

function FormLectura({ modo, sensores, alTerminar }) {
  const [v, setV] = useState({ sensor: "", temperatura: "-20", fecha_hora: aInputFechaHora(), escenario: "critica", cantidad: 6, inicio: "" });
  const [errores, setErrores] = useState({});
  const [ocupado, setOcupado] = useState(false);
  const { datos: escenarios } = useRecurso("/monitoreo/lecturas/escenarios/");
  const avisar = useAvisos();
  const manejarError = useManejarError();

  async function enviar(e) {
    e.preventDefault();
    setOcupado(true);
    setErrores({});
    try {
      const r = modo === "simular"
        ? await api.post("/monitoreo/lecturas/simular/", {
          sensor: v.sensor, escenario: v.escenario, cantidad: Number(v.cantidad), inicio: v.inicio ? desdeInputFechaHora(v.inicio) : null,
        })
        : await api.post("/monitoreo/lecturas/", { sensor: v.sensor, temperatura: v.temperatura, fecha_hora: desdeInputFechaHora(v.fecha_hora) });
      const alerta = r.alertas_generadas?.length || r.procesamiento?.alerta_generada;
      avisar(r.mensaje, alerta ? "alerta" : "exito");
      alTerminar();
    } catch (err) {
      setErrores(manejarError(err));
    } finally {
      setOcupado(false);
    }
  }
  const poner = (k) => (e) => setV({ ...v, [k]: e.target.value });
  return (
    <form className="formulario" onSubmit={enviar}>
      <div className="grilla-form">
        <Campo etiqueta="Sensor *" error={errores.sensor} ancho={2}>
          <select value={v.sensor} onChange={poner("sensor")}>
            <option value="">— Seleccione —</option>
            {sensores.map((s) => <option key={s.valor} value={s.valor}>{s.nombre}</option>)}
          </select>
        </Campo>
        {modo === "manual" ? (
          <>
            <Campo etiqueta="Temperatura (°C) *" error={errores.temperatura}><input type="number" step="0.1" value={v.temperatura} onChange={poner("temperatura")} /></Campo>
            <Campo etiqueta="Fecha y hora de la medición *" error={errores.fecha_hora}><input type="datetime-local" value={v.fecha_hora} onChange={poner("fecha_hora")} /></Campo>
          </>
        ) : (
          <>
            <Campo etiqueta="Escenario *" error={errores.escenario} ancho={2}>
              <select value={v.escenario} onChange={poner("escenario")}>
                {(escenarios || []).map((s) => <option key={s.valor} value={s.valor}>{s.valor} — {s.nombre}</option>)}
              </select>
            </Campo>
            <Campo etiqueta="Cantidad de lecturas *" error={errores.cantidad} ayuda={`Cubre ${Number(v.cantidad || 0) * 5} minutos (una cada 5 min)`}>
              <input type="number" min="1" max="288" value={v.cantidad} onChange={poner("cantidad")} />
            </Campo>
            <Campo etiqueta="Inicio (opcional)" error={errores.inicio} ayuda="Vacío: continúa desde la última lectura del sensor">
              <input type="datetime-local" value={v.inicio} onChange={poner("inicio")} />
            </Campo>
          </>
        )}
      </div>
      <p className="nota">El backend clasifica cada lectura y genera la alerta crítica si la temperatura supera -15 °C por más de 15 minutos continuos.</p>
      <div className="acciones-form"><button className="btn btn-primario" disabled={ocupado}>{ocupado ? "Procesando…" : modo === "simular" ? "Simular" : "Registrar"}</button></div>
    </form>
  );
}

/* ------------------------------------------------------------------ */
export function Alertas() {
  const listado = useListado("/monitoreo/alertas/", {});
  const [params, setParams] = useSearchParams();
  const detalle = params.get("ver");
  const setDetalle = (id) => {
    const p = new URLSearchParams(params);
    if (id) p.set("ver", id);
    else p.delete("ver");
    setParams(p, { replace: !id });
  };
  const { tieneRol } = useAuth();
  return (
    <div>
      <Encabezado titulo="Alertas e incidencias térmicas" descripcion="Alertas críticas generadas automáticamente y su gestión: pendiente → en atención → resuelta (RF-B05, RF-B06, RN-B08)." />
      <Filtros
        valores={listado.filtros}
        alCambiar={listado.setFiltros}
        definicion={[
          { nombre: "abiertas", etiqueta: "Abiertas", opciones: [{ valor: "true", nombre: "Pendientes o en atención" }, { valor: "false", nombre: "Resueltas" }] },
          { nombre: "estado", etiqueta: "Estado", catalogo: "estados_incidencia" },
          ...(tieneRol(R.CONDUCTOR) ? [] : [
            { nombre: "camion", etiqueta: "Camión", api: { endpoint: "/camiones/", etiqueta: "patente" } },
            { nombre: "sede", etiqueta: "Sede", api: SEDES },
          ]),
          { nombre: "riesgo_perdida", etiqueta: "Riesgo de pérdida", opciones: [{ valor: "true", nombre: "Sí" }, { valor: "false", nombre: "No" }] },
          { nombre: "fecha_desde", etiqueta: "Desde", tipo: "fecha" },
          { nombre: "fecha_hasta", etiqueta: "Hasta", tipo: "fecha" },
        ]}
      />
      <div className="tarjeta">
        {listado.cargando && !listado.datos ? <Cargando /> : listado.filas.length === 0 ? <Vacio texto="No hay alertas." /> : (
          <table className="tabla tabla-clic">
            <thead><tr><th>Código</th><th>Fecha alerta</th><th>Camión / sensor</th><th>Máx.</th><th>Duración</th><th>Anomalía</th><th>Riesgo</th><th>Estado</th></tr></thead>
            <tbody>
              {listado.filas.map((a) => (
                <tr key={a.id} onClick={() => setDetalle(a.id)}>
                  <td><strong>{a.codigo}</strong></td><td>{fechaHora(a.fecha_alerta)}</td>
                  <td>{a.camion_patente}<br /><small>{a.sensor_codigo} · {a.sede_nombre}</small></td>
                  <td>{grados(a.temperatura_maxima)}</td><td>{numero(a.minutos_sobre_umbral)} min</td>
                  <td>{a.anomalia_activa ? <Insignia valor="CRITICA" texto="en curso" /> : <Insignia valor="NORMAL" texto="terminada" />}</td>
                  <td>{a.riesgo_perdida ? <Insignia valor="CRITICA" texto="pérdida de carga" /> : "—"}</td>
                  <td><Insignia valor={a.estado} texto={a.estado_nombre} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <Paginacion datos={listado.datos} pagina={listado.pagina} setPagina={listado.setPagina} />
      </div>
      <Modal titulo="Incidencia térmica" abierto={Boolean(detalle)} alCerrar={() => setDetalle(null)} ancho={820}>
        {detalle && <DetalleAlerta id={detalle} alCambiar={listado.recargar} />}
      </Modal>
    </div>
  );
}

function DetalleAlerta({ id, alCambiar }) {
  const { tieneRol } = useAuth();
  const { datos: a, recargar } = useRecurso(`/monitoreo/alertas/${id}/`);
  const [texto, setTexto] = useState("");
  const [tipo, setTipo] = useState("ACCION");
  const [accion, setAccion] = useState(null);
  const [acciones, setAcciones] = useState("");
  const avisar = useAvisos();
  const manejarError = useManejarError();
  const desde = a ? new Date(new Date(a.inicio_anomalia).getTime() - 3600e3).toISOString() : null;
  const { datos: serie } = useRecurso(a ? "/monitoreo/lecturas/" : null, { sensor: a?.sensor, fecha_desde: desde, page_size: 200, ordering: "fecha_hora" });
  if (!a) return <Cargando />;
  const gestion = tieneRol(R.ADMIN, R.OPERACIONES);

  async function agregar(e) {
    e.preventDefault();
    try {
      await api.post(`/monitoreo/alertas/${id}/seguimiento/`, { tipo, texto });
      avisar("Registro agregado.");
      setTexto("");
      recargar();
    } catch (err) {
      manejarError(err);
    }
  }
  async function cambiar() {
    try {
      const r = await api.post(`/monitoreo/alertas/${id}/${accion}/`, accion === "resolver" ? { acciones_correctivas: acciones } : {});
      avisar(r.mensaje);
      recargar();
      alCambiar();
    } catch (err) {
      manejarError(err);
    }
    setAccion(null);
  }

  return (
    <div>
      <div className="detalle-cabecera">
        <div>
          <h2>{a.codigo} <Insignia valor={a.estado} texto={a.estado_nombre} /> {a.riesgo_perdida && <Insignia valor="CRITICA" texto="riesgo de pérdida de carga" />}</h2>
          <p>
            <Link to={`/monitoreo/camiones/${a.camion}`}>{a.camion_patente}</Link> ·{" "}
            {gestion ? <Link to={`/monitoreo/sensores/${a.sensor}`}>{a.sensor_codigo}</Link> : a.sensor_codigo} · {a.sede_nombre}{a.conductor_nombre ? ` · ${a.conductor_nombre}` : ""}
          </p>
        </div>
        {gestion && (
          <div className="botonera">
            {a.estado === "PENDIENTE" && <button className="btn btn-primario" onClick={() => setAccion("atender")}>Atender</button>}
            {a.estado === "EN_ATENCION" && <button className="btn btn-primario" onClick={() => setAccion("resolver")}>Resolver</button>}
          </div>
        )}
      </div>
      <div className="grilla-datos">
        <Dato t="Inicio de la anomalía" v={fechaHora(a.inicio_anomalia)} />
        <Dato t="Alerta generada" v={fechaHora(a.fecha_alerta)} />
        <Dato t="Fin de la anomalía" v={a.anomalia_activa ? "En curso" : fechaHora(a.fin_anomalia)} />
        <Dato t="Temperatura máxima" v={grados(a.temperatura_maxima)} />
        <Dato t="Minutos sobre -15 °C" v={numero(a.minutos_sobre_umbral)} />
        <Dato t="Riesgo de pérdida desde" v={fechaHora(a.fecha_riesgo_perdida)} />
      </div>
      {serie?.results?.length > 0 && <GraficoTempHumedad datos={serie.results} alto={240} />}
      {a.acciones_correctivas && (<><h4>Acciones correctivas</h4><p className="pre">{a.acciones_correctivas}</p></>)}
      <h4>Seguimiento</h4>
      <ol className="linea-tiempo">
        {a.seguimientos.map((s) => (
          <li key={s.id}><strong>{fechaHora(s.fecha_hora)}</strong> · {s.tipo_nombre} · <em>{s.usuario_nombre}</em><div>{s.texto}</div></li>
        ))}
      </ol>
      {a.estado !== "RESUELTA" && (
        <form className="fila-form" onSubmit={agregar}>
          <select value={tipo} onChange={(e) => setTipo(e.target.value)}>
            <option value="ACCION">Acción realizada</option>
            <option value="OBSERVACION">Observación</option>
          </select>
          <input value={texto} onChange={(e) => setTexto(e.target.value)} placeholder="Ej: se revisó el sello de la puerta de la cámara" />
          <button className="btn">Agregar</button>
        </form>
      )}
      <Confirmar
        abierto={Boolean(accion)}
        titulo={accion === "resolver" ? "Resolver incidencia" : "Atender incidencia"}
        mensaje={accion === "resolver" ? "Sólo se puede resolver si el vehículo volvió al rango normal (-22 a -18 °C) y hay acciones registradas." : "La incidencia pasará a «En atención»."}
        alConfirmar={cambiar}
        alCerrar={() => setAccion(null)}
      >
        {accion === "resolver" && (
          <Campo etiqueta="Acciones correctivas realizadas">
            <textarea rows={3} value={acciones} onChange={(e) => setAcciones(e.target.value)} />
          </Campo>
        )}
      </Confirmar>
    </div>
  );
}

/* ------------------------------------------------------------------ */
export function DashboardMonitoreo() {
  const navegar = useNavigate();
  const [horas, setHoras] = useState(24);
  const [sede, setSede] = useState("");
  const [camion, setCamion] = useState("");
  const { datos: d } = useRecurso("/monitoreo/dashboard/", { horas, sede, camion });
  const sedes = useOpciones("/sedes/", "nombre");
  const camiones = useOpciones("/camiones/", "patente");
  if (!d) return <Cargando />;
  const patente = camiones.find((c) => String(c.valor) === String(d.serie_camion))?.nombre;
  const filtroSede = sede ? `?sede=${sede}` : "";
  const irCamion = (e) => e?.activePayload?.[0] && navegar(`/monitoreo/camiones/${e.activePayload[0].payload.camion}`);
  const irSede = (e) => e?.activePayload?.[0] && navegar(`/monitoreo/lecturas?sede=${e.activePayload[0].payload.sede_id}`);
  return (
    <div>
      <Encabezado titulo="Panel de monitoreo térmico" descripcion={`Indicadores calculados por la API desde la base de datos · ${fechaHora(d.generado_en)}`}>
        <select value={horas} onChange={(e) => setHoras(e.target.value)}>
          <option value={6}>Últimas 6 h</option><option value={24}>Últimas 24 h</option><option value={168}>Últimos 7 días</option>
        </select>
        <select value={sede} onChange={(e) => setSede(e.target.value)}>
          <option value="">Todas las sedes</option>
          {sedes.map((s) => <option key={s.valor} value={s.valor}>{s.nombre}</option>)}
        </select>
      </Encabezado>
      <div className="kpis">
        <Tarjeta titulo="Vehículos monitoreados" valor={d.vehiculos_monitoreados} detalle={`${d.sensores_activos} sensores activos`} a={`/monitoreo/flota${sede ? `?sede=${sede}` : ""}`} />
        <Tarjeta titulo="Lecturas del período" valor={numero(d.lecturas.total)} detalle={`promedio ${grados(d.lecturas.promedio)}`} a={`/monitoreo/lecturas${filtroSede}`} />
        <Tarjeta titulo="Alertas activas" valor={d.alertas.activas} detalle={`${d.alertas.pendientes} pendientes · ${d.alertas.en_atencion} en atención`} tono={d.alertas.activas ? "rojo" : "verde"} a={`/monitoreo/alertas?abiertas=true${sede ? `&sede=${sede}` : ""}`} />
        <Tarjeta titulo="Riesgo de pérdida" valor={d.alertas.con_riesgo_perdida} tono={d.alertas.con_riesgo_perdida ? "rojo" : undefined} a={`/monitoreo/alertas?riesgo_perdida=true${sede ? `&sede=${sede}` : ""}`} />
        <Tarjeta titulo="Incidencias resueltas" valor={d.alertas.resueltas} tono="verde" a={`/monitoreo/alertas?estado=RESUELTA${sede ? `&sede=${sede}` : ""}`} />
        <Tarjeta titulo="Rango del período" valor={`${grados(d.lecturas.minima)} / ${grados(d.lecturas.maxima)}`} detalle="mínima / máxima" a={`/monitoreo/lecturas?ordering=-temperatura${sede ? `&sede=${sede}` : ""}`} />
      </div>
      <div className="tarjeta">
        <div className="tarjeta-cab">
          <h3>Temperatura y humedad {patente ? <>— <Link to={`/monitoreo/camiones/${d.serie_camion}`}>{patente}</Link></> : ""}</h3>
          <select value={camion} onChange={(e) => setCamion(e.target.value)}>
            <option value="">Camión con la lectura más reciente</option>
            {camiones.map((c) => <option key={c.valor} value={c.valor}>{c.nombre}</option>)}
          </select>
        </div>
        {d.serie.length ? <GraficoTempHumedad datos={d.serie} /> : <Vacio texto="Sin lecturas en el período." />}
      </div>
      <div className="grilla-2">
        <div className="tarjeta">
          <h3>Condición térmica por vehículo</h3>
          <small className="texto-suave">Haga clic en una barra para ver el detalle del camión.</small>
          <ResponsiveContainer width="100%" height={Math.max(220, d.por_camion.length * 34)}>
            <BarChart data={d.por_camion} layout="vertical" margin={{ left: 10 }} onClick={irCamion} style={{ cursor: "pointer" }}>
              <CartesianGrid strokeDasharray="3 3" horizontal={false} />
              <XAxis type="number" allowDecimals={false} />
              <YAxis type="category" dataKey="camion__patente" width={70} />
              <Tooltip />
              <Legend />
              <Bar dataKey="normales" name="Normal" stackId="a" fill="#2e9e6b" />
              <Bar dataKey="desviaciones" name="Desviación" stackId="a" fill="#d99a06" />
              <Bar dataKey="criticas" name="Crítica" stackId="a" fill="#c0392b" />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="tarjeta">
          <h3>Distribución por sede</h3>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={d.por_sede} onClick={irSede} style={{ cursor: "pointer" }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="sede" />
              <YAxis allowDecimals={false} />
              <Tooltip />
              <Legend />
              <Bar dataKey="normales" name="Normal" fill="#2e9e6b" />
              <Bar dataKey="desviaciones" name="Desviación" fill="#d99a06" />
              <Bar dataKey="criticas" name="Crítica" fill="#c0392b" />
            </BarChart>
          </ResponsiveContainer>
          <table className="tabla tabla-compacta">
            <thead><tr><th>Sede</th><th>Alertas abiertas</th></tr></thead>
            <tbody>
              {d.por_sede.map((s) => (
                <tr key={s.sede} className="fila-enlace" onClick={() => navegar(`/monitoreo/alertas?abiertas=true&sede=${s.sede_id}`)}>
                  <td>{s.sede}</td><td>{s.alertas_activas}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
