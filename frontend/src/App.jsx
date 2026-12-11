import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth/AuthContext";
import Layout from "./componentes/Layout";
import { Cargando } from "./componentes/ui";
import { INICIO, R } from "./menu";
import Login from "./paginas/Login";
import { Camiones, Clientes, Conductores, MiCuenta, Sedes, Usuarios } from "./paginas/core/Maestros";
import { Cargas, DashboardLogistica, Rutas, Viajes } from "./paginas/logistica/Logistica";
import { Alertas, DashboardMonitoreo, EstadoFlota, Lecturas, Sensores } from "./paginas/monitoreo/Monitoreo";
import SensorCamion from "./paginas/monitoreo/SensorCamion";
import { DetalleCamion, DetalleSensor } from "./paginas/monitoreo/DetalleCamion";
import PanelConductor from "./paginas/logistica/PanelConductor";
import {
  Certificados, DashboardTrazabilidad, DetalleOperacion, Lotes, Operaciones, Productos, Verificar,
} from "./paginas/trazabilidad/Trazabilidad";

const { ADMIN, OPERACIONES, CALIDAD, CONDUCTOR, CLIENTE } = R;

/** Protege una ruta: exige sesión y uno de los roles indicados. */
function Protegida({ roles, children }) {
  const { usuario } = useAuth();
  if (roles && !roles.includes(usuario.rol)) {
    return <div className="tarjeta error-general">No tiene permisos para ver esta sección con su rol ({usuario.rol_nombre}).</div>;
  }
  return children;
}

export default function App() {
  const { usuario, cargando } = useAuth();
  if (cargando) return <Cargando texto="Cargando sesión…" />;

  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/verificar" element={<Verificar />} />
      <Route path="/verificar/:codigo" element={<Verificar />} />
      {!usuario ? (
        <Route path="*" element={<Navigate to="/login" replace />} />
      ) : (
        <Route element={<Layout />}>
          <Route index element={<Navigate to={INICIO[usuario.rol]} replace />} />
          <Route path="mi-cuenta" element={<MiCuenta />} />
          <Route path="mi-panel" element={<Protegida roles={[CONDUCTOR]}><PanelConductor /></Protegida>} />
          {/* Anexo A */}
          <Route path="logistica" element={<Protegida roles={[ADMIN, OPERACIONES]}><DashboardLogistica /></Protegida>} />
          <Route path="logistica/viajes" element={<Protegida roles={[ADMIN, OPERACIONES, CONDUCTOR]}><Viajes /></Protegida>} />
          <Route path="logistica/cargas" element={<Protegida roles={[ADMIN, OPERACIONES]}><Cargas /></Protegida>} />
          <Route path="logistica/rutas" element={<Protegida roles={[ADMIN, OPERACIONES]}><Rutas /></Protegida>} />
          {/* Anexo B */}
          <Route path="monitoreo" element={<Protegida roles={[ADMIN, OPERACIONES]}><DashboardMonitoreo /></Protegida>} />
          <Route path="monitoreo/flota" element={<Protegida roles={[ADMIN, OPERACIONES, CONDUCTOR]}><EstadoFlota /></Protegida>} />
          <Route path="monitoreo/sensor" element={<Protegida roles={[OPERACIONES, CONDUCTOR]}><SensorCamion /></Protegida>} />
          <Route path="monitoreo/lecturas" element={<Protegida roles={[ADMIN, OPERACIONES, CONDUCTOR]}><Lecturas /></Protegida>} />
          <Route path="monitoreo/alertas" element={<Protegida roles={[ADMIN, OPERACIONES, CONDUCTOR]}><Alertas /></Protegida>} />
          <Route path="monitoreo/camiones/:id" element={<Protegida roles={[ADMIN, OPERACIONES, CONDUCTOR]}><DetalleCamion /></Protegida>} />
          <Route path="monitoreo/sensores/:id" element={<Protegida roles={[ADMIN, OPERACIONES]}><DetalleSensor /></Protegida>} />
          <Route path="monitoreo/sensores" element={<Protegida roles={[ADMIN, OPERACIONES]}><Sensores /></Protegida>} />
          {/* Anexo C */}
          <Route path="trazabilidad" element={<Protegida roles={[ADMIN, CALIDAD, CLIENTE]}><DashboardTrazabilidad /></Protegida>} />
          <Route path="trazabilidad/operaciones" element={<Protegida roles={[ADMIN, CALIDAD, CLIENTE]}><Operaciones /></Protegida>} />
          <Route path="trazabilidad/operaciones/:id" element={<Protegida roles={[ADMIN, CALIDAD, CLIENTE]}><DetalleOperacion /></Protegida>} />
          <Route path="trazabilidad/lotes" element={<Protegida roles={[ADMIN, CALIDAD, CLIENTE]}><Lotes /></Protegida>} />
          <Route path="trazabilidad/productos" element={<Protegida roles={[ADMIN, CALIDAD]}><Productos /></Protegida>} />
          <Route path="trazabilidad/certificados" element={<Protegida roles={[ADMIN, CALIDAD, CLIENTE]}><Certificados /></Protegida>} />
          {/* Registros maestros */}
          <Route path="maestros/camiones" element={<Protegida roles={[ADMIN, OPERACIONES]}><Camiones /></Protegida>} />
          <Route path="maestros/conductores" element={<Protegida roles={[ADMIN, OPERACIONES]}><Conductores /></Protegida>} />
          <Route path="maestros/clientes" element={<Protegida roles={[ADMIN, CALIDAD]}><Clientes /></Protegida>} />
          <Route path="maestros/sedes" element={<Protegida roles={[ADMIN]}><Sedes /></Protegida>} />
          <Route path="maestros/usuarios" element={<Protegida roles={[ADMIN]}><Usuarios /></Protegida>} />
          <Route path="*" element={<div className="tarjeta">Página no encontrada.</div>} />
        </Route>
      )}
    </Routes>
  );
}
