import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../../api/cliente";
import { useAuth } from "../../auth/AuthContext";
import Filtros from "../../componentes/Filtros";
import PaginaCrud from "../../componentes/PaginaCrud";
import {
  Campo, Cargando, Confirmar, Encabezado, Insignia, Modal, Paginacion, Tarjeta, Vacio, useAvisos, useManejarError,
} from "../../componentes/ui";
import { R } from "../../menu";
import { aInputFechaHora, desdeInputFechaHora, fecha, fechaHora, kg, numero } from "../../utils/formato";
import { useListado, useOpciones, useRecurso } from "../../utils/hooks";

const SEDES = { endpoint: "/sedes/", etiqueta: "nombre" };

/* ------------------------------------------------------------------ */
export function Rutas() {
  const { tieneRol } = useAuth();
  return (
    <PaginaCrud
      titulo="Rutas de transporte"
      descripcion="Origen, destino, distancia y duración estimada (RF-A03)."
      endpoint="/logistica/rutas/"
      nombreRegistro="ruta"
      femenino
      puedeEscribir={tieneRol(R.ADMIN, R.OPERACIONES)}
      columnas={[
        { titulo: "Código", render: (f) => <strong>{f.codigo}</strong> },
        { titulo: "Origen → destino", render: (f) => `${f.origen} → ${f.destino}` },
        { titulo: "Sede", campo: "sede_nombre" },
        { titulo: "Distancia", render: (f) => `${numero(f.distancia_km)} km` },
        { titulo: "Duración", render: (f) => `${Math.floor(f.duracion_estimada_min / 60)} h ${f.duracion_estimada_min % 60} min` },
        { titulo: "Mapa", render: (f) => (f.origen_lat !== null && f.destino_lat !== null ? <Insignia valor="ACTIVO" texto="con coordenadas" /> : <Insignia valor="PENDIENTE" texto="sin coordenadas" />) },
        { titulo: "Estado", render: (f) => <Insignia valor={f.activa ? "ACTIVO" : "INACTIVO"} texto={f.activa ? "activa" : "inactiva"} /> },
      ]}
      filtros={[{ nombre: "search", etiqueta: "Buscar", tipo: "texto" }, { nombre: "sede", etiqueta: "Sede", api: SEDES }]}
      campos={[
        { nombre: "codigo", etiqueta: "Código", requerido: true },
        { nombre: "sede", etiqueta: "Sede", tipo: "select", api: SEDES, requerido: true },
        { nombre: "origen", etiqueta: "Origen", requerido: true },
        { nombre: "destino", etiqueta: "Destino", requerido: true },
        { nombre: "distancia_km", etiqueta: "Distancia estimada (km)", tipo: "numero", requerido: true },
        { nombre: "duracion_estimada_min", etiqueta: "Duración aproximada (min)", tipo: "numero", requerido: true },
        { nombre: "descripcion", etiqueta: "Descripción", ancho: 2 },
        { nombre: "origen_lat", etiqueta: "Latitud del origen", tipo: "numero", ayuda: "Opcional: si se deja vacía y el origen es una ciudad conocida, se completa sola" },
        { nombre: "origen_lng", etiqueta: "Longitud del origen", tipo: "numero" },
        { nombre: "destino_lat", etiqueta: "Latitud del destino", tipo: "numero", ayuda: "Ej.: Castro -42.48, -73.7624" },
        { nombre: "destino_lng", etiqueta: "Longitud del destino", tipo: "numero" },
        { nombre: "activa", etiqueta: "Activa", tipo: "check", defecto: true },
      ]}
    />
  );
}

/* ------------------------------------------------------------------ */
export function Cargas() {
  return (
    <PaginaCrud
      titulo="Cargas"
      descripcion="Productos a transportar: tipo, cantidad, peso, cliente y condiciones de conservación (RF-A04). Se asignan a un viaje al programarlo."
      endpoint="/logistica/cargas/"
      nombreRegistro="carga"
      femenino
      puedeEscribir
      puedeEditarFila={(f) => !f.viaje_estado || f.viaje_estado === "PROGRAMADO"}
      columnas={[
        { titulo: "Código", render: (f) => <strong>{f.codigo}</strong> },
        { titulo: "Producto", render: (f) => <>{f.tipo_producto_nombre}<br /><small>{f.descripcion}</small></> },
        { titulo: "Cliente", campo: "cliente_nombre" },
        { titulo: "Cantidad", render: (f) => `${f.cantidad} bultos` },
        { titulo: "Peso", render: (f) => kg(f.peso_kg) },
        { titulo: "Conservación", render: (f) => `${f.temperatura_min} a ${f.temperatura_max} °C` },
        { titulo: "Viaje", render: (f) => (f.viaje_codigo ? <>{f.viaje_codigo} <Insignia valor={f.viaje_estado} /></> : <Insignia valor="PENDIENTE" texto="sin asignar" />) },
      ]}
      filtros={[
        { nombre: "search", etiqueta: "Buscar", tipo: "texto" },
        { nombre: "cliente", etiqueta: "Cliente", api: { endpoint: "/clientes/", etiqueta: "razon_social" } },
        { nombre: "tipo_producto", etiqueta: "Tipo", catalogo: "tipos_producto" },
        { nombre: "sin_viaje", etiqueta: "Asignación", opciones: [{ valor: "true", nombre: "Sin viaje" }, { valor: "false", nombre: "Con viaje" }] },
        { nombre: "estado_viaje", etiqueta: "Estado del viaje", catalogo: "estados_viaje" },
      ]}
      campos={[
        { nombre: "cliente", etiqueta: "Cliente destinatario", tipo: "select", api: { endpoint: "/clientes/", etiqueta: "razon_social", params: { activo: true } }, requerido: true, ancho: 2 },
        { nombre: "tipo_producto", etiqueta: "Tipo de producto", tipo: "select", catalogo: "tipos_producto", requerido: true },
        { nombre: "descripcion", etiqueta: "Descripción", requerido: true },
        { nombre: "cantidad", etiqueta: "Cantidad (bultos)", tipo: "numero", requerido: true },
        { nombre: "peso_kg", etiqueta: "Peso (kg)", tipo: "numero", requerido: true },
        { nombre: "temperatura_min", etiqueta: "Temp. mínima (°C)", tipo: "numero", defecto: -22 },
        { nombre: "temperatura_max", etiqueta: "Temp. máxima (°C)", tipo: "numero", defecto: -18 },
        { nombre: "condiciones_conservacion", etiqueta: "Condiciones de conservación", ancho: 2 },
      ]}
    />
  );
}

/* ------------------------------------------------------------------ */
export function Viajes() {
  const { usuario, tieneRol } = useAuth();
  const gestion = tieneRol(R.ADMIN, R.OPERACIONES);
  const listado = useListado("/logistica/viajes/", gestion ? {} : { ordering: "-salida_programada" });
  const [formulario, setFormulario] = useState(null);
  const [params, setParams] = useSearchParams();
  const detalle = params.get("ver");
  const setDetalle = (id) => {
    const p = new URLSearchParams(params);
    if (id) p.set("ver", id);
    else p.delete("ver");
    setParams(p, { replace: !id });
  };

  return (
    <div>
      <Encabezado
        titulo={gestion ? "Viajes" : "Mis viajes"}
        descripcion={gestion
          ? "Programación, asignación de recursos, seguimiento e historial de operaciones (RF-A05 a RF-A07)."
          : `Viajes asignados a ${usuario.nombre_completo}. Puede iniciar y finalizar sus viajes (RN-A08).`}
      >
        {gestion && <button className="btn btn-primario" onClick={() => setFormulario({})}>+ Programar viaje</button>}
      </Encabezado>
      <Filtros
        valores={listado.filtros}
        alCambiar={listado.setFiltros}
        definicion={[
          { nombre: "search", etiqueta: "Buscar", tipo: "texto", placeholder: "Código, patente, conductor…" },
          { nombre: "estado", etiqueta: "Estado", catalogo: "estados_viaje" },
          ...(gestion ? [
            { nombre: "sede", etiqueta: "Sede", api: SEDES },
            { nombre: "camion", etiqueta: "Camión", api: { endpoint: "/camiones/", etiqueta: "patente" } },
            { nombre: "conductor", etiqueta: "Conductor", api: { endpoint: "/conductores/", etiqueta: "nombre" } },
          ] : []),
          { nombre: "fecha_desde", etiqueta: "Desde", tipo: "fecha" },
          { nombre: "fecha_hasta", etiqueta: "Hasta", tipo: "fecha" },
        ]}
      />
      <div className="tarjeta">
        {listado.cargando && !listado.datos ? <Cargando /> : listado.filas.length === 0 ? <Vacio /> : (
          <div className="tabla-scroll">
            <table className="tabla tabla-clic">
              <thead>
                <tr><th>Código</th><th>Salida programada</th><th>Ruta</th><th>Camión</th><th>Conductor</th><th>Carga</th><th>Estado</th></tr>
              </thead>
              <tbody>
                {listado.filas.map((v) => (
                  <tr key={v.id} onClick={() => setDetalle(v.id)}>
                    <td><strong>{v.codigo}</strong></td>
                    <td>{fechaHora(v.salida_programada)}</td>
                    <td>{v.ruta_detalle.origen} → {v.ruta_detalle.destino}<br /><small>{v.sede_nombre}</small></td>
                    <td>{v.camion_patente}</td>
                    <td>{v.conductor_nombre}</td>
                    <td>{kg(v.peso_total_kg)} <small>/ {kg(v.camion_capacidad_kg)}</small></td>
                    <td><Insignia valor={v.estado} texto={v.estado_nombre} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <Paginacion datos={listado.datos} pagina={listado.pagina} setPagina={listado.setPagina} />
      </div>
      <Modal titulo={formulario?.id ? `Editar viaje ${formulario.codigo}` : "Programar viaje"} abierto={Boolean(formulario)} alCerrar={() => setFormulario(null)} ancho={780}>
        {formulario && <FormularioViaje viaje={formulario} alTerminar={() => { setFormulario(null); listado.recargar(); }} />}
      </Modal>
      <Modal titulo="Detalle del viaje" abierto={Boolean(detalle)} alCerrar={() => setDetalle(null)} ancho={820}>
        {detalle && (
          <DetalleViaje
            id={detalle}
            gestion={gestion}
            alCambiar={listado.recargar}
            alEditar={(v) => { setDetalle(null); setFormulario(v); }}
            alEliminar={() => { setDetalle(null); listado.recargar(); }}
          />
        )}
      </Modal>
    </div>
  );
}

function FormularioViaje({ viaje, alTerminar }) {
  const [v, setV] = useState({
    camion: viaje.camion || "", conductor: viaje.conductor || "", ruta: viaje.ruta || "",
    salida_programada: aInputFechaHora(viaje.salida_programada || new Date(Date.now() + 3600e3)),
    cargas: viaje.cargas || [], observaciones: viaje.observaciones || "",
  });
  const [errores, setErrores] = useState({});
  const [ocupado, setOcupado] = useState(false);
  const avisar = useAvisos();
  const manejarError = useManejarError();
  const camiones = useOpciones("/camiones/", (c) => `${c.patente} · ${c.sede_nombre} · ${numero(c.capacidad_kg)} kg · ${c.estado_nombre}`);
  const conductores = useOpciones("/conductores/", (c) => `${c.nombre} · ${c.sede_nombre} · ${c.disponibilidad_nombre}`);
  const rutas = useOpciones("/logistica/rutas/", (r) => `${r.codigo}: ${r.origen} → ${r.destino} (${r.duracion_estimada_min} min)`, { activa: true });
  const [cargasLibres, setCargasLibres] = useState([]);
  const [capacidades, setCapacidades] = useState({});

  useEffect(() => {
    api.todos("/logistica/cargas/", { sin_viaje: true }).then((libres) => setCargasLibres([...(viaje.cargas_detalle || []), ...libres]));
    api.todos("/camiones/").then((cs) => setCapacidades(Object.fromEntries(cs.map((c) => [c.id, Number(c.capacidad_kg)]))));
  }, [viaje]);

  const peso = useMemo(() => cargasLibres.filter((c) => v.cargas.map(String).includes(String(c.id))).reduce((s, c) => s + Number(c.peso_kg), 0), [v.cargas, cargasLibres]);
  const capacidad = capacidades[v.camion];

  async function enviar(e) {
    e.preventDefault();
    setOcupado(true);
    setErrores({});
    const datos = { ...v, salida_programada: desdeInputFechaHora(v.salida_programada), cargas: v.cargas.map(Number) };
    try {
      if (viaje.id) await api.patch(`/logistica/viajes/${viaje.id}/`, datos);
      else await api.post("/logistica/viajes/", datos);
      avisar(viaje.id ? "Viaje actualizado." : "Viaje programado correctamente.");
      alTerminar();
    } catch (err) {
      setErrores(manejarError(err));
    } finally {
      setOcupado(false);
    }
  }

  const select = (nombre, opciones) => (
    <select value={v[nombre]} onChange={(e) => setV({ ...v, [nombre]: e.target.value })}>
      <option value="">— Seleccione —</option>
      {opciones.map((o) => <option key={o.valor} value={o.valor}>{o.nombre}</option>)}
    </select>
  );

  return (
    <form className="formulario" onSubmit={enviar}>
      <p className="nota">El sistema verifica en el servidor la disponibilidad del camión y del conductor, la superposición de horarios y la capacidad de carga.</p>
      <div className="grilla-form">
        <Campo etiqueta="Camión *" error={errores.camion}>{select("camion", camiones)}</Campo>
        <Campo etiqueta="Conductor *" error={errores.conductor}>{select("conductor", conductores)}</Campo>
        <Campo etiqueta="Ruta *" error={errores.ruta} ancho={2}>{select("ruta", rutas)}</Campo>
        <Campo etiqueta="Salida programada *" error={errores.salida_programada}>
          <input type="datetime-local" value={v.salida_programada} onChange={(e) => setV({ ...v, salida_programada: e.target.value })} />
        </Campo>
        <Campo etiqueta="Observaciones" error={errores.observaciones}>
          <input value={v.observaciones} onChange={(e) => setV({ ...v, observaciones: e.target.value })} />
        </Campo>
        <Campo etiqueta={`Cargas a transportar — ${kg(peso)}${capacidad ? ` de ${kg(capacidad)}` : ""}`} error={errores.cargas} ancho={2}>
          {capacidad && peso > capacidad && <small className="campo-mensaje">Supera la capacidad del camión.</small>}
          <div className="lista-check lista-alta">
            {cargasLibres.length === 0 && <small className="campo-ayuda">No hay cargas sin asignar. Regístrelas en «Cargas».</small>}
            {cargasLibres.map((c) => (
              <label key={c.id} className="check-item">
                <input
                  type="checkbox"
                  checked={v.cargas.map(String).includes(String(c.id))}
                  onChange={(e) => setV({ ...v, cargas: e.target.checked ? [...v.cargas, c.id] : v.cargas.filter((x) => String(x) !== String(c.id)) })}
                />
                <span><strong>{c.codigo}</strong> · {c.descripcion} · {c.cliente_nombre} · {kg(c.peso_kg)}</span>
              </label>
            ))}
          </div>
        </Campo>
      </div>
      {errores.non_field_errors && <div className="error-general">{errores.non_field_errors.join(" ")}</div>}
      <div className="acciones-form">
        <button className="btn btn-primario" disabled={ocupado}>{ocupado ? "Guardando…" : viaje.id ? "Guardar cambios" : "Programar viaje"}</button>
      </div>
    </form>
  );
}

function DetalleViaje({ id, gestion, alCambiar, alEditar, alEliminar }) {
  const { datos: v, recargar } = useRecurso(`/logistica/viajes/${id}/`);
  const { datos: historial, recargar: recargarHistorial } = useRecurso(`/logistica/viajes/${id}/historial/`);
  const [accion, setAccion] = useState(null);
  const [motivo, setMotivo] = useState("");
  const avisar = useAvisos();
  const manejarError = useManejarError();
  if (!v) return <Cargando />;

  async function ejecutar() {
    try {
      if (accion === "eliminar") {
        await api.eliminar(`/logistica/viajes/${id}/`);
        avisar("Viaje eliminado.");
        alEliminar();
        return;
      }
      const r = await api.post(`/logistica/viajes/${id}/${accion}/`, accion === "cancelar" ? { motivo } : {});
      avisar(r.mensaje);
      recargar();
      recargarHistorial();
      alCambiar();
    } catch (e) {
      manejarError(e);
    }
    setAccion(null);
    setMotivo("");
  }

  const textos = { iniciar: "Iniciar viaje", finalizar: "Finalizar viaje", cancelar: "Cancelar viaje", eliminar: "Eliminar viaje" };
  return (
    <div>
      <div className="detalle-cabecera">
        <div>
          <h2>{v.codigo} <Insignia valor={v.estado} texto={v.estado_nombre} /></h2>
          <p>{v.ruta_detalle.origen} → {v.ruta_detalle.destino} · {numero(v.ruta_detalle.distancia_km)} km · {v.sede_nombre}</p>
        </div>
        <div className="botonera">
          {v.acciones_permitidas.map((a) => (
            <button key={a} className={`btn ${a === "cancelar" ? "btn-peligro-suave" : "btn-primario"}`} onClick={() => setAccion(a)}>{textos[a]}</button>
          ))}
          {gestion && v.estado === "PROGRAMADO" && (
            <>
              <button className="btn" onClick={() => alEditar(v)}>Editar</button>
              <button className="btn btn-peligro-suave" onClick={() => setAccion("eliminar")}>Eliminar</button>
            </>
          )}
        </div>
      </div>
      <div className="grilla-datos">
        <Dato t="Camión" v={<><Link to={`/monitoreo/camiones/${v.camion}`}>{v.camion_patente}</Link> (capacidad {kg(v.camion_capacidad_kg)})</>} />
        <Dato t="Conductor" v={v.conductor_nombre} />
        <Dato t="Salida programada" v={fechaHora(v.salida_programada)} />
        <Dato t="Llegada estimada" v={fechaHora(v.llegada_estimada)} />
        <Dato t="Inicio real" v={fechaHora(v.inicio_real)} />
        <Dato t="Fin real" v={fechaHora(v.fin_real)} />
        {v.motivo_cancelacion && <Dato t="Motivo de cancelación" v={v.motivo_cancelacion} />}
        {v.observaciones && <Dato t="Observaciones" v={v.observaciones} />}
      </div>
      <h4>Cargas ({kg(v.peso_total_kg)})</h4>
      {v.cargas_detalle.length === 0 ? <Vacio texto="Sin cargas asignadas: el viaje no puede iniciar (RN-A05)." /> : (
        <table className="tabla tabla-compacta">
          <thead><tr><th>Código</th><th>Producto</th><th>Cliente</th><th>Cantidad</th><th>Peso</th><th>Conservación</th></tr></thead>
          <tbody>
            {v.cargas_detalle.map((c) => (
              <tr key={c.id}><td>{c.codigo}</td><td>{c.descripcion}</td><td>{c.cliente_nombre}</td><td>{c.cantidad}</td><td>{kg(c.peso_kg)}</td><td>{c.temperatura_min} a {c.temperatura_max} °C</td></tr>
            ))}
          </tbody>
        </table>
      )}
      <h4>Seguimiento de estados</h4>
      <ol className="linea-tiempo">
        {(historial || []).map((h) => (
          <li key={h.id}>
            <Insignia valor={h.estado_nuevo} /> <strong>{fechaHora(h.fecha_hora)}</strong> · {h.usuario_nombre}
            {h.observacion && <div className="texto-suave">{h.observacion}</div>}
          </li>
        ))}
      </ol>
      <Confirmar
        abierto={Boolean(accion)}
        titulo={textos[accion] || ""}
        mensaje={accion === "eliminar" ? "Sólo se eliminan viajes que no han iniciado. Las cargas quedarán sin asignar." : `¿Confirma ${(textos[accion] || "").toLowerCase()} ${v.codigo}? Se registrará la fecha y hora actual.`}
        peligro={accion === "cancelar" || accion === "eliminar"}
        alConfirmar={ejecutar}
        alCerrar={() => setAccion(null)}
      >
        {accion === "cancelar" && (
          <Campo etiqueta="Motivo de la cancelación *">
            <input value={motivo} onChange={(e) => setMotivo(e.target.value)} />
          </Campo>
        )}
      </Confirmar>
    </div>
  );
}

export const Dato = ({ t, v }) => (
  <div className="dato"><span>{t}</span><strong>{v ?? "—"}</strong></div>
);

/* ------------------------------------------------------------------ */
export function DashboardLogistica() {
  const navegar = useNavigate();
  const [sede, setSede] = useState("");
  const { datos: d } = useRecurso("/logistica/dashboard/", { sede });
  const sedes = useOpciones("/sedes/", "nombre");
  if (!d) return <Cargando />;
  const conSede = (ruta, campo = "sede") => (sede ? `${ruta}${ruta.includes("?") ? "&" : "?"}${campo}=${sede}` : ruta);
  const irSede = (e) => e?.activePayload?.[0] && navegar(`/logistica/viajes?sede=${e.activePayload[0].payload.sede}`);
  return (
    <div>
      <Encabezado titulo="Panel operacional" descripcion={`Indicadores calculados por la API desde la base de datos · actualizado ${fechaHora(d.generado_en)}`}>
        <select value={sede} onChange={(e) => setSede(e.target.value)}>
          <option value="">Todas las sedes</option>
          {sedes.map((s) => <option key={s.valor} value={s.valor}>{s.nombre}</option>)}
        </select>
      </Encabezado>
      <div className="kpis">
        <Tarjeta titulo="Camiones disponibles" valor={`${d.camiones.disponibles} / ${d.camiones.total}`} detalle={`${d.camiones.por_estado.MANTENIMIENTO} en mantenimiento · ${d.camiones.por_estado.FUERA_SERVICIO} fuera de servicio`} tono="verde" a={conSede("/maestros/camiones?estado=DISPONIBLE")} />
        <Tarjeta titulo="Conductores disponibles" valor={`${d.conductores.disponibles} / ${d.conductores.total}`} a={conSede("/maestros/conductores?disponibilidad=DISPONIBLE")} />
        <Tarjeta titulo="Viajes programados" valor={d.viajes.programados} tono="violeta" a={conSede("/logistica/viajes?estado=PROGRAMADO")} />
        <Tarjeta titulo="Viajes en curso" valor={d.viajes.en_curso} tono="azul" a={conSede("/logistica/viajes?estado=EN_CURSO")} />
        <Tarjeta titulo="Viajes finalizados" valor={d.viajes.finalizados} detalle={`${d.viajes.cancelados} cancelados`} a={conSede("/logistica/viajes?estado=FINALIZADO")} />
        <Tarjeta titulo="Carga transportada" valor={kg(d.kg_transportados)} detalle="viajes finalizados" a={conSede("/logistica/cargas?estado_viaje=FINALIZADO")} />
      </div>
      <div className="grilla-2">
        <div className="tarjeta">
          <h3>Operaciones por sede</h3>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={d.por_sede} onClick={irSede} style={{ cursor: "pointer" }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="sede_nombre" />
              <YAxis allowDecimals={false} />
              <Tooltip />
              <Legend />
              <Bar dataKey="programados" name="Programados" stackId="a" fill="#7c6fd6" />
              <Bar dataKey="en_curso" name="En curso" stackId="a" fill="#1f7fc4" />
              <Bar dataKey="finalizados" name="Finalizados" stackId="a" fill="#9aa9b7" />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="tarjeta">
          <h3><Link to={conSede("/logistica/viajes?estado=FINALIZADO")}>Viajes finalizados</Link> (últimos 14 días)</h3>
          <ResponsiveContainer width="100%" height={260}>
            <LineChart data={d.finalizados_por_dia.map((x) => ({ ...x, dia: fecha(x.dia).slice(0, 5) }))}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="dia" />
              <YAxis allowDecimals={false} />
              <Tooltip />
              <Line dataKey="total" name="Finalizados" stroke="#0b3a5b" strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>
      <div className="grilla-2">
        <div className="tarjeta">
          <h3>Disponibilidad de camiones por sede</h3>
          <table className="tabla tabla-compacta">
            <thead><tr><th>Sede</th><th>Camiones</th><th>Disponibles</th><th>En curso</th><th>Programados</th></tr></thead>
            <tbody>
              {d.por_sede.map((s) => (
                <tr key={s.sede} className="fila-enlace" onClick={() => navegar(`/maestros/camiones?sede=${s.sede}`)} title="Ver camiones de la sede">
                  <td>{s.sede_nombre}</td><td>{s.camiones}</td><td>{s.camiones_disponibles}</td><td>{s.en_curso}</td><td>{s.programados}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="tarjeta">
          <h3><Link to={conSede("/logistica/viajes?estado=PROGRAMADO")}>Próximas salidas</Link></h3>
          {d.proximos_viajes.length === 0 ? <Vacio texto="No hay viajes programados." /> : (
            <table className="tabla tabla-compacta">
              <thead><tr><th>Salida</th><th>Viaje</th><th>Ruta</th><th>Camión</th></tr></thead>
              <tbody>
                {d.proximos_viajes.map((v) => (
                  <tr key={v.id} className="fila-enlace" onClick={() => navegar(`/logistica/viajes?ver=${v.id}`)} title="Ver viaje">
                    <td>{fechaHora(v.salida_programada)}</td><td>{v.codigo}</td><td>{v.ruta}</td><td>{v.camion}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
}
