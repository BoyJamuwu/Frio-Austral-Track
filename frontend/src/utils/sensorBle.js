/**
 * Conexión con el sensor ESP32 mediante la Web Bluetooth API (Bluetooth de baja energía).
 *
 * El ESP32 publica un servicio propio con una característica de tipo "notify".
 * Cada notificación es un JSON con la lectura:
 *   {"t": -19.5, "h": 62.1, "edad_s": 0}
 *   t      = temperatura en °C
 *   h      = humedad relativa en %
 *   edad_s = segundos transcurridos desde la medición (0 si es la lectura actual;
 *            mayor que 0 si la lectura estaba guardada en el ESP32 porque el
 *            teléfono no estaba conectado).
 *
 * Requisitos del navegador: Chrome o Edge, y la página abierta en HTTPS o en localhost.
 */
export const SERVICIO_UUID = "8f1c0001-5a3e-4b7a-9e2d-46a0f1a7c0de";
export const LECTURA_UUID = "8f1c0002-5a3e-4b7a-9e2d-46a0f1a7c0de";
export const PREFIJO_NOMBRE = "FrioAustral";

export const bluetoothDisponible = () => typeof navigator !== "undefined" && "bluetooth" in navigator;

/** Fecha de la medición redondeada al minuto (las lecturas se registran cada 5 minutos). */
function fechaMedicion(edadSegundos) {
  const ms = Date.now() - (Number(edadSegundos) || 0) * 1000;
  return new Date(Math.round(ms / 60000) * 60000).toISOString();
}

/**
 * Abre el selector de dispositivos del navegador, se conecta al ESP32 y se suscribe
 * a sus lecturas. Devuelve el nombre del dispositivo y una función para desconectarse.
 */
export async function conectarSensor({ alLeer, alDesconectar }) {
  const dispositivo = await navigator.bluetooth.requestDevice({
    filters: [{ namePrefix: PREFIJO_NOMBRE }],
    optionalServices: [SERVICIO_UUID],
  });
  dispositivo.addEventListener("gattserverdisconnected", () => alDesconectar?.());

  const servidor = await dispositivo.gatt.connect();
  const servicio = await servidor.getPrimaryService(SERVICIO_UUID);
  const caracteristica = await servicio.getCharacteristic(LECTURA_UUID);

  caracteristica.addEventListener("characteristicvaluechanged", (evento) => {
    const texto = new TextDecoder().decode(evento.target.value);
    let datos;
    try {
      datos = JSON.parse(texto);
    } catch {
      return; // mensaje incompleto o con otro formato: se ignora
    }
    alLeer({
      temperatura: Number(datos.t),
      humedad: datos.h === undefined || datos.h === null ? null : Number(datos.h),
      fecha_hora: fechaMedicion(datos.edad_s),
    });
  });
  await caracteristica.startNotifications();

  return {
    nombre: dispositivo.name,
    desconectar: () => {
      if (dispositivo.gatt.connected) dispositivo.gatt.disconnect();
    },
  };
}
