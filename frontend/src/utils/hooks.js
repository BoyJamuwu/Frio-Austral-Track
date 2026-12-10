import { useCallback, useEffect, useState } from "react";
import { api } from "../api/cliente";

/** Listado paginado con filtros. Recarga cuando cambian filtros o página. */
export function useListado(endpoint, filtrosIniciales = {}) {
  const [filtros, setFiltrosEstado] = useState(filtrosIniciales);
  const [pagina, setPagina] = useState(1);
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(null);
  const [cargando, setCargando] = useState(true);
  const [version, setVersion] = useState(0);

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
    setFiltrosEstado((prev) => (typeof f === "function" ? f(prev) : f));
  }, []);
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
