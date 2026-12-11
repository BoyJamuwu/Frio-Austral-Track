import { useState } from "react";
import { api } from "../api/cliente";
import { useListado } from "../utils/hooks";
import Filtros from "./Filtros";
import Formulario from "./Formulario";
import { Cargando, Confirmar, Encabezado, Modal, Paginacion, Vacio, useAvisos, useManejarError } from "./ui";

/**
 * Página genérica de listado + creación/edición/eliminación sobre un endpoint REST.
 * Las reglas de negocio y permisos se validan en el backend; la interfaz sólo
 * oculta los botones que el rol no puede usar.
 */
export default function PaginaCrud({
  titulo, descripcion, endpoint, columnas, campos, filtros = [], puedeEscribir = false, puedeEliminar = puedeEscribir,
  nombreRegistro = "registro", femenino = false, filtrosIniciales = {}, accionesExtra, puedeEditarFila = () => true, textoEliminar,
  alClicFila,
}) {
  const listado = useListado(endpoint, filtrosIniciales);
  const [editando, setEditando] = useState(null); // null | {} (nuevo) | fila
  const [eliminando, setEliminando] = useState(null);
  const avisar = useAvisos();
  const manejarError = useManejarError();
  const o = femenino ? "a" : "o";
  const Nombre = nombreRegistro[0].toUpperCase() + nombreRegistro.slice(1);

  async function guardar(datos) {
    if (editando?.id) {
      await api.patch(`${endpoint}${editando.id}/`, datos);
    } else {
      await api.post(endpoint, datos);
    }
    setEditando(null);
    listado.recargar();
    return `${Nombre} ${editando?.id ? `actualizad${o}` : `cread${o}`} correctamente.`;
  }

  async function eliminar() {
    try {
      await api.eliminar(`${endpoint}${eliminando.id}/`);
      avisar(`${Nombre} eliminad${o}.`);
      listado.recargar();
    } catch (e) {
      manejarError(e);
    }
    setEliminando(null);
  }

  return (
    <div>
      <Encabezado titulo={titulo} descripcion={descripcion}>
        {puedeEscribir && campos && <button className="btn btn-primario" onClick={() => setEditando({})}>+ Nuev{o} {nombreRegistro}</button>}
      </Encabezado>
      <Filtros definicion={filtros} valores={listado.filtros} alCambiar={listado.setFiltros} />
      <div className="tarjeta">
        {listado.error ? (
          <div className="error-general">{listado.error.message}</div>
        ) : listado.cargando && !listado.datos ? (
          <Cargando />
        ) : listado.filas.length === 0 ? (
          <Vacio />
        ) : (
          <div className="tabla-scroll">
            <table className="tabla">
              <thead>
                <tr>
                  {columnas.map((c) => <th key={c.titulo}>{c.titulo}</th>)}
                  {(puedeEscribir || accionesExtra) && <th className="col-acciones">Acciones</th>}
                </tr>
              </thead>
              <tbody>
                {listado.filas.map((fila) => (
                  <tr key={fila.id} className={alClicFila ? "fila-enlace" : undefined} onClick={alClicFila ? () => alClicFila(fila) : undefined}
                    title={alClicFila ? "Ver detalle" : undefined}>
                    {columnas.map((c) => <td key={c.titulo}>{c.render ? c.render(fila) : fila[c.campo] ?? "—"}</td>)}
                    {(puedeEscribir || accionesExtra) && (
                      <td className="col-acciones" onClick={(e) => e.stopPropagation()}>
                        {accionesExtra && accionesExtra(fila, listado.recargar)}
                        {puedeEscribir && campos && puedeEditarFila(fila) && (
                          <button className="btn btn-chico" onClick={() => setEditando(fila)}>Editar</button>
                        )}
                        {puedeEliminar && (
                          <button className="btn btn-chico btn-peligro-suave" onClick={() => setEliminando(fila)}>Eliminar</button>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <Paginacion datos={listado.datos} pagina={listado.pagina} setPagina={listado.setPagina} />
      </div>

      <Modal titulo={editando?.id ? `Editar ${nombreRegistro}` : `Nuev${o} ${nombreRegistro}`} abierto={Boolean(editando)} alCerrar={() => setEditando(null)} ancho={720}>
        {editando && (
          <Formulario campos={campos} inicial={editando} editando={Boolean(editando.id)} alGuardar={guardar} alCancelar={() => setEditando(null)} />
        )}
      </Modal>
      <Confirmar
        abierto={Boolean(eliminando)}
        titulo={`Eliminar ${nombreRegistro}`}
        mensaje={textoEliminar || `¿Eliminar ${femenino ? "esta" : "este"} ${nombreRegistro}? Si tiene operaciones asociadas, el sistema impedirá la eliminación.`}
        textoBoton="Eliminar"
        peligro
        alConfirmar={eliminar}
        alCerrar={() => setEliminando(null)}
      />
    </div>
  );
}
