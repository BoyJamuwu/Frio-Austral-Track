import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis, Cell } from "recharts";
import { api } from "../../api/cliente";
import { useAuth } from "../../auth/AuthContext";
import Filtros from "../../componentes/Filtros";
import Formulario from "../../componentes/Formulario";
import PaginaCrud from "../../componentes/PaginaCrud";
import {
  Campo, Cargando, Confirmar, Encabezado, Insignia, Modal, Paginacion, Tarjeta, Vacio, useAvisos, useManejarError,
} from "../../componentes/ui";
import { R } from "../../menu";
import { aInputFechaHora, desdeInputFechaHora, fecha, fechaHora, grados, kg } from "../../utils/formato";
import { useListado, useOpciones, useRecurso } from "../../utils/hooks";
import { Dato } from "../logistica/Logistica";
import { GraficoTempHumedad } from "../monitoreo/Monitoreo";

const CLIENTES = { endpoint: "/clientes/", etiqueta: "razon_social" };

/* ------------------------------------------------------------------ */
export function Productos() {
  const { tieneRol } = useAuth();
  return (
    <PaginaCrud
      titulo="Productos"
      descripcion="Productos transportados y sus condiciones de conservación (RF-C02)."
      endpoint="/trazabilidad/productos/"
      nombreRegistro="producto"
      puedeEscribir={tieneRol(R.ADMIN, R.CALIDAD)}
      columnas={[
        { titulo: "Código", render: (f) => <strong>{f.codigo}</strong> },
        { titulo: "Nombre", campo: "nombre" },
        { titulo: "Tipo", campo: "tipo_nombre" },
        { titulo: "Conservación", render: (f) => `${f.temperatura_min} a ${f.temperatura_max} °C` },
        { titulo: "Estado", render: (f) => <Insignia valor={f.activo ? "ACTIVO" : "INACTIVO"} /> },
      ]}
      filtros={[{ nombre: "search", etiqueta: "Buscar", tipo: "texto" }, { nombre: "tipo", etiqueta: "Tipo", catalogo: "tipos_producto_trazabilidad" }]}
      campos={[
        { nombre: "codigo", etiqueta: "Código", requerido: true },
        { nombre: "nombre", etiqueta: "Nombre", requerido: true },
        { nombre: "tipo", etiqueta: "Tipo", tipo: "select", catalogo: "tipos_producto_trazabilidad", requerido: true },
        { nombre: "descripcion", etiqueta: "Descripción" },
        { nombre: "temperatura_min", etiqueta: "Temp. mínima (°C)", tipo: "numero", defecto: -22 },
        { nombre: "temperatura_max", etiqueta: "Temp. máxima (°C)", tipo: "numero", defecto: -18 },
        { nombre: "condiciones_conservacion", etiqueta: "Condiciones de conservación", ancho: 2, defecto: "Congelado entre -22 °C y -18 °C" },
        { nombre: "activo", etiqueta: "Activo", tipo: "check", defecto: true },
      ]}
    />
  );
}

export function Lotes() {
  const { tieneRol } = useAuth();
  const cliente = tieneRol(R.CLIENTE);
  return (
    <PaginaCrud
      titulo={cliente ? "Mis lotes" : "Lotes"}
      descripcion="Lotes de producto con identificación única, cantidad, peso y condiciones de conservación (RF-C02)."
      endpoint="/trazabilidad/lotes/"
      nombreRegistro="lote"
      puedeEscribir={tieneRol(R.ADMIN, R.CALIDAD)}
      puedeEditarFila={(f) => !f.operaciones.some((o) => o.estado !== "CANCELADA")}
      columnas={[
        { titulo: "Lote", render: (f) => <strong>{f.codigo}</strong> },
        { titulo: "Producto", campo: "producto_nombre" },
        ...(cliente ? [] : [{ titulo: "Cliente", campo: "cliente_nombre" }]),
        { titulo: "Cantidad", render: (f) => `${f.cantidad} cajas` },
        { titulo: "Peso", render: (f) => kg(f.peso_kg) },
        { titulo: "Producción / venc.", render: (f) => `${fecha(f.fecha_produccion)} / ${fecha(f.fecha_vencimiento)}` },
        { titulo: "Operaciones", render: (f) => (f.operaciones.length ? f.operaciones.map((o) => (
          <div key={o.id}><Link to={`/trazabilidad/operaciones/${o.id}`}>{o.codigo}</Link> <Insignia valor={o.estado_cumplimiento} /></div>
        )) : "—") },
      ]}
      filtros={[
        { nombre: "search", etiqueta: "Buscar", tipo: "texto" },
        { nombre: "producto", etiqueta: "Producto", api: { endpoint: "/trazabilidad/productos/", etiqueta: "nombre" } },
        ...(cliente ? [] : [{ nombre: "cliente", etiqueta: "Cliente", api: CLIENTES }]),
        { nombre: "fecha_desde", etiqueta: "Producción desde", tipo: "fecha" },
        { nombre: "fecha_hasta", etiqueta: "Producción hasta", tipo: "fecha" },
      ]}
      campos={[
        { nombre: "codigo", etiqueta: "Código de lote", requerido: true },
        { nombre: "producto", etiqueta: "Producto", tipo: "select", api: { endpoint: "/trazabilidad/productos/", etiqueta: "nombre", params: { activo: true } }, requerido: true },
        { nombre: "cliente", etiqueta: "Cliente", tipo: "select", api: { ...CLIENTES, params: { activo: true } }, requerido: true, ancho: 2 },
        { nombre: "cantidad", etiqueta: "Cantidad (cajas)", tipo: "numero", requerido: true },
        { nombre: "peso_kg", etiqueta: "Peso (kg)", tipo: "numero", requerido: true },
        { nombre: "fecha_produccion", etiqueta: "Fecha de producción", tipo: "fecha", requerido: true },
        { nombre: "fecha_vencimiento", etiqueta: "Fecha de vencimiento", tipo: "fecha", requerido: true },
        { nombre: "condiciones_conservacion", etiqueta: "Condiciones de conservación", ancho: 2, ayuda: "Vacío: se copian las del producto" },
      ]}
    />
  );
}

/* ------------------------------------------------------------------ */
export function Operaciones() {
  const { tieneRol } = useAuth();
  const calidad = tieneRol(R.ADMIN, R.CALIDAD);
  const listado = useListado("/trazabilidad/operaciones/", {});
  const [nueva, setNueva] = useState(false);
  const navegar = useNavigate();
  return (
    <div>
      <Encabezado
        titulo={calidad ? "Operaciones de transporte" : "Mis entregas"}
        descripcion="Antecedentes de transporte, lecturas térmicas, evaluación de cumplimiento y certificación (RF-C03 a RF-C07)."
      >
        {calidad && <button className="btn btn-primario" onClick={() => setNueva(true)}>+ Nueva operación</button>}
      </Encabezado>
      <Filtros
        valores={listado.filtros}
        alCambiar={listado.setFiltros}
        definicion={[
          { nombre: "search", etiqueta: "Buscar", tipo: "texto", placeholder: "Código, destino…" },
          ...(calidad ? [{ nombre: "cliente", etiqueta: "Cliente", api: CLIENTES }] : []),
          { nombre: "estado", etiqueta: "Estado", catalogo: "estados_operacion" },
          { nombre: "estado_cumplimiento", etiqueta: "Cumplimiento", catalogo: "estados_cumplimiento" },
          { nombre: "producto", etiqueta: "Producto", api: { endpoint: "/trazabilidad/productos/", etiqueta: "nombre" } },
          { nombre: "fecha_desde", etiqueta: "Desde", tipo: "fecha" },
          { nombre: "fecha_hasta", etiqueta: "Hasta", tipo: "fecha" },
        ]}
      />
      <div className="tarjeta">
        {listado.cargando && !listado.datos ? <Cargando /> : listado.filas.length === 0 ? <Vacio /> : (
          <table className="tabla tabla-clic">
            <thead><tr><th>Código</th><th>Cliente</th><th>Destino</th><th>Salida</th><th>Lotes</th><th>Estado</th><th>Cumplimiento</th><th>Certificado</th></tr></thead>
            <tbody>
              {listado.filas.map((o) => (
                <tr key={o.id} onClick={() => navegar(`/trazabilidad/operaciones/${o.id}`)}>
                  <td><strong>{o.codigo}</strong></td><td>{o.cliente_nombre}</td><td>{o.destino}</td>
                  <td>{fechaHora(o.fecha_salida || o.salida_programada)}</td>
                  <td>{o.lotes_detalle.map((l) => l.codigo).join(", ")}</td>
                  <td><Insignia valor={o.estado} texto={o.estado_nombre} /></td>
                  <td><Insignia valor={o.estado_cumplimiento} texto={o.estado_cumplimiento_nombre} />{o.riesgo_perdida && <> <Insignia valor="CRITICA" texto="riesgo pérdida" /></>}</td>
                  <td>{o.certificado ? o.certificado.codigo : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <Paginacion datos={listado.datos} pagina={listado.pagina} setPagina={listado.setPagina} />
      </div>
      <Modal titulo="Nueva operación de transporte" abierto={nueva} alCerrar={() => setNueva(false)} ancho={760}>
        {nueva && <FormOperacion alTerminar={(id) => { setNueva(false); navegar(`/trazabilidad/operaciones/${id}`); }} alCancelar={() => setNueva(false)} />}
      </Modal>
    </div>
  );
}

function FormOperacion({ alTerminar, alCancelar }) {
  const [cliente, setCliente] = useState("");
  const clientes = useOpciones("/clientes/", "razon_social", { activo: true });
  return (
    <div>
      <Campo etiqueta="Cliente *">
        <select value={cliente} onChange={(e) => setCliente(e.target.value)}>
          <option value="">— Seleccione el cliente —</option>
          {clientes.map((c) => <option key={c.valor} value={c.valor}>{c.nombre}</option>)}
        </select>
      </Campo>
      {cliente && (
        <Formulario
          key={cliente}
          textoBoton="Crear operación"
          alCancelar={alCancelar}
          campos={[
            { nombre: "cliente", etiqueta: "Cliente", tipo: "select", opciones: clientes, defecto: cliente, requerido: true },
            { nombre: "camion", etiqueta: "Camión", tipo: "select", api: { endpoint: "/camiones/", etiqueta: (c) => `${c.patente} · ${c.sede_nombre} · ${c.estado_nombre}` }, requerido: true },
            { nombre: "origen", etiqueta: "Origen", requerido: true },
            { nombre: "destino", etiqueta: "Destino", requerido: true },
            { nombre: "salida_programada", etiqueta: "Salida programada", tipo: "fechahora", requerido: true, defecto: new Date().toISOString() },
            { nombre: "lotes", etiqueta: "Lotes del cliente (al menos uno)", tipo: "multiple", ancho: 2, requerido: true,
              api: { endpoint: "/trazabilidad/lotes/", etiqueta: (l) => `${l.codigo} · ${l.producto_nombre} · ${kg(l.peso_kg)}`, params: { cliente, sin_operacion: true } },
              sinOpciones: "Este cliente no tiene lotes disponibles. Regístrelos en «Lotes»." },
          ]}
          alGuardar={async (d) => {
            const r = await api.post("/trazabilidad/operaciones/", { ...d, lotes: d.lotes.map(Number) });
            alTerminar(r.id);
            return `Operación ${r.codigo} creada.`;
          }}
        />
      )}
    </div>
  );
}

export function DetalleOperacion() {
  const { id } = useParams();
  const { tieneRol } = useAuth();
  const calidad = tieneRol(R.ADMIN, R.CALIDAD);
  const { datos: op, recargar, setDatos } = useRecurso(`/trazabilidad/operaciones/${id}/`);
  const { datos: lecturas, recargar: recargarLecturas } = useRecurso(`/trazabilidad/operaciones/${id}/lecturas/`);
  const { datos: evaluaciones, recargar: recargarEvaluaciones } = useRecurso(`/trazabilidad/operaciones/${id}/evaluaciones/`);
  const { datos: escenarios } = useRecurso(calidad ? "/trazabilidad/operaciones/escenarios-simulacion/" : null);
  const [dialogo, setDialogo] = useState(null);
  const [form, setForm] = useState({});
  const avisar = useAvisos();
  const manejarError = useManejarError();
  const navegar = useNavigate();
  if (!op) return <Cargando />;

  const refrescar = (nueva) => {
    if (nueva) setDatos(nueva);
    else recargar();
    recargarLecturas();
    recargarEvaluaciones();
  };

  async function ejecutar() {
    try {
      let r;
      const base = `/trazabilidad/operaciones/${id}`;
      if (dialogo === "iniciar" || dialogo === "finalizar") r = await api.post(`${base}/${dialogo}/`, { fecha_hora: desdeInputFechaHora(form.fecha_hora) });
      else if (dialogo === "cancelar") r = await api.post(`${base}/cancelar/`, { motivo: form.motivo || "" });
      else if (dialogo === "entrega") r = await api.post(`${base}/entrega/`, { ...form, fecha_entrega: desdeInputFechaHora(form.fecha_entrega) });
      else if (dialogo === "lectura") r = await api.post(`${base}/lecturas/`, { temperatura: form.temperatura, fecha_hora: desdeInputFechaHora(form.fecha_hora) });
      else if (dialogo === "simular") r = await api.post(`${base}/simular-lecturas/`, { escenario: form.escenario || "conforme" });
      else if (dialogo === "evaluar") r = await api.post(`${base}/evaluar/`);
      else if (dialogo === "certificar") r = await api.post("/trazabilidad/certificados/emitir/", { operacion: Number(id) });
      else if (dialogo === "eliminar") {
        await api.eliminar(`${base}/`);
        avisar("Operación eliminada.");
        navegar("/trazabilidad/operaciones");
        return;
      }
      avisar(r.mensaje);
      refrescar(r.operacion);
      setDialogo(null);
    } catch (e) {
      manejarError(e);
    }
  }

  const abrir = (nombre, inicial = {}) => {
    setForm(inicial);
    setDialogo(nombre);
  };
  const ahora = aInputFechaHora();
  const ultima = evaluaciones?.[0];

  return (
    <div>
      <Encabezado titulo={`Operación ${op.codigo}`} descripcion={`${op.cliente_nombre} · ${op.origen} → ${op.destino} · camión ${op.camion_patente}`}>
        <Link className="btn" to="/trazabilidad/operaciones">← Volver</Link>
      </Encabezado>
      <div className="tarjeta">
        <div className="detalle-cabecera">
          <div>
            <Insignia valor={op.estado} texto={op.estado_nombre} /> <Insignia valor={op.estado_cumplimiento} texto={op.estado_cumplimiento_nombre} />
            {op.anomalia_critica && <> <Insignia valor="CRITICA" texto="anomalía crítica" /></>}
            {op.riesgo_perdida && <> <Insignia valor="CRITICA" texto="riesgo de pérdida" /></>}
          </div>
          {calidad && (
            <div className="botonera">
              {op.estado === "PROGRAMADA" && <button className="btn btn-primario" onClick={() => abrir("iniciar", { fecha_hora: ahora })}>Iniciar transporte</button>}
              {op.estado === "PROGRAMADA" && <button className="btn btn-peligro-suave" onClick={() => abrir("cancelar")}>Cancelar</button>}
              {op.estado === "PROGRAMADA" && <button className="btn btn-peligro-suave" onClick={() => abrir("eliminar")}>Eliminar</button>}
              {op.estado === "EN_TRANSITO" && <button className="btn btn-primario" onClick={() => abrir("finalizar", { fecha_hora: ahora })}>Finalizar transporte</button>}
              {["EN_TRANSITO", "FINALIZADA"].includes(op.estado) && !op.certificado && (
                <>
                  <button className="btn" onClick={() => abrir("lectura", { temperatura: "-20", fecha_hora: ahora })}>+ Lectura</button>
                  {op.total_lecturas === 0 && <button className="btn" onClick={() => abrir("simular", { escenario: "conforme" })}>Simular lecturas</button>}
                </>
              )}
              {op.estado === "FINALIZADA" && !op.fecha_entrega && <button className="btn btn-primario" onClick={() => abrir("entrega", { fecha_entrega: ahora, receptor_nombre: "", receptor_rut: "", observaciones: "" })}>Registrar entrega</button>}
              {op.estado === "FINALIZADA" && <button className="btn" onClick={() => abrir("evaluar")}>Evaluar cumplimiento</button>}
              {tieneRol(R.CALIDAD) && op.estado === "FINALIZADA" && !op.certificado && <button className="btn btn-primario" onClick={() => abrir("certificar")}>Emitir certificado</button>}
            </div>
          )}
        </div>
        <div className="grilla-datos">
          <Dato t="Salida programada" v={fechaHora(op.salida_programada)} />
          <Dato t="Salida real" v={fechaHora(op.fecha_salida)} />
          <Dato t="Llegada" v={fechaHora(op.fecha_llegada)} />
          <Dato t="Entrega" v={op.fecha_entrega ? `${fechaHora(op.fecha_entrega)} · ${op.receptor_nombre}` : "No registrada"} />
          <Dato t="Peso total" v={kg(op.peso_total_kg)} />
          <Dato t="Lecturas térmicas" v={op.total_lecturas} />
          {op.motivo_cancelacion && <Dato t="Motivo de cancelación" v={op.motivo_cancelacion} />}
        </div>
        {op.certificado && (
          <div className="caja-exito">
            Certificado <strong>{op.certificado.codigo}</strong> emitido el {fechaHora(op.certificado.emitido_en)}.{" "}
            <button className="btn btn-chico" onClick={() => api.descargar(`/trazabilidad/certificados/${op.certificado.id}/pdf/`, `${op.certificado.codigo}.pdf`).catch(manejarError)}>Descargar PDF</button>
          </div>
        )}
      </div>
      <div className="grilla-2">
        <div className="tarjeta">
          <h3>Lotes transportados</h3>
          <table className="tabla tabla-compacta">
            <thead><tr><th>Lote</th><th>Producto</th><th>Cantidad</th><th>Peso</th><th>Vence</th></tr></thead>
            <tbody>{op.lotes_detalle.map((l) => <tr key={l.id}><td>{l.codigo}</td><td>{l.producto_nombre}</td><td>{l.cantidad}</td><td>{kg(l.peso_kg)}</td><td>{fecha(l.fecha_vencimiento)}</td></tr>)}</tbody>
          </table>
        </div>
        <div className="tarjeta">
          <h3>Evaluación de cumplimiento</h3>
          {!ultima ? <Vacio texto="Aún no hay evaluaciones registradas (se evalúa al finalizar el transporte)." /> : (
            <>
              <p><Insignia valor={ultima.resultado} texto={ultima.resultado_nombre} /> {ultima.motivo}</p>
              <div className="grilla-datos">
                <Dato t="Lecturas" v={ultima.total_lecturas} />
                <Dato t="Fuera de rango" v={ultima.lecturas_fuera_rango} />
                <Dato t="Mín. / máx." v={`${grados(ultima.temperatura_minima)} / ${grados(ultima.temperatura_maxima)}`} />
                <Dato t="Antecedentes completos" v={ultima.antecedentes_completos ? "Sí" : "No"} />
              </div>
              <small className="texto-suave">Evaluado el {fechaHora(ultima.fecha)} · {evaluaciones.length} evaluación(es) en el historial</small>
            </>
          )}
        </div>
      </div>
      <div className="tarjeta">
        <h3>Temperatura y humedad del pedido</h3>
        {!lecturas ? <Cargando /> : lecturas.length === 0 ? <Vacio texto="Sin lecturas registradas." /> : <GraficoTempHumedad datos={lecturas} />}
      </div>

      <Confirmar
        abierto={Boolean(dialogo)}
        titulo={{
          iniciar: "Iniciar transporte", finalizar: "Finalizar transporte", cancelar: "Cancelar operación", entrega: "Registrar entrega",
          lectura: "Registrar lectura térmica", simular: "Simular lecturas del viaje", evaluar: "Evaluar cumplimiento",
          certificar: "Emitir certificado de cadena de frío", eliminar: "Eliminar operación",
        }[dialogo] || ""}
        mensaje={{
          iniciar: "Indique la fecha y hora real de salida (puede ser pasada para efectos de la simulación).",
          finalizar: "Al finalizar, el sistema evalúa automáticamente el cumplimiento térmico.",
          cancelar: "Sólo se cancelan operaciones que no han iniciado.",
          entrega: "La entrega registrada es requisito para emitir el certificado.",
          lectura: "La lectura debe estar dentro del período del viaje y separada al menos 5 minutos de las demás.",
          simular: "Genera lecturas cada 5 minutos durante todo el período del viaje según el escenario elegido.",
          evaluar: "Se recalcula el cumplimiento con las lecturas almacenadas y se guarda en el historial.",
          certificar: "Sólo se emite si la operación está finalizada, con entrega registrada y evaluación conforme. El certificado no podrá modificarse.",
          eliminar: "Sólo se eliminan operaciones programadas.",
        }[dialogo]}
        peligro={dialogo === "cancelar" || dialogo === "eliminar"}
        alConfirmar={ejecutar}
        alCerrar={() => setDialogo(null)}
      >
        {(dialogo === "iniciar" || dialogo === "finalizar" || dialogo === "lectura") && (
          <Campo etiqueta="Fecha y hora"><input type="datetime-local" value={form.fecha_hora || ""} onChange={(e) => setForm({ ...form, fecha_hora: e.target.value })} /></Campo>
        )}
        {dialogo === "lectura" && (
          <Campo etiqueta="Temperatura (°C)"><input type="number" step="0.1" value={form.temperatura} onChange={(e) => setForm({ ...form, temperatura: e.target.value })} /></Campo>
        )}
        {dialogo === "cancelar" && <Campo etiqueta="Motivo *"><input value={form.motivo || ""} onChange={(e) => setForm({ ...form, motivo: e.target.value })} /></Campo>}
        {dialogo === "simular" && (
          <Campo etiqueta="Escenario">
            <select value={form.escenario} onChange={(e) => setForm({ ...form, escenario: e.target.value })}>
              {(escenarios || []).map((s) => <option key={s.valor} value={s.valor}>{s.valor} — {s.nombre}</option>)}
            </select>
          </Campo>
        )}
        {dialogo === "entrega" && (
          <>
            <Campo etiqueta="Fecha y hora de entrega"><input type="datetime-local" value={form.fecha_entrega} onChange={(e) => setForm({ ...form, fecha_entrega: e.target.value })} /></Campo>
            <Campo etiqueta="Recibido por *"><input value={form.receptor_nombre} onChange={(e) => setForm({ ...form, receptor_nombre: e.target.value })} /></Campo>
            <Campo etiqueta="RUT de quien recibe"><input value={form.receptor_rut} onChange={(e) => setForm({ ...form, receptor_rut: e.target.value })} /></Campo>
            <Campo etiqueta="Observaciones"><input value={form.observaciones} onChange={(e) => setForm({ ...form, observaciones: e.target.value })} /></Campo>
          </>
        )}
      </Confirmar>
    </div>
  );
}

/* ------------------------------------------------------------------ */
export function Certificados() {
  const { tieneRol } = useAuth();
  const listado = useListado("/trazabilidad/certificados/", {});
  const manejarError = useManejarError();
  return (
    <div>
      <Encabezado titulo="Certificados de cadena de frío" descripcion="Certificados emitidos (inmutables). Se emiten desde el detalle de una operación finalizada, entregada y conforme (RF-C06, RN-C07, RN-C08).">
        <Link className="btn" to="/verificar">Verificar un certificado</Link>
      </Encabezado>
      <Filtros
        valores={listado.filtros}
        alCambiar={listado.setFiltros}
        definicion={[
          { nombre: "search", etiqueta: "Buscar", tipo: "texto" },
          ...(tieneRol(R.CLIENTE) ? [] : [{ nombre: "cliente", etiqueta: "Cliente", api: CLIENTES }]),
          { nombre: "fecha_desde", etiqueta: "Desde", tipo: "fecha" },
          { nombre: "fecha_hasta", etiqueta: "Hasta", tipo: "fecha" },
        ]}
      />
      <div className="tarjeta">
        {listado.cargando && !listado.datos ? <Cargando /> : listado.filas.length === 0 ? <Vacio texto="No hay certificados emitidos." /> : (
          <table className="tabla">
            <thead><tr><th>Certificado</th><th>Emitido</th><th>Cliente</th><th>Operación</th><th>Lotes</th><th>Emitido por</th><th></th></tr></thead>
            <tbody>
              {listado.filas.map((c) => (
                <tr key={c.id}>
                  <td><strong>{c.codigo}</strong></td><td>{fechaHora(c.emitido_en)}</td><td>{c.cliente_nombre}</td>
                  <td><Link to={`/trazabilidad/operaciones/${c.operacion}`}>{c.operacion_codigo}</Link></td>
                  <td>{c.contenido.lotes.map((l) => l.codigo).join(", ")}</td><td>{c.emitido_por_nombre}</td>
                  <td className="col-acciones">
                    <button className="btn btn-chico btn-primario" onClick={() => api.descargar(`/trazabilidad/certificados/${c.id}/pdf/`, `${c.codigo}.pdf`).catch(manejarError)}>PDF</button>
                    <Link className="btn btn-chico" to={`/verificar/${c.codigo}`}>Verificar</Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <Paginacion datos={listado.datos} pagina={listado.pagina} setPagina={listado.setPagina} />
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
const COLORES_CUMPLIMIENTO = ["#2e9e6b", "#c0392b", "#d99a06"];

export function DashboardTrazabilidad() {
  const { tieneRol } = useAuth();
  const navegar = useNavigate();
  const [cliente, setCliente] = useState("");
  const { datos: d } = useRecurso("/trazabilidad/dashboard/", { cliente });
  const clientes = useOpciones(tieneRol(R.CLIENTE) ? null : "/clientes/", "razon_social");
  if (!d) return <Cargando />;
  const torta = [
    { nombre: "Conformes", valor: d.cumplimiento.conformes, filtro: "CONFORME" },
    { nombre: "No conformes", valor: d.cumplimiento.no_conformes, filtro: "NO_CONFORME" },
    { nombre: "Pendientes", valor: d.cumplimiento.pendientes, filtro: "PENDIENTE" },
  ];
  const conCliente = (ruta) => (cliente ? `${ruta}${ruta.includes("?") ? "&" : "?"}cliente=${cliente}` : ruta);
  return (
    <div>
      <Encabezado titulo="Panel de trazabilidad y certificación" descripcion={`Indicadores calculados por la API desde la base de datos · ${fechaHora(d.generado_en)}`}>
        {!tieneRol(R.CLIENTE) && (
          <select value={cliente} onChange={(e) => setCliente(e.target.value)}>
            <option value="">Todos los clientes</option>
            {clientes.map((c) => <option key={c.valor} value={c.valor}>{c.nombre}</option>)}
          </select>
        )}
      </Encabezado>
      <div className="kpis">
        <Tarjeta titulo="Entregas realizadas" valor={d.entregas_realizadas} detalle={kg(d.kg_entregados)} a={conCliente("/trazabilidad/operaciones?entregada=true")} />
        <Tarjeta titulo="Operaciones evaluadas" valor={d.operaciones_evaluadas} detalle={`de ${d.operaciones.total} operaciones`} a={conCliente("/trazabilidad/operaciones?evaluada=true")} />
        <Tarjeta titulo="Cumplimiento cadena de frío" valor={d.cumplimiento.porcentaje_conformidad === null ? "—" : `${d.cumplimiento.porcentaje_conformidad}%`} tono="verde" a={conCliente("/trazabilidad/operaciones?estado_cumplimiento=CONFORME")} />
        <Tarjeta titulo="Certificados emitidos" valor={d.certificados_emitidos} detalle={`${d.pendientes_de_certificar} listos para certificar`} a={conCliente("/trazabilidad/certificados")} />
        <Tarjeta titulo="Con desviaciones / incumplimiento" valor={d.cumplimiento.no_conformes} detalle={`${d.con_anomalia_critica} anomalía crítica · ${d.con_riesgo_perdida} riesgo de pérdida`} tono={d.cumplimiento.no_conformes ? "rojo" : undefined} a={conCliente("/trazabilidad/operaciones?estado_cumplimiento=NO_CONFORME")} />
      </div>
      <div className="grilla-2">
        <div className="tarjeta">
          <h3>Estado de cumplimiento</h3>
          <ResponsiveContainer width="100%" height={260}>
            <PieChart>
              <Pie data={torta} dataKey="valor" nameKey="nombre" innerRadius={60} outerRadius={95} label style={{ cursor: "pointer" }}
                onClick={(x) => navegar(conCliente(`/trazabilidad/operaciones?estado_cumplimiento=${x.payload?.filtro || x.filtro}`))}>
                {torta.map((_, i) => <Cell key={i} fill={COLORES_CUMPLIMIENTO[i]} />)}
              </Pie>
              <Tooltip />
              <Legend />
            </PieChart>
          </ResponsiveContainer>
        </div>
        <div className="tarjeta">
          <h3>Operaciones por cliente</h3>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={d.por_cliente} style={{ cursor: "pointer" }}
              onClick={(e) => e?.activePayload?.[0] && navegar(`/trazabilidad/operaciones?cliente=${e.activePayload[0].payload.cliente}`)}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="cliente__razon_social" tick={{ fontSize: 11 }} interval={0} />
              <YAxis allowDecimals={false} />
              <Tooltip />
              <Legend />
              <Bar dataKey="conformes" name="Conformes" fill="#2e9e6b" />
              <Bar dataKey="no_conformes" name="No conformes" fill="#c0392b" />
              <Bar dataKey="certificados" name="Certificados" fill="#0b3a5b" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
export function Verificar() {
  const { codigo: codigoUrl } = useParams();
  const [codigo, setCodigo] = useState(codigoUrl || "");
  const [buscado, setBuscado] = useState(codigoUrl || "");
  const { datos, error } = useRecurso(buscado ? `/trazabilidad/verificar/${encodeURIComponent(buscado)}/` : null);
  return (
    <div className="login-fondo">
      <div className="login-caja" style={{ maxWidth: 620 }}>
        <h1>Verificación de certificado</h1>
        <p className="texto-suave">Ingrese el código impreso en el certificado de cadena de frío (por ejemplo CCF-2612-ABC123).</p>
        <form className="fila-form" onSubmit={(e) => { e.preventDefault(); setBuscado(codigo.trim()); }}>
          <input value={codigo} onChange={(e) => setCodigo(e.target.value)} placeholder="Código del certificado" />
          <button className="btn btn-primario">Verificar</button>
        </form>
        {buscado && error && <div className="error-general">{error.message}</div>}
        {buscado && datos && datos.codigo === buscado.toUpperCase() && (
          <div className={datos.integridad_verificada ? "caja-exito" : "error-general"}>
            <h3>{datos.integridad_verificada ? "✓ Certificado válido" : "⚠ El registro no supera la verificación de integridad"}</h3>
            <div className="grilla-datos">
              <Dato t="Código" v={datos.codigo} />
              <Dato t="Emitido" v={fechaHora(datos.emitido_en)} />
              <Dato t="Cliente" v={datos.cliente} />
              <Dato t="Operación" v={`${datos.operacion}: ${datos.origen} → ${datos.destino}`} />
              <Dato t="Resultado" v={`${datos.evaluacion.resultado} · ${datos.evaluacion.total_lecturas} lecturas entre ${datos.evaluacion.temperatura_minima} y ${datos.evaluacion.temperatura_maxima} °C`} />
              <Dato t="Lotes" v={datos.lotes.map((l) => `${l.codigo} (${l.producto})`).join(", ")} />
            </div>
            <small className="hash">SHA-256 del PDF: {datos.hash_pdf}</small>
          </div>
        )}
        <Link className="enlace" to="/login">Ir al inicio de sesión</Link>
      </div>
    </div>
  );
}
