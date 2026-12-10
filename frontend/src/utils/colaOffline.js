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

export function agregarPendiente(lectura) {
  const id = window.crypto?.randomUUID ? window.crypto.randomUUID() : `${Date.now()}-${Math.random()}`;
  guardar([...leerPendientes(), { id, ...lectura, estado: "PENDIENTE" }]);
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
    fecha_hora: l.fecha_hora,
    desde_sensor: l.desde_sensor ?? true,
  });
}

let enCurso = null;

/**
 * Envía las lecturas pendientes en orden cronológico.
 * - Si la API responde bien, la lectura se quita de la cola.
 * - Si no hay conexión con la API o la sesión expiró, se detiene y se reintenta después.
 * - Si la API rechaza la lectura (por ejemplo, error 400), se quita de la cola.
 */
export function sincronizarPendientes() {
  if (enCurso) return enCurso;
  enCurso = (async () => {
    const resultado = { enviadas: 0, alertas: 0, rechazadas: [] };
    const lista = [...leerPendientes()].sort((a, b) => a.fecha_hora.localeCompare(b.fecha_hora));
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
        quitarPendiente(lectura.id);
      }
    }
    return resultado;
  })().finally(() => {
    enCurso = null;
  });
  return enCurso;
}
