import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

/* ------------------------------------------------------------------ */
/* Avisos (mensajes de confirmación o error devueltos por la API)      */
/* ------------------------------------------------------------------ */
const AvisosContext = createContext(() => {});

export function AvisosProvider({ children }) {
  const [avisos, setAvisos] = useState([]);
  const avisar = useCallback((texto, tipo = "exito") => {
    const id = Math.random().toString(36).slice(2);
    setAvisos((a) => [...a, { id, texto, tipo }]);
    setTimeout(() => setAvisos((a) => a.filter((x) => x.id !== id)), tipo === "error" ? 7000 : 4000);
  }, []);
  return (
    <AvisosContext.Provider value={avisar}>
      {children}
      <div className="avisos" role="status" aria-live="polite">
        {avisos.map((a) => (
          <div key={a.id} className={`aviso aviso-${a.tipo}`} onClick={() => setAvisos((x) => x.filter((y) => y.id !== a.id))}>
            {a.texto}
          </div>
        ))}
      </div>
    </AvisosContext.Provider>
  );
}

export const useAvisos = () => useContext(AvisosContext);

/** Muestra el error de la API como aviso y devuelve los errores por campo. */
export function useManejarError() {
  const avisar = useAvisos();
  return useCallback(
    (error) => {
      avisar(error.message || "Ocurrió un error.", "error");
      return error.errores || {};
    },
    [avisar]
  );
}

/* ------------------------------------------------------------------ */
export function Modal({ titulo, abierto, alCerrar, children, ancho = 560 }) {
  useEffect(() => {
    if (!abierto) return;
    const tecla = (e) => e.key === "Escape" && alCerrar();
    window.addEventListener("keydown", tecla);
    return () => window.removeEventListener("keydown", tecla);
  }, [abierto, alCerrar]);
  if (!abierto) return null;
  return (
    <div className="modal-fondo" onMouseDown={(e) => e.target === e.currentTarget && alCerrar()}>
      <div className="modal" style={{ maxWidth: ancho }} role="dialog" aria-modal="true" aria-label={titulo}>
        <div className="modal-cabecera">
          <h3>{titulo}</h3>
          <button className="btn-icono" onClick={alCerrar} aria-label="Cerrar">×</button>
        </div>
        <div className="modal-cuerpo">{children}</div>
      </div>
    </div>
  );
}

export function Confirmar({ abierto, titulo, mensaje, alConfirmar, alCerrar, textoBoton = "Confirmar", peligro = false, children }) {
  const [ocupado, setOcupado] = useState(false);
  return (
    <Modal titulo={titulo} abierto={abierto} alCerrar={alCerrar} ancho={460}>
      <p>{mensaje}</p>
      {children}
      <div className="acciones-form">
        <button className="btn" onClick={alCerrar}>Volver</button>
        <button
          className={`btn ${peligro ? "btn-peligro" : "btn-primario"}`}
          disabled={ocupado}
          onClick={async () => {
            setOcupado(true);
            try {
              await alConfirmar();
            } finally {
              setOcupado(false);
            }
          }}
        >
          {ocupado ? "Procesando…" : textoBoton}
        </button>
      </div>
    </Modal>
  );
}

export function Campo({ etiqueta, error, ayuda, children, ancho }) {
  const errores = Array.isArray(error) ? error : error ? [error] : [];
  return (
    <label className={`campo ${errores.length ? "campo-error" : ""}`} style={ancho ? { gridColumn: `span ${ancho}` } : undefined}>
      <span className="campo-etiqueta">{etiqueta}</span>
      {children}
      {ayuda && !errores.length && <small className="campo-ayuda">{ayuda}</small>}
      {errores.map((e, i) => (
        <small key={i} className="campo-mensaje">{String(e)}</small>
      ))}
    </label>
  );
}

const COLORES = {
  DISPONIBLE: "verde", ACTIVO: "verde", NORMAL: "verde", CONFORME: "verde", FINALIZADO: "gris", FINALIZADA: "gris", RESUELTA: "verde",
  EN_RUTA: "azul", EN_CURSO: "azul", EN_TRANSITO: "azul", EN_ATENCION: "azul", PROGRAMADO: "violeta", PROGRAMADA: "violeta",
  MANTENIMIENTO: "ambar", MANTENCION: "ambar", DESVIACION: "ambar", PENDIENTE: "ambar", VACACIONES: "ambar", LICENCIA_MEDICA: "ambar",
  FUERA_SERVICIO: "rojo", CRITICA: "rojo", NO_CONFORME: "rojo", CANCELADO: "rojo", CANCELADA: "rojo", INACTIVO: "gris",
};

export function Insignia({ valor, texto }) {
  if (!valor) return <span className="insignia insignia-gris">—</span>;
  return <span className={`insignia insignia-${COLORES[valor] || "gris"}`}>{(texto || valor.replaceAll("_", " ")).toLowerCase()}</span>;
}

export const Cargando = ({ texto = "Cargando…" }) => <div className="cargando">{texto}</div>;

export function Vacio({ texto = "No hay registros para mostrar." }) {
  return <div className="vacio">{texto}</div>;
}

export function Paginacion({ datos, pagina, setPagina }) {
  if (!datos || datos.count === undefined) return null;
  const total = Math.max(1, Math.ceil(datos.count / 20));
  return (
    <div className="paginacion">
      <span>{datos.count} registro(s)</span>
      <button className="btn btn-chico" disabled={!datos.previous} onClick={() => setPagina(pagina - 1)}>‹ Anterior</button>
      <span>Página {pagina} de {total}</span>
      <button className="btn btn-chico" disabled={!datos.next} onClick={() => setPagina(pagina + 1)}>Siguiente ›</button>
    </div>
  );
}

/** Indicador del panel. Con `a` (ruta) se vuelve un enlace a la sección de la que habla. */
export function Tarjeta({ titulo, valor, detalle, tono, a }) {
  const contenido = (
    <>
      <span className="kpi-titulo">{titulo}</span>
      <strong className="kpi-valor">{valor ?? "—"}</strong>
      {detalle && <span className="kpi-detalle">{detalle}</span>}
      {a && <span className="kpi-ir" aria-hidden="true">Ver detalle →</span>}
    </>
  );
  const clase = `kpi ${tono ? `kpi-${tono}` : ""}`;
  return a ? <Link to={a} className={`${clase} kpi-enlace`} title={`Ir a: ${titulo}`}>{contenido}</Link> : <div className={clase}>{contenido}</div>;
}

/** Enlace "← Volver" que regresa a la página anterior (o a `a` si se entró directo). */
export function Volver({ a = "/" }) {
  const navegar = useNavigate();
  return (
    <button className="btn" onClick={() => (window.history.length > 1 ? navegar(-1) : navegar(a))}>← Volver</button>
  );
}

export function Encabezado({ titulo, descripcion, children }) {
  return (
    <div className="encabezado">
      <div>
        <h1>{titulo}</h1>
        {descripcion && <p className="descripcion">{descripcion}</p>}
      </div>
      <div className="encabezado-acciones">{children}</div>
    </div>
  );
}
