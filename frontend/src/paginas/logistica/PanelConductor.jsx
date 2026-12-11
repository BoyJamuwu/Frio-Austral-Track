/**
 * Panel de inicio del conductor.
 *
 * Muestra si tiene un viaje asignado (en curso o el próximo programado): de dónde partió,
 * hasta dónde debe llegar y su ubicación actual en el mapa, el estado térmico del camión,
 * las alertas abiertas, sus próximos viajes y sus indicadores de los últimos 30 días.
 */
import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/cliente";
import { useAuth } from "../../auth/AuthContext";
import { Cargando, Confirmar, Encabezado, Insignia, Tarjeta, Vacio, useAvisos, useManejarError } from "../../componentes/ui";
import { fecha, fechaHora, grados, kg, numero } from "../../utils/formato";
import { useRecurso } from "../../utils/hooks";
import { pendientesDe } from "../../utils/colaOffline";
import { GraficoRuta, LecturaActual, MapaCamion, Trayecto } from "../monitoreo/DetalleCamion";
import { Dato } from "./Logistica";

const saludo = () => {
  const h = new Date().getHours();
  return h < 12 ? "Buenos días" : h < 20 ? "Buenas tardes" : "Buenas noches";
};

export default function PanelConductor() {
  const { usuario } = useAuth();
  const { datos: d, error, recargar } = useRecurso("/logistica/mi-panel/");
  const [accion, setAccion] = useState(null);
  const avisar = useAvisos();
  const manejarError = useManejarError();
  if (error) return <div className="tarjeta error-general">{error.message}</div>;
  if (!d) return <Cargando />;

  const { viaje, ficha_camion: ficha, conductor } = d;
  const pendientes = pendientesDe(usuario.id).length;
  const enCurso = viaje?.estado === "EN_CURSO";

  async function ejecutar() {
    try {
      const r = await api.post(`/logistica/viajes/${viaje.id}/${accion}/`, {});
      avisar(r.mensaje);
      recargar();
    } catch (e) {
      manejarError(e);
    }
    setAccion(null);
  }

  return (
    <div>
      <Encabezado titulo={`${saludo()}, ${conductor.nombre.split(" ")[0]}`} descripcion={`Su panel de conductor · ${conductor.sede} · actualizado ${fechaHora(d.generado_en)}`}>
        <button className="btn" onClick={recargar}>Actualizar</button>
        <Link className="btn btn-primario" to="/monitoreo/sensor">Sensor del camión</Link>
      </Encabezado>

      {conductor.licencia_dias_restantes <= 30 && (
        <div className={`aviso-banda ${conductor.licencia_dias_restantes < 0 ? "aviso-banda-rojo" : "aviso-banda-ambar"}`}>
          Su licencia {conductor.licencia_clase} {conductor.licencia_dias_restantes < 0 ? "está vencida" : `vence en ${conductor.licencia_dias_restantes} días`} ({fecha(conductor.licencia_vencimiento)}). Avise al encargado de operaciones.
        </div>
      )}
      {ficha?.alerta_activa && (
        <div className="aviso-banda aviso-banda-rojo">
          ⚠ Su camión tiene una alerta crítica activa ({ficha.alerta_activa.codigo}): {numero(ficha.alerta_activa.minutos)} min sobre -15 °C
          {ficha.alerta_activa.riesgo_perdida && <strong> · RIESGO DE PÉRDIDA DE CARGA</strong>}. Revise el equipo de frío y registre lo realizado en{" "}
          <Link to={`/monitoreo/alertas?ver=${ficha.alerta_activa.id}`}>la incidencia</Link>.
        </div>
      )}
      {pendientes > 0 && (
        <div className="aviso-banda aviso-banda-azul">
          Tiene {pendientes} lectura(s) guardadas en este teléfono pendientes de sincronizar. Se enviarán cuando vuelva la conexión.
        </div>
      )}

      {!viaje ? (
        <div className="tarjeta">
          <h3>No tiene viajes asignados</h3>
          <p className="texto-suave">Cuando el encargado de operaciones le programe un viaje, aparecerá aquí con su origen, destino y hora de salida.</p>
        </div>
      ) : (
        <div className="grilla-2">
          <div className="tarjeta">
            <div className="tarjeta-cab">
              <h3>{enCurso ? "Viaje en curso" : "Próximo viaje"} · {viaje.codigo}</h3>
              <Insignia valor={viaje.estado} texto={viaje.estado_nombre} />
            </div>
            {enCurso ? <Trayecto viaje={viaje} ubicacion={ficha?.ultima_ubicacion} /> : (
              <div className="trayecto">
                <div className="punto"><span>Sale desde</span><strong>{viaje.ruta.origen}</strong><span>{fechaHora(viaje.salida_programada)}</span></div>
                <div className="flecha">→</div>
                <div className="punto"><span>Debe llegar a</span><strong>{viaje.ruta.destino}</strong><span>estimado {fechaHora(viaje.llegada_estimada)}</span></div>
              </div>
            )}
            <div className="grilla-datos">
              <Dato t="Camión" v={viaje.camion} />
              <Dato t="Distancia / duración" v={`${numero(viaje.ruta.distancia_km)} km · ${Math.floor(viaje.ruta.duracion_estimada_min / 60)} h ${viaje.ruta.duracion_estimada_min % 60} min`} />
              {ficha?.ultima_ubicacion?.km_al_destino !== undefined && enCurso && <Dato t="Distancia al destino" v={`~${numero(ficha.ultima_ubicacion.km_al_destino)} km`} />}
              <Dato t="Carga total" v={kg(viaje.peso_total_kg)} />
            </div>
            <h4>Carga</h4>
            {viaje.cargas.length === 0 ? <Vacio texto="Sin cargas asignadas." /> : (
              <ul className="lista-simple">
                {viaje.cargas.map((c) => (
                  <li key={c.id}>
                    <span><strong>{c.codigo}</strong> · {c.descripcion}<br /><small>{c.cliente} · {c.cantidad} bultos</small></span>
                    <span>{kg(c.peso_kg)}<br /><small>{numero(c.temperatura_min)} a {numero(c.temperatura_max)} °C</small></span>
                  </li>
                ))}
              </ul>
            )}
            <div className="acciones-form">
              <Link className="btn" to={`/logistica/viajes?ver=${viaje.id}`}>Ver detalle del viaje</Link>
              {viaje.acciones_permitidas.map((a) => (
                <button key={a} className="btn btn-primario" onClick={() => setAccion(a)}>{a === "iniciar" ? "Iniciar viaje" : "Finalizar viaje"}</button>
              ))}
            </div>
          </div>
          <div className="tarjeta">
            <h3>{enCurso ? "Ubicación actual" : "Ruta del viaje"}</h3>
            {ficha && <MapaCamion ficha={enCurso ? ficha : { ...ficha, viaje_actual: viaje, serie: { ...ficha.serie, lecturas: [] }, ultima_ubicacion: null }} alto={360} />}
            {enCurso && ficha && !ficha.ultima_ubicacion && (
              <small className="texto-suave">Conecte el sensor en «Sensor del camión» y permita el acceso a la ubicación para registrar su posición.</small>
            )}
          </div>
        </div>
      )}

      <div className="kpis">
        <Tarjeta titulo="Temperatura actual" valor={ficha?.ultima_lectura ? grados(ficha.ultima_lectura.temperatura) : "—"}
          detalle={ficha?.ultima_lectura ? `${ficha.camion.patente} · ${fechaHora(ficha.ultima_lectura.fecha_hora)}` : "sin lecturas"}
          tono={ficha?.condicion === "CRITICA" ? "rojo" : ficha?.condicion === "DESVIACION" ? "violeta" : ficha?.ultima_lectura ? "verde" : undefined}
          a={ficha ? `/monitoreo/camiones/${ficha.camion.id}` : undefined} />
        <Tarjeta titulo="Incidencias abiertas" valor={ficha?.incidencias_abiertas ?? 0} tono={ficha?.incidencias_abiertas ? "rojo" : "verde"} a="/monitoreo/alertas?abiertas=true" />
        <Tarjeta titulo="Viajes últimos 30 días" valor={d.estadisticas.viajes_finalizados_30_dias} detalle={`${numero(d.estadisticas.km_30_dias)} km · ${kg(d.estadisticas.kg_30_dias)}`} a="/logistica/viajes?estado=FINALIZADO" />
        <Tarjeta titulo="Próximos viajes" valor={d.proximos_viajes.length + (viaje && !enCurso ? 1 : 0)} a="/logistica/viajes?estado=PROGRAMADO" tono="violeta" />
      </div>

      {ficha && (
        <div className="grilla-2">
          <div className="tarjeta">
            <div className="tarjeta-cab">
              <h3>Estado térmico · {ficha.camion.patente}</h3>
              <Link className="btn btn-chico" to={`/monitoreo/camiones/${ficha.camion.id}`}>Ver ficha del camión</Link>
            </div>
            <LecturaActual lectura={ficha.ultima_lectura} condicion={ficha.condicion} />
          </div>
          <div className="tarjeta">
            <h3>Próximos viajes</h3>
            {d.proximos_viajes.length === 0 ? <Vacio texto="No tiene otros viajes programados." /> : (
              <ul className="lista-simple">
                {d.proximos_viajes.map((v) => (
                  <li key={v.id}>
                    <span><Link to={`/logistica/viajes?ver=${v.id}`}><strong>{v.codigo}</strong></Link> · {v.ruta}</span>
                    <span>{fechaHora(v.salida_programada)} · {v.camion}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}

      {ficha && (
        <div className="tarjeta">
          <h3>Temperatura y humedad {enCurso ? "del viaje en curso" : "del camión"}</h3>
          <GraficoRuta serie={ficha.serie} alto={260} />
        </div>
      )}

      <Confirmar
        abierto={Boolean(accion)}
        titulo={accion === "iniciar" ? "Iniciar viaje" : "Finalizar viaje"}
        mensaje={`¿Confirma ${accion === "iniciar" ? "iniciar" : "finalizar"} el viaje ${viaje?.codigo}? Se registrará la fecha y hora actual.`}
        alConfirmar={ejecutar}
        alCerrar={() => setAccion(null)}
      />
    </div>
  );
}
