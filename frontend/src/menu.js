// Menú lateral por rol. El backend vuelve a validar cada permiso (la interfaz sólo organiza la navegación).
export const R = {
  ADMIN: "ADMIN",
  OPERACIONES: "OPERACIONES",
  CALIDAD: "CALIDAD",
  CONDUCTOR: "CONDUCTOR",
  CLIENTE: "CLIENTE",
};
const { ADMIN, OPERACIONES, CALIDAD, CONDUCTOR, CLIENTE } = R;

export const MENU = [
  {
    titulo: "Inicio",
    items: [{ ruta: "/mi-panel", texto: "Mi panel", roles: [CONDUCTOR] }],
  },
  {
    titulo: "Logística (Anexo A)",
    items: [
      { ruta: "/logistica", texto: "Panel operacional", roles: [ADMIN, OPERACIONES] },
      { ruta: "/logistica/viajes", texto: "Viajes", roles: [ADMIN, OPERACIONES] },
      { ruta: "/logistica/viajes", texto: "Mis viajes", roles: [CONDUCTOR] },
      { ruta: "/logistica/cargas", texto: "Cargas", roles: [ADMIN, OPERACIONES] },
      { ruta: "/logistica/rutas", texto: "Rutas", roles: [ADMIN, OPERACIONES] },
    ],
  },
  {
    titulo: "Monitoreo térmico (Anexo B)",
    items: [
      { ruta: "/monitoreo", texto: "Panel de monitoreo", roles: [ADMIN, OPERACIONES] },
      { ruta: "/monitoreo/flota", texto: "Estado térmico", roles: [ADMIN, OPERACIONES] },
      { ruta: "/monitoreo/flota", texto: "Mi camión", roles: [CONDUCTOR] },
      { ruta: "/monitoreo/sensor", texto: "Sensor del camión", roles: [CONDUCTOR, OPERACIONES] },
      { ruta: "/monitoreo/lecturas", texto: "Lecturas", roles: [ADMIN, OPERACIONES, CONDUCTOR] },
      { ruta: "/monitoreo/alertas", texto: "Alertas e incidencias", roles: [ADMIN, OPERACIONES, CONDUCTOR] },
      { ruta: "/monitoreo/sensores", texto: "Sensores", roles: [ADMIN, OPERACIONES] },
    ],
  },
  {
    titulo: "Trazabilidad (Anexo C)",
    items: [
      { ruta: "/trazabilidad", texto: "Panel de trazabilidad", roles: [ADMIN, CALIDAD, CLIENTE] },
      { ruta: "/trazabilidad/operaciones", texto: "Operaciones de transporte", roles: [ADMIN, CALIDAD] },
      { ruta: "/trazabilidad/operaciones", texto: "Mis entregas", roles: [CLIENTE] },
      { ruta: "/trazabilidad/lotes", texto: "Lotes", roles: [ADMIN, CALIDAD] },
      { ruta: "/trazabilidad/lotes", texto: "Mis lotes", roles: [CLIENTE] },
      { ruta: "/trazabilidad/productos", texto: "Productos", roles: [ADMIN, CALIDAD] },
      { ruta: "/trazabilidad/certificados", texto: "Certificados", roles: [ADMIN, CALIDAD, CLIENTE] },
    ],
  },
  {
    titulo: "Registros maestros",
    items: [
      { ruta: "/maestros/camiones", texto: "Camiones", roles: [ADMIN, OPERACIONES] },
      { ruta: "/maestros/conductores", texto: "Conductores", roles: [ADMIN, OPERACIONES] },
      { ruta: "/maestros/clientes", texto: "Clientes", roles: [ADMIN, CALIDAD] },
      { ruta: "/maestros/sedes", texto: "Sedes", roles: [ADMIN] },
      { ruta: "/maestros/usuarios", texto: "Usuarios y roles", roles: [ADMIN] },
    ],
  },
];

/** Página de inicio según el rol. */
export const INICIO = {
  ADMIN: "/logistica",
  OPERACIONES: "/logistica",
  CALIDAD: "/trazabilidad",
  CONDUCTOR: "/mi-panel",
  CLIENTE: "/trazabilidad",
};
