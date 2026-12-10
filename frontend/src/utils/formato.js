const fmtFechaHora = new Intl.DateTimeFormat("es-CL", { dateStyle: "short", timeStyle: "short", timeZone: "America/Santiago" });
const fmtFecha = new Intl.DateTimeFormat("es-CL", { dateStyle: "short", timeZone: "America/Santiago" });
const fmtHora = new Intl.DateTimeFormat("es-CL", { timeStyle: "short", timeZone: "America/Santiago" });
const fmtNumero = new Intl.NumberFormat("es-CL", { maximumFractionDigits: 2 });

export const fechaHora = (v) => (v ? fmtFechaHora.format(new Date(v)) : "—");
export const fecha = (v) => (v ? fmtFecha.format(new Date(v.length === 10 ? `${v}T12:00:00` : v)) : "—");
export const hora = (v) => (v ? fmtHora.format(new Date(v)) : "—");
export const numero = (v) => (v === null || v === undefined || v === "" ? "—" : fmtNumero.format(Number(v)));
export const kg = (v) => (v === null || v === undefined ? "—" : `${numero(v)} kg`);
export const grados = (v) => (v === null || v === undefined ? "—" : `${numero(v)} °C`);

/** Valor para <input type="datetime-local"> a partir de una fecha ISO (hora local del navegador). */
export function aInputFechaHora(v) {
  const d = v ? new Date(v) : new Date();
  const local = new Date(d.getTime() - d.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 16);
}

/** Convierte el valor de <input type="datetime-local"> en ISO con zona horaria. */
export const desdeInputFechaHora = (v) => (v ? new Date(v).toISOString() : null);

export const hoyISO = () => aInputFechaHora().slice(0, 10);
