/**
 * Modo sin conexión: cola de lecturas "Pendiente de sincronizar".
 *
 * Si el teléfono no tiene internet, las lecturas recibidas del sensor se guardan
 * en el localStorage del navegador, de modo que no se pierden aunque se recargue
 * la página. Cuando vuelve la conexión (evento "online"), se envían a la API en
 * orden cronológico y se quitan de la cola.
 */
import { api } from "../api/cliente";

const CLAVE = "fat_lecturas_pendientes";
const CLAVE_RECHAZADAS = "fat_lecturas_rechazadas";
const oyentes = new Set();

export function leerPendientes() {
  try {
    return JSON.parse(localStorage.getItem(CLAVE)) || [];
  } catch {
    return [];
  }
}

function guardar(lista) {
  localStorage.setItem(CLAVE, JSON.stringify(lista));
  oyentes.forEach((fn) => fn(lista));
}

/** E-03: cada lectura pendiente queda asociada al usuario que la registró. */
export function agregarPendiente(lectura, usuarioId) {
  const id = window.crypto?.randomUUID ? window.crypto.randomUUID() : `${Date.now()}-${Math.random()}`;
  guardar([...leerPendientes(), { id, ...lectura, usuario: usuarioId, estado: "PENDIENTE" }]);
}

export const pendientesDe = (usuarioId) => leerPendientes().filter((l) => l.usuario === usuarioId);

export function leerRechazadas() {
  try {
    return JSON.parse(localStorage.getItem(CLAVE_RECHAZADAS)) || [];
  } catch {
    return [];
  }
}

/** E-03: una lectura rechazada por la API no se borra; queda registrada para revisarla. */
function registrarRechazada(lectura, mensaje) {
  const lista = [...leerRechazadas(), { ...lectura, estado: "RECHAZADA", mensaje, rechazada_en: new Date().toISOString() }];
  localStorage.setItem(CLAVE_RECHAZADAS, JSON.stringify(lista));
}

export function quitarPendiente(id) {
  guardar(leerPendientes().filter((l) => l.id !== id));
}

/** Avisa cada vez que cambia la cola (también si cambia en otra pestaña). */
export function alCambiarPendientes(fn) {
  oyentes.add(fn);
  const enOtraPestana = (e) => {
    if (e.key === CLAVE) fn(leerPendientes());
  };
  window.addEventListener("storage", enOtraPestana);
  return () => {
    oyentes.delete(fn);
    window.removeEventListener("storage", enOtraPestana);
  };
}

/** Envía una lectura a la API (POST /api/monitoreo/lecturas/). */
export function enviarLectura(l) {
  return api.post("/monitoreo/lecturas/", {
    sensor: l.sensor,
    temperatura: l.temperatura,
    humedad: l.humedad,
    latitud: l.latitud ?? null,
    longitud: l.longitud ?? null,
    fecha_hora: l.fecha_hora,
    desde_sensor: l.desde_sensor ?? true,
  });
}

let enCurso = null;

/**
 * Envía las lecturas pendientes DEL USUARIO CON SESIÓN, en orden cronológico (E-03).
 * - Si la API responde bien, la lectura se quita de la cola.
 * - Si no hay conexión con la API o la sesión expiró, se detiene y se reintenta después.
 * - Si la API rechaza la lectura (por ejemplo, error 400), pasa a la lista de rechazadas
 *   con el motivo, para que el conductor o el encargado la revisen.
 * - Las lecturas de otro usuario no se envían con esta sesión.
 */
export function sincronizarPendientes(usuarioId) {
  // Si ya hay una sincronización en curso, no se inicia otra ni se informa dos veces.
  if (enCurso) return enCurso.then(() => ({ enviadas: 0, alertas: 0, rechazadas: [] }));
  enCurso = (async () => {
    const resultado = { enviadas: 0, alertas: 0, rechazadas: [] };
    const lista = pendientesDe(usuarioId).sort((a, b) => a.fecha_hora.localeCompare(b.fecha_hora));
    for (const lectura of lista) {
      if (!navigator.onLine) break;
      try {
        const r = await enviarLectura(lectura);
        resultado.enviadas += 1;
        if (r?.procesamiento?.alerta_generada) resultado.alertas += 1;
        quitarPendiente(lectura.id);
      } catch (e) {
        if (e.estado === 0 || e.estado === 401) break;
        resultado.rechazadas.push({ lectura, mensaje: e.message });
        registrarRechazada(lectura, e.message);
        quitarPendiente(lectura.id);
      }
    }
    return resultado;
  })().finally(() => {
    enCurso = null;
  });
  return enCurso;
}
