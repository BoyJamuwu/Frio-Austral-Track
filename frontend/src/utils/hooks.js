import { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api/cliente";

/** Parámetros de la URL que no son filtros del listado (p. ej., ?ver=12 abre un detalle). */
const NO_FILTROS = new Set(["ver", "page"]);

const canonico = (f) => JSON.stringify(Object.entries(f).filter(([, v]) => v !== "" && v !== undefined && v !== null).map(([k, v]) => [k, String(v)]).sort());

function filtrosDesdeUrl(params) {
  const f = {};
  params.forEach((v, k) => {
    if (!NO_FILTROS.has(k)) f[k] = v;
  });
  return f;
}

/**
 * Listado paginado con filtros. Recarga cuando cambian filtros o página.
 *
 * Los filtros se reflejan en la URL (?estado=EN_CURSO…), de modo que los paneles pueden
 * enlazar directamente a un listado ya filtrado y el enlace se puede compartir o recargar.
 */
export function useListado(endpoint, filtrosIniciales = {}) {
  const [params, setParams] = useSearchParams();
  const [filtros, setFiltrosEstado] = useState(() => ({ ...filtrosIniciales, ...filtrosDesdeUrl(params) }));
  const [pagina, setPagina] = useState(1);
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(null);
  const [cargando, setCargando] = useState(true);
  const [version, setVersion] = useState(0);
  const iniciales = useRef(filtrosIniciales);

  // Si la URL cambia desde fuera (un enlace del panel o el menú lateral), se aplican sus filtros.
  const claveUrl = canonico(filtrosDesdeUrl(params));
  useEffect(() => {
    const desdeUrl = { ...iniciales.current, ...filtrosDesdeUrl(params) };
    setFiltrosEstado((prev) => (canonico(prev) === canonico(desdeUrl) ? prev : (setPagina(1), desdeUrl)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [claveUrl]);

  useEffect(() => {
    let activo = true;
    setCargando(true);
    api
      .get(endpoint, { ...filtros, page: pagina })
      .then((d) => activo && (setDatos(d), setError(null)))
      .catch((e) => activo && setError(e))
      .finally(() => activo && setCargando(false));
    return () => {
      activo = false;
    };
  }, [endpoint, filtros, pagina, version]);

  const setFiltros = useCallback((f) => {
    setPagina(1);
    setFiltrosEstado((prev) => {
      const nuevos = typeof f === "function" ? f(prev) : f;
      // Se guardan en la URL sólo los filtros elegidos (no los valores por defecto de la página).
      const enUrl = new URLSearchParams();
      params.forEach((v, k) => NO_FILTROS.has(k) && enUrl.set(k, v));
      Object.entries(nuevos).forEach(([k, v]) => {
        if (v !== "" && v !== undefined && v !== null && String(iniciales.current[k] ?? "") !== String(v)) enUrl.set(k, v);
      });
      setTimeout(() => setParams(enUrl, { replace: true }), 0);
      return nuevos;
    });
  }, [params, setParams]);
  const recargar = useCallback(() => setVersion((v) => v + 1), []);
  const filas = datos ? (Array.isArray(datos) ? datos : datos.results) : [];
  return { datos, filas, filtros, setFiltros, pagina, setPagina, cargando, error, recargar };
}

/** Carga simple de un recurso (objeto o lista completa). */
export function useRecurso(endpoint, params) {
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(null);
  const [version, setVersion] = useState(0);
  const clave = JSON.stringify(params || {});
  useEffect(() => {
    if (!endpoint) return;
    let activo = true;
    api.get(endpoint, params).then((d) => activo && setDatos(d)).catch((e) => activo && setError(e));
    return () => {
      activo = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [endpoint, clave, version]);
  return { datos, error, recargar: () => setVersion((v) => v + 1), setDatos };
}

/** Opciones para <select> a partir de un endpoint de la API. */
export function useOpciones(endpoint, etiqueta, params) {
  const [opciones, setOpciones] = useState([]);
  const clave = JSON.stringify(params || {});
  useEffect(() => {
    if (!endpoint) return;
    let activo = true;
    api.todos(endpoint, params).then((filas) => {
      if (activo) setOpciones(filas.map((f) => ({ valor: f.id, nombre: typeof etiqueta === "function" ? etiqueta(f) : f[etiqueta] })));
    }).catch(() => {});
    return () => {
      activo = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [endpoint, clave]);
  return opciones;
}

let cacheCatalogos = null;
export function useCatalogos() {
  const [cat, setCat] = useState(cacheCatalogos);
  useEffect(() => {
    if (cacheCatalogos) return;
    api.get("/catalogos/").then((c) => {
      cacheCatalogos = c;
      setCat(c);
    }).catch(() => {});
  }, []);
  return cat || {};
}
