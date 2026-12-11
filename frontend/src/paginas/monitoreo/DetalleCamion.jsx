/**
 * Páginas de detalle de un camión y de un sensor.
 *
 * Muestran la información del camión y de su conductor, el viaje actual, la última ubicación
 * en el mapa, el estado térmico actual (temperatura y humedad) y el gráfico con todas las
 * lecturas registradas en la base de datos durante la ruta actual.
 */
import { Link, useParams } from "react-router-dom";
import { useAuth } from "../../auth/AuthContext";
import Mapa from "../../componentes/Mapa";
import { Cargando, Insignia, Tarjeta, Vacio, Volver } from "../../componentes/ui";
import { R } from "../../menu";
import { fecha, fechaHora, grados, kg, numero } from "../../utils/formato";
import { useRecurso } from "../../utils/hooks";
import { Dato } from "../logistica/Logistica";
import { GraficoTempHumedad } from "./Monitoreo";

const ALCANCES = {
  viaje_actual: "Lecturas registradas desde el inicio del viaje en curso",
  ultimo_viaje: "El camión no tiene un viaje en curso: lecturas de su último viaje",
  ultimas_horas: "El camión no tiene viajes con lecturas: últimas 6 horas registradas",
};

const porcentaje = (v) => (v === null || v === undefined ? "—" : `${numero(v)} %`);

export const claseTemperatura = (condicion) => (condicion ? `temp-${condicion.toLowerCase()}` : "");

/** Lectura actual destacada (temperatura y humedad). */
export function LecturaActual({ lectura, condicion }) {
  if (!lectura) return <Vacio texto="El camión aún no tiene lecturas registradas." />;
  return (
    <>
      <div className="lectura-grande">
        <div>
          <span className="unidad">Temperatura</span>
          <span className={`valor ${claseTemperatura(condicion)}`}>{grados(lectura.temperatura)}</span>
        </div>
        <div>
          <span className="unidad">Humedad relativa</span>
          <span className="valor">{porcentaje(lectura.humedad)}</span>
        </div>
        <div>
          <span className="unidad">Condición</span>
          <Insignia valor={condicion} />
        </div>
      </div>
      <small className="texto-suave">Medida el {fechaHora(lectura.fecha_hora)} por {lectura.sensor} · {lectura.simulada ? "lectura simulada / manual" : "sensor ESP32"}</small>
    </>
  );
}

/** Origen → destino con el avance estimado del viaje. */
export function Trayecto({ viaje, ubicacion }) {
  if (!viaje) return null;
  const r = viaje.ruta;
  return (
    <>
      <div className="trayecto">
        <div className="punto"><span>Partió de</span><strong>{r.origen}</strong><span>{fechaHora(viaje.inicio_real || viaje.salida_programada)}</span></div>
        <div className="flecha">→</div>
        <div className="punto"><span>Debe llegar a</span><strong>{r.destino}</strong><span>estimado {fechaHora(viaje.llegada_estimada_real)}</span></div>
      </div>
      {viaje.progreso_tiempo !== null && (
        <>
          <div className="barra-progreso" title={`${viaje.progreso_tiempo}% del tiempo estimado`}><div style={{ width: `${viaje.progreso_tiempo}%` }} /></div>
          <small className="texto-suave">
            {numero(viaje.progreso_tiempo)} % del tiempo estimado ({r.duracion_estimada_min} min, {numero(r.distancia_km)} km)
            {ubicacion?.km_al_destino !== undefined && ` · faltan ~${numero(ubicacion.km_al_destino)} km en línea recta`}
          </small>
        </>
      )}
    </>
  );
}

function puntosRecorrido(lecturas) {
  return lecturas.filter((l) => l.latitud !== null && l.longitud !== null).map((l) => [l.latitud, l.longitud]);
}

/** Mapa del viaje actual (o del último) con la ubicación del camión. */
export function MapaCamion({ ficha, alto }) {
  const viaje = ficha.viaje_actual || ficha.ultimo_viaje;
  return (
    <Mapa
      alto={alto}
      origen={viaje?.ruta.origen_coords ? { coords: viaje.ruta.origen_coords, nombre: viaje.ruta.origen } : null}
      destino={viaje?.ruta.destino_coords ? { coords: viaje.ruta.destino_coords, nombre: viaje.ruta.destino } : null}
      posicion={ficha.ultima_ubicacion ? { ...ficha.ultima_ubicacion, etiqueta: ficha.camion.patente } : null}
      recorrido={puntosRecorrido(ficha.serie.lecturas)}
    />
  );
}

export function GraficoRuta({ serie, alto }) {
  return (
    <>
      <p className="nota">{ALCANCES[serie.alcance]} ({fechaHora(serie.desde)}{serie.hasta ? ` a ${fechaHora(serie.hasta)}` : " a hoy"}).</p>
      {serie.lecturas.length ? <GraficoTempHumedad datos={serie.lecturas} alto={alto} /> : <Vacio texto="No hay lecturas registradas en este período." />}
      {serie.resumen.total > 0 && (
        <div className="grilla-datos">
          <Dato t="Lecturas" v={serie.resumen.total} />
          <Dato t="Temp. mínima / máxima" v={`${grados(serie.resumen.minima)} / ${grados(serie.resumen.maxima)}`} />
          <Dato t="Temp. promedio" v={grados(serie.resumen.promedio)} />
          <Dato t="Humedad mín. / máx." v={`${porcentaje(serie.resumen.humedad_minima)} / ${porcentaje(serie.resumen.humedad_maxima)}`} />
          <Dato t="Fuera del rango normal" v={serie.resumen.fuera_rango} />
          <Dato t="Lecturas críticas" v={serie.resumen.criticas} />
        </div>
      )}
    </>
  );
}

/** Contenido común de la ficha del camión (también se usa en la ficha del sensor). */
export function FichaCamion({ ficha, ocultarSensores = false }) {
  const { tieneRol } = useAuth();
  const gestion = tieneRol(R.ADMIN, R.OPERACIONES);
  const { camion: c, conductor, viaje_actual: viaje } = ficha;
  return (
    <>
      {ficha.alerta_activa && (
        <div className="aviso-banda aviso-banda-rojo">
          ⚠ Alerta crítica <Link to={`/monitoreo/alertas?ver=${ficha.alerta_activa.id}`}>{ficha.alerta_activa.codigo}</Link>: {numero(ficha.alerta_activa.minutos)} min sobre -15 °C
          (máx. {grados(ficha.alerta_activa.temperatura_maxima)}){ficha.alerta_activa.riesgo_perdida && <strong> · RIESGO DE PÉRDIDA DE CARGA</strong>}
        </div>
      )}
      <div className="grilla-2">
        <div className="tarjeta">
          <h3>Estado actual</h3>
          <LecturaActual lectura={ficha.ultima_lectura} condicion={ficha.condicion} />
        </div>
        <div className="tarjeta">
          <h3>{viaje ? `Viaje en curso ${viaje.codigo}` : "Sin viaje en curso"}</h3>
          {viaje ? (
            <>
              <Trayecto viaje={viaje} ubicacion={ficha.ultima_ubicacion} />
              <div className="grilla-datos">
                <Dato t="Carga" v={`${kg(viaje.peso_total_kg)} en ${viaje.cargas.length} carga(s)`} />
                <Dato t="Clientes" v={[...new Set(viaje.cargas.map((x) => x.cliente))].join(", ") || "—"} />
              </div>
              {gestion && <Link className="btn btn-chico" to={`/logistica/viajes?ver=${viaje.id}`}>Ver viaje</Link>}
            </>
          ) : ficha.ultimo_viaje ? (
            <p className="texto-suave">Último viaje: {ficha.ultimo_viaje.codigo} · {ficha.ultimo_viaje.ruta.origen} → {ficha.ultimo_viaje.ruta.destino}, finalizado el {fechaHora(ficha.ultimo_viaje.fin_real)}.</p>
          ) : <p className="texto-suave">El camión no registra viajes iniciados.</p>}
        </div>
      </div>

      <div className="tarjeta">
        <div className="tarjeta-cab">
          <h3>Última ubicación</h3>
          {ficha.ultima_ubicacion && (
            <small className="texto-suave">
              {numero(ficha.ultima_ubicacion.latitud)}, {numero(ficha.ultima_ubicacion.longitud)} · {fechaHora(ficha.ultima_ubicacion.fecha_hora)}
              {ficha.ultima_ubicacion.estimada ? " · posición estimada sobre la ruta (lectura simulada)" : " · GPS del teléfono del conductor"}
            </small>
          )}
        </div>
        <MapaCamion ficha={ficha} />
        {!ficha.ultima_ubicacion && (ficha.viaje_actual || ficha.ultimo_viaje) && (
          <small className="texto-suave">Aún no hay lecturas con ubicación: se muestra la ruta {ficha.viaje_actual ? "del viaje en curso" : "del último viaje"}.</small>
        )}
      </div>

      <div className="tarjeta">
        <h3>Temperatura y humedad de la ruta {viaje ? "actual" : ""}</h3>
        <GraficoRuta serie={ficha.serie} />
      </div>

      <div className="grilla-2">
        <div className="tarjeta">
          <h3>Camión {c.patente}</h3>
          <div className="grilla-datos">
            <Dato t="Marca / modelo" v={`${c.marca} ${c.modelo} (${c.anio})`} />
            <Dato t="Capacidad" v={kg(c.capacidad_kg)} />
            <Dato t="Sede" v={c.sede} />
            <Dato t="Estado" v={<span><Insignia valor={c.estado} texto={c.estado_nombre} /></span>} />
          </div>
          {!ocultarSensores && (
            <>
              <h4>Sensores</h4>
              {ficha.sensores.length === 0 ? <Vacio texto="Sin sensores instalados." /> : (
                <ul className="lista-simple">
                  {ficha.sensores.map((s) => (
                    <li key={s.id}>
                      {gestion ? <Link to={`/monitoreo/sensores/${s.id}`}>{s.codigo}</Link> : <strong>{s.codigo}</strong>}
                      <span>{s.modelo} <Insignia valor={s.estado} texto={s.estado_nombre} /></span>
                    </li>
                  ))}
                </ul>
              )}
            </>
          )}
        </div>
        <div className="tarjeta">
          <h3>Conductor {viaje ? "del viaje" : "responsable"}</h3>
          {!conductor ? <Vacio texto="El camión no tiene un conductor asignado." /> : (
            <>
              <div className="grilla-datos">
                <Dato t="Nombre" v={conductor.nombre} />
                <Dato t="RUT" v={conductor.rut} />
                <Dato t="Teléfono" v={conductor.telefono ? <a href={`tel:${conductor.telefono}`}>{conductor.telefono}</a> : "—"} />
                <Dato t="Sede" v={conductor.sede} />
                <Dato t="Licencia" v={`${conductor.licencia_clase} · ${conductor.licencia_numero}`} />
                <Dato t="Vence" v={`${fecha(conductor.licencia_vencimiento)} (${conductor.licencia_dias_restantes} días)`} />
                <Dato t="Disponibilidad" v={<span><Insignia valor={conductor.disponibilidad} texto={conductor.disponibilidad_nombre} /></span>} />
              </div>
              {viaje && ficha.conductor_asignado && ficha.conductor_asignado !== conductor.nombre && (
                <small className="texto-suave">Conductor responsable del monitoreo: {ficha.conductor_asignado}</small>
              )}
            </>
          )}
        </div>
      </div>

      <div className="tarjeta">
        <h3>Alertas térmicas recientes</h3>
        {ficha.alertas.length === 0 ? <Vacio texto="Sin alertas registradas." /> : (
          <table className="tabla tabla-compacta">
            <thead><tr><th>Código</th><th>Fecha</th><th>Sensor</th><th>Máx.</th><th>Duración</th><th>Estado</th></tr></thead>
            <tbody>
              {ficha.alertas.map((a) => (
                <tr key={a.id}>
                  <td><Link to={`/monitoreo/alertas?ver=${a.id}`}>{a.codigo}</Link></td><td>{fechaHora(a.fecha_alerta)}</td><td>{a.sensor}</td>
                  <td>{grados(a.temperatura_maxima)}</td><td>{numero(a.minutos)} min</td>
                  <td><Insignia valor={a.estado} texto={a.estado_nombre} />{a.riesgo_perdida && <> <Insignia valor="CRITICA" texto="pérdida" /></>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  );
}

/* ------------------------------------------------------------------ */
export function DetalleCamion() {
  const { id } = useParams();
  const { datos: ficha, error, recargar } = useRecurso(`/monitoreo/camiones/${id}/`);
  if (error) return <div className="tarjeta error-general">{error.message}</div>;
  if (!ficha) return <Cargando />;
  const c = ficha.camion;
  return (
    <div>
      <div className="ficha-cab">
        <div>
          <h1>Camión {c.patente} <Insignia valor={ficha.condicion} /> <Insignia valor={c.estado} texto={c.estado_nombre} /></h1>
          <p>{c.marca} {c.modelo} · {c.sede}{ficha.conductor ? ` · ${ficha.conductor.nombre}` : ""} · actualizado {fechaHora(ficha.generado_en)}</p>
        </div>
        <div className="botonera">
          <button className="btn" onClick={recargar}>Actualizar</button>
          <Volver a="/monitoreo/flota" />
        </div>
      </div>
      <FichaCamion ficha={ficha} />
    </div>
  );
}

/* ------------------------------------------------------------------ */
export function DetalleSensor() {
  const { id } = useParams();
  const { datos: s, error, recargar } = useRecurso(`/monitoreo/sensores/${id}/detalle/`);
  if (error) return <div className="tarjeta error-general">{error.message}</div>;
  if (!s) return <Cargando />;
  const ficha = s.ficha_camion;
  return (
    <div>
      <div className="ficha-cab">
        <div>
          <h1>Sensor {s.codigo} <Insignia valor={s.estado} texto={s.estado_nombre} /></h1>
          <p>
            {s.modelo} · {s.camion ? <>instalado en <Link to={`/monitoreo/camiones/${s.camion}`}>{s.camion_patente}</Link></> : "sin vehículo asignado"}
            {s.fecha_instalacion ? ` desde el ${fecha(s.fecha_instalacion)}` : ""}
          </p>
        </div>
        <div className="botonera">
          <button className="btn" onClick={recargar}>Actualizar</button>
          <Volver a="/monitoreo/sensores" />
        </div>
      </div>
      <div className="kpis">
        <Tarjeta titulo="Última temperatura" valor={s.ultima_lectura ? grados(s.ultima_lectura.temperatura) : "—"} detalle={s.ultima_lectura ? fechaHora(s.ultima_lectura.fecha_hora) : "sin lecturas"} tono={s.ultima_lectura?.condicion === "CRITICA" ? "rojo" : s.ultima_lectura ? "verde" : undefined} />
        <Tarjeta titulo="Última humedad" valor={porcentaje(s.ultima_lectura?.humedad)} />
        <Tarjeta titulo="Lecturas registradas" valor={numero(s.total_lecturas)} detalle={s.primera_lectura ? `desde ${fecha(s.primera_lectura)}` : undefined} a={`/monitoreo/lecturas?sensor=${s.id}`} />
        {ficha && <Tarjeta titulo="Camión" valor={ficha.camion.patente} detalle={ficha.camion.sede} a={`/monitoreo/camiones/${ficha.camion.id}`} />}
      </div>
      {s.observaciones && <p className="nota">{s.observaciones}</p>}
      {ficha ? <FichaCamion ficha={ficha} ocultarSensores /> : <Vacio texto="El sensor no está instalado en un camión; no hay ruta actual que mostrar." />}
    </div>
  );
}
