/**
 * Cliente HTTP de la API REST.
 *
 * - Envía y recibe JSON.
 * - Agrega el token de acceso JWT en la cabecera Authorization.
 * - Si el token de acceso expiró (401), lo renueva UNA vez con el refresh token
 *   y repite la petición; si no se puede renovar, cierra la sesión.
 *
 * Seguridad: el token de acceso se guarda sólo en memoria. El refresh token se
 * guarda en sessionStorage (se borra al cerrar la pestaña), rota en cada uso y
 * queda en lista negra al cerrar sesión.
 */
const API_URL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000/api").replace(/\/$/, "");
const CLAVE_REFRESH = "fat_refresh";

let tokenAcceso = null;
let renovacionEnCurso = null;
const oyentesSesion = new Set();

export class ErrorApi extends Error {
  constructor(estado, datos) {
    super(datos?.mensaje || datos?.detail || `Error ${estado}`);
    this.estado = estado;
    this.datos = datos || {};
    this.errores = datos?.errores || {};
  }
}

export const sesion = {
  guardar({ access, refresh }) {
    if (access) tokenAcceso = access;
    if (refresh) sessionStorage.setItem(CLAVE_REFRESH, refresh);
  },
  limpiar() {
    tokenAcceso = null;
    sessionStorage.removeItem(CLAVE_REFRESH);
  },
  refresh: () => sessionStorage.getItem(CLAVE_REFRESH),
  hayToken: () => Boolean(tokenAcceso),
  alExpirar(fn) {
    oyentesSesion.add(fn);
    return () => oyentesSesion.delete(fn);
  },
};

function construirUrl(ruta, params) {
  const url = new URL(API_URL + (ruta.startsWith("/") ? ruta : `/${ruta}`));
  Object.entries(params || {}).forEach(([k, v]) => {
    if (v === undefined || v === null || v === "") return;
    if (Array.isArray(v)) v.forEach((x) => url.searchParams.append(k, x));
    else url.searchParams.set(k, v);
  });
  return url.toString();
}

/** Renueva el token de acceso. Llamadas simultáneas comparten la misma petición
 * (evita usar dos veces un refresh token que rota). */
export async function renovarToken() {
  const refresh = sesion.refresh();
  if (!refresh) throw new ErrorApi(401, { mensaje: "Sesión expirada." });
  if (!renovacionEnCurso) {
    renovacionEnCurso = fetch(construirUrl("/auth/refresh/"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh }),
    })
      .then(async (r) => {
        if (!r.ok) throw new ErrorApi(401, { mensaje: "Su sesión expiró. Inicie sesión nuevamente." });
        sesion.guardar(await r.json());
      })
      .finally(() => {
        renovacionEnCurso = null;
      });
  }
  return renovacionEnCurso;
}

async function peticion(metodo, ruta, { datos, params, comoBlob = false, reintento = true } = {}) {
  const cabeceras = { Accept: comoBlob ? "application/pdf, application/json" : "application/json" };
  if (datos !== undefined) cabeceras["Content-Type"] = "application/json";
  if (tokenAcceso) cabeceras.Authorization = `Bearer ${tokenAcceso}`;

  let respuesta;
  try {
    respuesta = await fetch(construirUrl(ruta, params), {
      method: metodo,
      headers: cabeceras,
      body: datos !== undefined ? JSON.stringify(datos) : undefined,
    });
  } catch {
    throw new ErrorApi(0, { mensaje: "No se pudo conectar con la API. ¿Está ejecutándose el backend?" });
  }

  if (respuesta.status === 401 && reintento && sesion.refresh() && !ruta.startsWith("/auth/login")) {
    try {
      await renovarToken();
    } catch (e) {
      sesion.limpiar();
      oyentesSesion.forEach((fn) => fn());
      throw e;
    }
    return peticion(metodo, ruta, { datos, params, comoBlob, reintento: false });
  }

  if (comoBlob && respuesta.ok) return respuesta.blob();
  const texto = await respuesta.text();
  let cuerpo = null;
  try {
    cuerpo = texto ? JSON.parse(texto) : null;
  } catch {
    cuerpo = { mensaje: "Respuesta inesperada del servidor." };
  }
  if (!respuesta.ok) throw new ErrorApi(respuesta.status, cuerpo);
  return cuerpo;
}

export const api = {
  get: (ruta, params) => peticion("GET", ruta, { params }),
  post: (ruta, datos = {}) => peticion("POST", ruta, { datos }),
  put: (ruta, datos) => peticion("PUT", ruta, { datos }),
  patch: (ruta, datos) => peticion("PATCH", ruta, { datos }),
  eliminar: (ruta) => peticion("DELETE", ruta),
  /** Trae todas las páginas de un listado (para selects). */
  async todos(ruta, params = {}) {
    const datos = await peticion("GET", ruta, { params: { ...params, page_size: 200 } });
    return Array.isArray(datos) ? datos : datos.results;
  },
  async descargar(ruta, nombreArchivo) {
    const blob = await peticion("GET", ruta, { comoBlob: true });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = nombreArchivo;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  },
};
