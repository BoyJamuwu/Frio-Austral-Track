import { useState } from "react";
import { aInputFechaHora, desdeInputFechaHora } from "../utils/formato";
import { useCatalogos, useOpciones } from "../utils/hooks";
import { Campo, useAvisos, useManejarError } from "./ui";

/**
 * Formulario genérico a partir de una lista de campos:
 *   { nombre, etiqueta, tipo: texto|numero|email|password|fecha|fechahora|select|multiple|check|area,
 *     opciones | catalogo | api: { endpoint, etiqueta, params }, requerido, ayuda, ancho, soloCrear }
 * Envía el objeto a `alGuardar` y muestra los errores de validación devueltos por la API.
 */
export default function Formulario({ campos, inicial = {}, alGuardar, alCancelar, textoBoton = "Guardar", editando = false }) {
  const [valores, setValores] = useState(() => valoresIniciales(campos, inicial));
  const [errores, setErrores] = useState({});
  const [ocupado, setOcupado] = useState(false);
  const manejarError = useManejarError();
  const avisar = useAvisos();

  const cambiar = (nombre, valor) => setValores((v) => ({ ...v, [nombre]: valor }));

  async function enviar(e) {
    e.preventDefault();
    setOcupado(true);
    setErrores({});
    try {
      const mensaje = await alGuardar(prepararEnvio(campos, valores, editando));
      avisar(mensaje || "Guardado correctamente.");
    } catch (err) {
      setErrores(manejarError(err));
    } finally {
      setOcupado(false);
    }
  }

  const visibles = campos.filter((c) => !(editando && c.soloCrear) && !(c.soloEditar && !editando));
  return (
    <form onSubmit={enviar} className="formulario" noValidate>
      <div className="grilla-form">
        {visibles.map((c) => (
          <Campo key={c.nombre} etiqueta={c.etiqueta + (c.requerido ? " *" : "")} error={errores[c.nombre]} ayuda={c.ayuda} ancho={c.ancho}>
            <Entrada campo={c} valor={valores[c.nombre]} onChange={(v) => cambiar(c.nombre, v)} />
          </Campo>
        ))}
      </div>
      {errores.non_field_errors && <div className="error-general">{errores.non_field_errors.join(" ")}</div>}
      <div className="acciones-form">
        {alCancelar && <button type="button" className="btn" onClick={alCancelar}>Cancelar</button>}
        <button className="btn btn-primario" disabled={ocupado}>{ocupado ? "Guardando…" : textoBoton}</button>
      </div>
    </form>
  );
}

function valoresIniciales(campos, inicial) {
  const v = {};
  campos.forEach((c) => {
    let x = inicial[c.nombre];
    if (x === undefined || x === null) x = c.defecto ?? (c.tipo === "check" ? false : c.tipo === "multiple" ? [] : "");
    if (c.tipo === "fechahora" && x) x = aInputFechaHora(x);
    v[c.nombre] = x;
  });
  return v;
}

function prepararEnvio(campos, valores, editando) {
  const salida = {};
  campos.forEach((c) => {
    if (editando && c.soloCrear) return;
    let x = valores[c.nombre];
    if (c.tipo === "fechahora") x = desdeInputFechaHora(x);
    if ((c.tipo === "select" || c.tipo === "numero" || c.tipo === "fecha") && x === "") x = c.tipo === "select" && !c.requerido ? null : x;
    if (c.tipo === "password" && !x) return; // en edición, vacío = no cambiar
    salida[c.nombre] = x;
  });
  return salida;
}

function Entrada({ campo, valor, onChange }) {
  const comunes = { value: valor ?? "", onChange: (e) => onChange(e.target.value), required: campo.requerido, placeholder: campo.placeholder };
  switch (campo.tipo) {
    case "numero":
      return <input type="number" step={campo.paso || "any"} {...comunes} />;
    case "email":
      return <input type="email" {...comunes} />;
    case "password":
      return <input type="password" autoComplete="new-password" {...comunes} />;
    case "fecha":
      return <input type="date" {...comunes} />;
    case "fechahora":
      return <input type="datetime-local" {...comunes} />;
    case "area":
      return <textarea rows={3} {...comunes} />;
    case "check":
      return <input type="checkbox" checked={Boolean(valor)} onChange={(e) => onChange(e.target.checked)} />;
    case "select":
    case "multiple":
      return <Selector campo={campo} valor={valor} onChange={onChange} />;
    default:
      return <input type="text" maxLength={campo.max} {...comunes} />;
  }
}

function Selector({ campo, valor, onChange }) {
  const catalogos = useCatalogos();
  const desdeApi = useOpciones(campo.api?.endpoint, campo.api?.etiqueta, campo.api?.params);
  const opciones = campo.opciones || (campo.catalogo ? catalogos[campo.catalogo] || [] : desdeApi);
  if (campo.tipo === "multiple") {
    const seleccion = (valor || []).map(String);
    return (
      <div className="lista-check">
        {opciones.length === 0 && <small className="campo-ayuda">{campo.sinOpciones || "Sin opciones disponibles."}</small>}
        {opciones.map((o) => (
          <label key={o.valor} className="check-item">
            <input
              type="checkbox"
              checked={seleccion.includes(String(o.valor))}
              onChange={(e) =>
                onChange(e.target.checked ? [...(valor || []), o.valor] : (valor || []).filter((v) => String(v) !== String(o.valor)))
              }
            />
            {o.nombre}
          </label>
        ))}
      </div>
    );
  }
  return (
    <select value={valor ?? ""} onChange={(e) => onChange(e.target.value)}>
      <option value="">{campo.vacio || "— Seleccione —"}</option>
      {opciones.map((o) => (
        <option key={o.valor} value={o.valor}>{o.nombre}</option>
      ))}
    </select>
  );
}

export { Selector };
