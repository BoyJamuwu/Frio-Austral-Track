import { useEffect, useState } from "react";
import { Selector } from "./Formulario";

/**
 * Barra de filtros. Cada filtro: { nombre, etiqueta, tipo: texto|fecha|select, opciones|catalogo|api }.
 * El filtro de texto "search" usa la búsqueda del backend (SearchFilter).
 */
export default function Filtros({ definicion, valores, alCambiar }) {
  const [texto, setTexto] = useState(valores.search || "");
  useEffect(() => {
    const t = setTimeout(() => {
      if ((valores.search || "") !== texto) alCambiar((f) => ({ ...f, search: texto }));
    }, 350);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [texto]);
  if (!definicion.length) return null;
  const poner = (nombre, valor) => alCambiar((f) => ({ ...f, [nombre]: valor }));
  const hayFiltros = Object.entries(valores).some(([k, v]) => v && k !== "ordering");
  return (
    <div className="filtros">
      {definicion.map((f) => (
        <label key={f.nombre} className="filtro">
          <span>{f.etiqueta}</span>
          {f.tipo === "texto" ? (
            <input type="search" value={texto} onChange={(e) => setTexto(e.target.value)} placeholder={f.placeholder || "Buscar…"} />
          ) : f.tipo === "fecha" ? (
            <input type="date" value={valores[f.nombre] || ""} onChange={(e) => poner(f.nombre, e.target.value)} />
          ) : (
            <Selector campo={{ ...f, tipo: "select", vacio: "Todos" }} valor={valores[f.nombre] ?? ""} onChange={(v) => poner(f.nombre, v)} />
          )}
        </label>
      ))}
      {hayFiltros && (
        <button className="btn btn-chico" onClick={() => { setTexto(""); alCambiar({}); }}>Limpiar filtros</button>
      )}
    </div>
  );
}
