/**
 * Sensor del camión (pantalla del conductor).
 *
 * - Conecta el teléfono con el sensor ESP32 por Bluetooth (Web Bluetooth API).
 * - Muestra cada lectura (temperatura, humedad, fecha y hora) y la envía a la API.
 * - Sin internet, guarda las lecturas en localStorage como «Pendiente de sincronizar».
 * - Al volver internet, las sincroniza automáticamente (ver componentes/Layout.jsx).
 * - Si se intenta cerrar o recargar la página sin internet con el sensor conectado,
 *   el navegador muestra una advertencia.
 * - Cada lectura lleva la ubicación del camión, tomada del GPS del teléfono (si el
 *   conductor da permiso); así operaciones ve en el mapa dónde va el camión.
 */
import { useEffect, useRef, useState } from "react";
import { useAuth } from "../../auth/AuthContext";
import { Campo, Encabezado, Insignia, Tarjeta, Vacio, useAvisos } from "../../componentes/ui";
import { aInputFechaHora, desdeInputFechaHora, fechaHora, grados, numero } from "../../utils/formato";
import { useOpciones } from "../../utils/hooks";
import { agregarPendiente, alCambiarPendientes, enviarLectura, leerRechazadas, pendientesDe, sincronizarPendientes } from "../../utils/colaOffline";
import { bluetoothDisponible, conectarSensor } from "../../utils/sensorBle";

const ESTADOS_ENVIO = {
  ENVIADA: { valor: "NORMAL", texto: "enviada a la API" },
  PENDIENTE: { valor: "PENDIENTE", texto: "pendiente de sincronizar" },
  RECHAZADA: { valor: "CRITICA", texto: "rechazada por la API" },
};

export default function SensorCamion() {
  const avisar = useAvisos();
  const { usuario } = useAuth();
  const sensores = useOpciones("/monitoreo/sensores/", (s) => `${s.codigo} · ${s.camion_patente || "sin vehículo"}`, { estado: "ACTIVO" });
  const [sensor, setSensor] = useState("");
  const [conexion, setConexion] = useState(null);
  const [estadoBle, setEstadoBle] = useState("DESCONECTADO");
  const [enLinea, setEnLinea] = useState(navigator.onLine);
  const [pendientes, setPendientes] = useState(() => pendientesDe(usuario.id));
  const [rechazadas, setRechazadas] = useState(leerRechazadas);
  const [ultima, setUltima] = useState(null);
  const [prueba, setPrueba] = useState({ temperatura: "-20", humedad: "60", fecha_hora: aInputFechaHora() });
  const sensorRef = useRef(sensor);
  sensorRef.current = sensor;
  const [gps, setGps] = useState({ estado: "geolocation" in navigator ? "BUSCANDO" : "NO_DISPONIBLE" });
  const gpsRef = useRef(null);

  // Ubicación del teléfono (GPS). Se adjunta a cada lectura que se envía o queda pendiente.
  useEffect(() => {
    if (!("geolocation" in navigator)) return undefined;
    const id = navigator.geolocation.watchPosition(
      (p) => {
        gpsRef.current = { latitud: Number(p.coords.latitude.toFixed(6)), longitud: Number(p.coords.longitude.toFixed(6)), en: Date.now(), precision: p.coords.accuracy };
        setGps({ estado: "ACTIVO", ...gpsRef.current });
      },
      (e) => setGps({ estado: e.code === e.PERMISSION_DENIED ? "DENEGADO" : "SIN_SENAL" }),
      { enableHighAccuracy: true, maximumAge: 30000, timeout: 30000 },
    );
    return () => navigator.geolocation.clearWatch(id);
  }, []);

  /** Última posición conocida, si tiene menos de 5 minutos. */
  const ubicacionActual = () => (gpsRef.current && Date.now() - gpsRef.current.en < 5 * 60e3
    ? { latitud: gpsRef.current.latitud, longitud: gpsRef.current.longitud } : {});

  useEffect(() => {
    if (!sensor && sensores.length) setSensor(String(sensores[0].valor));
  }, [sensores, sensor]);

  // Estado de internet y de la cola de pendientes.
  useEffect(() => {
    const online = () => setEnLinea(true);
    const offline = () => setEnLinea(false);
    window.addEventListener("online", online);
    window.addEventListener("offline", offline);
    const quitar = alCambiarPendientes((todas) => {
      const lista = todas.filter((l) => l.usuario === usuario.id);
      setPendientes(lista);
      setRechazadas(leerRechazadas());
      // Si la última lectura estaba pendiente y ya no está en la cola, se sincronizó.
      setUltima((u) => (u && u.envio === "PENDIENTE" && !lista.some((l) => l.fecha_hora === u.fecha_hora && l.sensor === u.sensor)
        ? { ...u, envio: "ENVIADA" } : u));
    });
    return () => {
      window.removeEventListener("online", online);
      window.removeEventListener("offline", offline);
      quitar();
    };
  }, [usuario.id]);

  // Advertencia al cerrar o recargar sin internet con el sensor conectado.
  useEffect(() => {
    const antesDeSalir = (e) => {
      if (estadoBle === "CONECTADO" && !navigator.onLine) {
        e.preventDefault();
        e.returnValue = "Sin conexión a internet: se perderá la conexión Bluetooth con el sensor y deberá volver a conectarlo.";
        return e.returnValue;
      }
      return undefined;
    };
    window.addEventListener("beforeunload", antesDeSalir);
    return () => window.removeEventListener("beforeunload", antesDeSalir);
  }, [estadoBle]);

  // Al salir de la pantalla se cierra la conexión Bluetooth.
  useEffect(() => () => conexion?.desconectar(), [conexion]);

  async function procesar(lectura) {
    const datos = { desde_sensor: true, ...ubicacionActual(), ...lectura, sensor: Number(sensorRef.current) };
    if (!navigator.onLine) {
      agregarPendiente(datos, usuario.id);
      setUltima({ ...datos, envio: "PENDIENTE" });
      return;
    }
    try {
      const r = await enviarLectura(datos);
      setUltima({ ...datos, envio: "ENVIADA", condicion: r.lectura?.condicion, condicion_nombre: r.lectura?.condicion_nombre });
      if (r.procesamiento?.alerta_generada || r.procesamiento?.riesgo_perdida) avisar(r.mensaje, "alerta");
    } catch (e) {
      if (e.estado === 0) {
        // La API no responde (por ejemplo, se cortó la señal justo al enviar).
        agregarPendiente(datos, usuario.id);
        setUltima({ ...datos, envio: "PENDIENTE" });
      } else {
        setUltima({ ...datos, envio: "RECHAZADA", mensaje: e.message });
        avisar(e.message, "error");
      }
    }
  }

  async function conectar() {
    if (!sensor) {
      avisar("Seleccione el sensor de su camión.", "error");
      return;
    }
    setEstadoBle("CONECTANDO");
    try {
      const c = await conectarSensor({
        alLeer: procesar,
        alDesconectar: () => {
          setEstadoBle("DESCONECTADO");
          setConexion(null);
          avisar("Se perdió la conexión Bluetooth con el sensor. Vuelva a conectarlo.", "error");
        },
      });
      setConexion(c);
      setEstadoBle("CONECTADO");
      avisar(`Sensor ${c.nombre} conectado.`);
    } catch (e) {
      setEstadoBle("DESCONECTADO");
      if (e.name !== "NotFoundError") avisar(`No se pudo conectar el sensor: ${e.message}`, "error");
    }
  }

  function desconectar() {
    conexion?.desconectar();
    setConexion(null);
    setEstadoBle("DESCONECTADO");
  }

  async function sincronizarAhora() {
    const r = await sincronizarPendientes(usuario.id);
    let texto = `Se sincronizaron ${r.enviadas} lectura(s).`;
    if (r.alertas) texto += ` Se generaron ${r.alertas} alerta(s) crítica(s).`;
    if (r.rechazadas.length) texto += ` ${r.rechazadas.length} lectura(s) fueron rechazadas por la API.`;
    avisar(texto, r.rechazadas.length ? "error" : "exito");
  }

  function registrarPrueba(e) {
    e.preventDefault();
    procesar({
      temperatura: Number(prueba.temperatura),
      humedad: prueba.humedad === "" ? null : Number(prueba.humedad),
      fecha_hora: desdeInputFechaHora(prueba.fecha_hora),
      desde_sensor: false,
    });
  }

  const soportado = bluetoothDisponible();
  const poner = (k) => (e) => setPrueba({ ...prueba, [k]: e.target.value });

  return (
    <div>
      <Encabezado titulo="Sensor del camión" descripcion="Conexión con el sensor ESP32 por Bluetooth. Las lecturas se envían a la API y, sin internet, quedan guardadas en el teléfono hasta que vuelva la conexión.">
        <select value={sensor} onChange={(e) => setSensor(e.target.value)} disabled={estadoBle !== "DESCONECTADO"}>
          <option value="">— Sensor —</option>
          {sensores.map((s) => <option key={s.valor} value={s.valor}>{s.nombre}</option>)}
        </select>
        {estadoBle === "CONECTADO" ? (
          <button className="btn" onClick={desconectar}>Desconectar sensor</button>
        ) : (
          <button className="btn btn-primario" onClick={conectar} disabled={!soportado || estadoBle === "CONECTANDO"}>
            {estadoBle === "CONECTANDO" ? "Conectando…" : "Conectar sensor"}
          </button>
        )}
      </Encabezado>

      {!soportado && (
        <p className="nota">
          Este navegador no permite Bluetooth. Use Chrome o Edge y abra la aplicación en HTTPS o en http://localhost.
          Mientras tanto puede usar el registro de prueba de más abajo.
        </p>
      )}

      <div className="kpis">
        <Tarjeta titulo="Sensor" valor={estadoBle === "CONECTADO" ? "Conectado" : estadoBle === "CONECTANDO" ? "Conectando" : "Desconectado"}
          detalle={conexion?.nombre || "Bluetooth de baja energía"} tono={estadoBle === "CONECTADO" ? "verde" : "rojo"} />
        <Tarjeta titulo="Internet" valor={enLinea ? "Con conexión" : "Sin conexión"} detalle={enLinea ? "Las lecturas se envían al momento" : "Las lecturas quedan en el teléfono"} tono={enLinea ? "verde" : "rojo"} />
        <Tarjeta titulo="Pendientes de sincronizar" valor={pendientes.length} detalle="Guardadas en este teléfono" tono={pendientes.length ? "violeta" : "verde"} />
        <Tarjeta titulo="Ubicación (GPS)" tono={gps.estado === "ACTIVO" ? "verde" : "rojo"}
          valor={{ ACTIVO: "Activa", BUSCANDO: "Buscando…", DENEGADO: "Sin permiso", SIN_SENAL: "Sin señal", NO_DISPONIBLE: "No disponible" }[gps.estado]}
          detalle={gps.estado === "ACTIVO" ? `±${Math.round(gps.precision)} m · se envía con cada lectura` : gps.estado === "DENEGADO" ? "Permita la ubicación en el navegador" : "Las lecturas se envían sin ubicación"} />
      </div>

      <div className="tarjeta">
        <h3>Última lectura</h3>
        {!ultima ? <Vacio texto="Aún no se reciben lecturas del sensor." /> : (
          <div className="grilla-datos">
            <div className="dato"><span>Temperatura</span><strong className="camion-temp">{grados(ultima.temperatura)}</strong></div>
            <div className="dato"><span>Humedad</span><strong>{ultima.humedad === null || ultima.humedad === undefined ? "—" : `${numero(ultima.humedad)} %`}</strong></div>
            <div className="dato"><span>Fecha y hora</span><strong>{fechaHora(ultima.fecha_hora)}</strong></div>
            <div className="dato"><span>Ubicación</span><strong>{ultima.latitud !== undefined && ultima.latitud !== null ? `${ultima.latitud}, ${ultima.longitud}` : "sin GPS"}</strong></div>
            <div className="dato"><span>Envío</span><Insignia valor={ESTADOS_ENVIO[ultima.envio].valor} texto={ESTADOS_ENVIO[ultima.envio].texto} /></div>
            {ultima.condicion && <div className="dato"><span>Condición</span><Insignia valor={ultima.condicion} texto={ultima.condicion_nombre} /></div>}
            {ultima.mensaje && <div className="dato"><span>Detalle</span><strong>{ultima.mensaje}</strong></div>}
          </div>
        )}
      </div>

      <div className="tarjeta">
        <div className="tarjeta-cab">
          <h3>Lecturas pendientes de sincronizar</h3>
          <button className="btn btn-chico" onClick={sincronizarAhora} disabled={!enLinea || !pendientes.length}>Sincronizar ahora</button>
        </div>
        {pendientes.length === 0 ? <Vacio texto="No hay lecturas pendientes." /> : (
          <table className="tabla tabla-compacta">
            <thead><tr><th>Fecha y hora</th><th>Temperatura</th><th>Humedad</th><th>Estado</th></tr></thead>
            <tbody>
              {[...pendientes].sort((a, b) => a.fecha_hora.localeCompare(b.fecha_hora)).map((l) => (
                <tr key={l.id}>
                  <td>{fechaHora(l.fecha_hora)}</td><td>{grados(l.temperatura)}</td>
                  <td>{l.humedad === null || l.humedad === undefined ? "—" : `${numero(l.humedad)} %`}</td>
                  <td><Insignia valor="PENDIENTE" texto="pendiente de sincronizar" /></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {rechazadas.length > 0 && (
        <div className="tarjeta">
          <h3>Lecturas rechazadas por la API</h3>
          <p className="nota">Estas lecturas no se registraron. Informe al encargado de operaciones para revisarlas.</p>
          <table className="tabla tabla-compacta">
            <thead><tr><th>Fecha y hora</th><th>Temperatura</th><th>Motivo</th></tr></thead>
            <tbody>
              {rechazadas.map((l) => (
                <tr key={l.id}><td>{fechaHora(l.fecha_hora)}</td><td>{grados(l.temperatura)}</td><td>{l.mensaje}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="tarjeta">
        <h3>Registro de prueba (sin sensor)</h3>
        <p className="nota">Sirve para probar el envío y el modo sin conexión cuando no se tiene el ESP32. La lectura sigue el mismo camino que una lectura del sensor. Recuerde que entre dos lecturas de un mismo sensor deben pasar al menos 5 minutos.</p>
        <form className="formulario" onSubmit={registrarPrueba}>
          <div className="grilla-form">
            <Campo etiqueta="Temperatura (°C)"><input type="number" step="0.1" value={prueba.temperatura} onChange={poner("temperatura")} /></Campo>
            <Campo etiqueta="Humedad (%)"><input type="number" step="0.1" value={prueba.humedad} onChange={poner("humedad")} /></Campo>
            <Campo etiqueta="Fecha y hora de la medición" ancho={2}><input type="datetime-local" value={prueba.fecha_hora} onChange={poner("fecha_hora")} /></Campo>
          </div>
          <div className="acciones-form"><button className="btn" disabled={!sensor}>Registrar lectura de prueba</button></div>
        </form>
      </div>
    </div>
  );
}
