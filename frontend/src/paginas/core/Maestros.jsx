import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../../api/cliente";
import { useAuth } from "../../auth/AuthContext";
import Formulario from "../../componentes/Formulario";
import PaginaCrud from "../../componentes/PaginaCrud";
import { Encabezado, Insignia } from "../../componentes/ui";
import { R } from "../../menu";
import { fecha, fechaHora, kg } from "../../utils/formato";

const SEDES = { endpoint: "/sedes/", etiqueta: "nombre" };

export function Camiones() {
  const { tieneRol } = useAuth();
  const navegar = useNavigate();
  return (
    <PaginaCrud
      titulo="Camiones refrigerados"
      descripcion="Vehículos de la flota, capacidad, sede y estado de disponibilidad (RF-A01 / RF-B01)."
      endpoint="/camiones/"
      nombreRegistro="camión"
      alClicFila={(f) => navegar(`/monitoreo/camiones/${f.id}`)}
      puedeEscribir={tieneRol(R.ADMIN, R.OPERACIONES)}
      columnas={[
        { titulo: "Patente", render: (f) => <strong>{f.patente}</strong> },
        { titulo: "Marca / modelo", render: (f) => `${f.marca} ${f.modelo} (${f.anio})` },
        { titulo: "Capacidad", render: (f) => kg(f.capacidad_kg) },
        { titulo: "Sede", campo: "sede_nombre" },
        { titulo: "Conductor asignado", render: (f) => f.conductor_asignado_nombre || "—" },
        { titulo: "Estado", render: (f) => <Insignia valor={f.estado} texto={f.estado_nombre} /> },
      ]}
      filtros={[
        { nombre: "search", etiqueta: "Buscar", tipo: "texto", placeholder: "Patente, marca…" },
        { nombre: "sede", etiqueta: "Sede", api: SEDES },
        { nombre: "estado", etiqueta: "Estado", catalogo: "estados_camion" },
        { nombre: "conductor_asignado", etiqueta: "Conductor", api: { endpoint: "/conductores/", etiqueta: "nombre" } },
      ]}
      campos={[
        { nombre: "patente", etiqueta: "Patente", requerido: true, ayuda: "Formato ABCD12 o AB1234", max: 8 },
        { nombre: "marca", etiqueta: "Marca", requerido: true },
        { nombre: "modelo", etiqueta: "Modelo", requerido: true },
        { nombre: "anio", etiqueta: "Año", tipo: "numero", requerido: true },
        { nombre: "capacidad_kg", etiqueta: "Capacidad de carga (kg)", tipo: "numero", requerido: true },
        { nombre: "sede", etiqueta: "Sede", tipo: "select", api: SEDES, requerido: true },
        { nombre: "estado", etiqueta: "Estado", tipo: "select", catalogo: "estados_camion", defecto: "DISPONIBLE",
          ayuda: "«En ruta» lo asigna el sistema al iniciar un viaje" },
        { nombre: "conductor_asignado", etiqueta: "Conductor responsable (monitoreo)", tipo: "select", api: { endpoint: "/conductores/", etiqueta: "nombre" } },
      ]}
    />
  );
}

export function Conductores() {
  const { tieneRol } = useAuth();
  return (
    <PaginaCrud
      titulo="Conductores"
      descripcion="Antecedentes, licencia de conducir, sede y disponibilidad operacional (RF-A02)."
      endpoint="/conductores/"
      nombreRegistro="conductor"
      puedeEscribir={tieneRol(R.ADMIN, R.OPERACIONES)}
      columnas={[
        { titulo: "Nombre", render: (f) => <strong>{f.nombre}</strong> },
        { titulo: "RUT", campo: "rut" },
        { titulo: "Licencia", render: (f) => `${f.licencia_clase} · ${f.licencia_numero}` },
        { titulo: "Vence", render: (f) => fecha(f.licencia_vencimiento) },
        { titulo: "Sede", campo: "sede_nombre" },
        { titulo: "Usuario", campo: "usuario_username" },
        { titulo: "Disponibilidad", render: (f) => <Insignia valor={f.disponibilidad} texto={f.disponibilidad_nombre} /> },
      ]}
      filtros={[
        { nombre: "search", etiqueta: "Buscar", tipo: "texto", placeholder: "Nombre, RUT…" },
        { nombre: "sede", etiqueta: "Sede", api: SEDES },
        { nombre: "disponibilidad", etiqueta: "Disponibilidad", catalogo: "disponibilidad_conductor" },
      ]}
      campos={[
        { nombre: "nombre", etiqueta: "Nombre completo", requerido: true },
        { nombre: "rut", etiqueta: "RUT", requerido: true, ayuda: "Ej: 12345678-5" },
        { nombre: "telefono", etiqueta: "Teléfono" },
        { nombre: "usuario", etiqueta: "Usuario del sistema (rol Conductor)", tipo: "select", requerido: true,
          api: { endpoint: "/usuarios/", etiqueta: "username", params: { rol: "CONDUCTOR" } }, soloCrear: true,
          ayuda: "Créelo antes en «Usuarios y roles»" },
        { nombre: "licencia_numero", etiqueta: "N° licencia", requerido: true },
        { nombre: "licencia_clase", etiqueta: "Clase de licencia", defecto: "A5", requerido: true },
        { nombre: "licencia_vencimiento", etiqueta: "Vencimiento licencia", tipo: "fecha", requerido: true },
        { nombre: "sede", etiqueta: "Sede", tipo: "select", api: SEDES, requerido: true },
        { nombre: "disponibilidad", etiqueta: "Disponibilidad", tipo: "select", catalogo: "disponibilidad_conductor", defecto: "DISPONIBLE" },
      ]}
    />
  );
}

export function Clientes() {
  const { tieneRol } = useAuth();
  return (
    <PaginaCrud
      titulo="Clientes"
      descripcion="Identificación, razón social, contacto y antecedentes comerciales (RF-C01)."
      endpoint="/clientes/"
      nombreRegistro="cliente"
      puedeEscribir={tieneRol(R.ADMIN, R.CALIDAD)}
      columnas={[
        { titulo: "Razón social", render: (f) => <strong>{f.razon_social}</strong> },
        { titulo: "RUT", campo: "rut" },
        { titulo: "Giro", campo: "giro" },
        { titulo: "Contacto", render: (f) => <>{f.email}<br /><small>{f.telefono}</small></> },
        { titulo: "Ciudad", campo: "ciudad" },
        { titulo: "Acceso portal", render: (f) => f.usuario_username || "—" },
        { titulo: "Estado", render: (f) => <Insignia valor={f.activo ? "ACTIVO" : "INACTIVO"} /> },
      ]}
      filtros={[{ nombre: "search", etiqueta: "Buscar", tipo: "texto", placeholder: "Razón social, RUT…" }]}
      campos={[
        { nombre: "razon_social", etiqueta: "Razón social", requerido: true, ancho: 2 },
        { nombre: "rut", etiqueta: "RUT", requerido: true, ayuda: "Ej: 76543210-3" },
        { nombre: "giro", etiqueta: "Giro" },
        { nombre: "email", etiqueta: "Correo", tipo: "email", requerido: true },
        { nombre: "telefono", etiqueta: "Teléfono" },
        { nombre: "direccion", etiqueta: "Dirección", requerido: true },
        { nombre: "ciudad", etiqueta: "Ciudad", requerido: true },
        { nombre: "usuario", etiqueta: "Usuario del portal (rol Cliente)", tipo: "select",
          api: { endpoint: "/usuarios/", etiqueta: "username", params: { rol: "CLIENTE" } } },
        { nombre: "activo", etiqueta: "Activo", tipo: "check", defecto: true },
      ]}
    />
  );
}

export function Sedes() {
  return (
    <PaginaCrud
      titulo="Sedes"
      descripcion="Sedes operativas de la empresa."
      endpoint="/sedes/"
      nombreRegistro="sede"
      femenino
      puedeEscribir
      columnas={[
        { titulo: "Código", campo: "codigo" },
        { titulo: "Nombre", campo: "nombre" },
        { titulo: "Dirección", campo: "direccion" },
        { titulo: "Estado", render: (f) => <Insignia valor={f.activa ? "ACTIVO" : "INACTIVO"} /> },
      ]}
      campos={[
        { nombre: "codigo", etiqueta: "Código", requerido: true },
        { nombre: "nombre", etiqueta: "Nombre", requerido: true },
        { nombre: "direccion", etiqueta: "Dirección", ancho: 2 },
        { nombre: "activa", etiqueta: "Activa", tipo: "check", defecto: true },
      ]}
    />
  );
}

export function Usuarios() {
  return (
    <PaginaCrud
      titulo="Usuarios y roles"
      descripcion="Gestión de cuentas y permisos. Las cuentas no se eliminan: se desactivan para conservar la trazabilidad."
      endpoint="/usuarios/"
      nombreRegistro="usuario"
      puedeEscribir
      puedeEliminar={false}
      columnas={[
        { titulo: "Usuario", render: (f) => <strong>{f.username}</strong> },
        { titulo: "Nombre", render: (f) => `${f.first_name} ${f.last_name}` },
        { titulo: "Correo", campo: "email" },
        { titulo: "Rol", campo: "rol_nombre" },
        { titulo: "Último acceso", render: (f) => fechaHora(f.last_login) },
        { titulo: "Estado", render: (f) => <Insignia valor={f.is_active ? "ACTIVO" : "INACTIVO"} /> },
      ]}
      filtros={[
        { nombre: "search", etiqueta: "Buscar", tipo: "texto" },
        { nombre: "rol", etiqueta: "Rol", catalogo: "roles" },
      ]}
      campos={[
        { nombre: "username", etiqueta: "Usuario", requerido: true },
        { nombre: "email", etiqueta: "Correo", tipo: "email", requerido: true },
        { nombre: "first_name", etiqueta: "Nombre" },
        { nombre: "last_name", etiqueta: "Apellido" },
        { nombre: "rol", etiqueta: "Rol", tipo: "select", catalogo: "roles", requerido: true },
        { nombre: "password", etiqueta: "Contraseña", tipo: "password", ayuda: "Mínimo 10 caracteres. En edición, déjela vacía para no cambiarla." },
        { nombre: "is_active", etiqueta: "Cuenta activa", tipo: "check", defecto: true },
      ]}
    />
  );
}

export function MiCuenta() {
  const { usuario, logout } = useAuth();
  const [clave, setClave] = useState(0);
  return (
    <div>
      <Encabezado titulo="Mi cuenta" descripcion={`${usuario.nombre_completo} · ${usuario.rol_nombre} · ${usuario.email}`} />
      <div className="tarjeta" style={{ maxWidth: 520 }}>
        <h3>Cambiar contraseña</h3>
        <Formulario
          key={clave}
          campos={[
            { nombre: "password_actual", etiqueta: "Contraseña actual", tipo: "password", requerido: true, ancho: 2 },
            { nombre: "password_nueva", etiqueta: "Nueva contraseña", tipo: "password", requerido: true, ancho: 2, ayuda: "Mínimo 10 caracteres, no sólo números" },
          ]}
          textoBoton="Cambiar contraseña"
          alGuardar={async (d) => {
            const r = await api.post("/auth/cambiar-password/", d);
            setClave((k) => k + 1);
            setTimeout(logout, 1500);
            return r.mensaje;
          }}
        />
      </div>
    </div>
  );
}
