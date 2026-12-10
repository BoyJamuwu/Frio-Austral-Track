import { useEffect } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { MENU } from "../menu";
import { pendientesDe, sincronizarPendientes } from "../utils/colaOffline";
import { useAvisos } from "./ui";

/** Envía las lecturas guardadas sin conexión cuando vuelve internet (y al abrir la aplicación). */
function useSincronizacionAutomatica(usuarioId) {
  const avisar = useAvisos();
  useEffect(() => {
    async function sincronizar() {
      if (!navigator.onLine || pendientesDe(usuarioId).length === 0) return;
      const r = await sincronizarPendientes(usuarioId);
      if (r.enviadas) avisar(`Se sincronizaron ${r.enviadas} lectura(s) guardadas sin conexión.${r.alertas ? ` Se generaron ${r.alertas} alerta(s) crítica(s).` : ""}`, r.alertas ? "alerta" : "exito");
      if (r.rechazadas.length) avisar(`${r.rechazadas.length} lectura(s) guardadas fueron rechazadas por la API. Revíselas en «Sensor del camión».`, "error");
    }
    sincronizar();
    window.addEventListener("online", sincronizar);
    return () => window.removeEventListener("online", sincronizar);
  }, [avisar, usuarioId]);
}

export default function Layout() {
  const { usuario, logout } = useAuth();
  const navegar = useNavigate();
  const avisar = useAvisos();
  useSincronizacionAutomatica(usuario.id);
  const secciones = MENU.map((s) => ({ ...s, items: s.items.filter((i) => i.roles.includes(usuario.rol)) })).filter((s) => s.items.length);

  return (
    <div className="app">
      <aside className="lateral">
        <div className="marca">
          <img src="/favicon.svg" alt="" width="30" height="30" />
          <div>
            <strong>Frío-Austral</strong>
            <span>Track</span>
          </div>
        </div>
        <nav>
          {secciones.map((s) => (
            <div key={s.titulo} className="menu-seccion">
              <span className="menu-titulo">{s.titulo}</span>
              {s.items.map((i) => (
                <NavLink key={i.ruta} to={i.ruta} end className={({ isActive }) => `menu-item ${isActive ? "activo" : ""}`}>
                  {i.texto}
                </NavLink>
              ))}
            </div>
          ))}
        </nav>
        <div className="usuario-caja">
          <div className="usuario-nombre">{usuario.nombre_completo}</div>
          <div className="usuario-rol">{usuario.rol_nombre}</div>
          <div className="usuario-botones">
            <NavLink to="/mi-cuenta" className="enlace-claro">Mi cuenta</NavLink>
            <button
              className="enlace-claro"
              onClick={async () => {
                const pendientes = pendientesDe(usuario.id).length;
                if (pendientes) avisar(`Quedan ${pendientes} lectura(s) sin sincronizar en este teléfono. Se enviarán cuando vuelva a iniciar sesión con su cuenta.`, "alerta");
                await logout();
                navegar("/login", { replace: true });
              }}
            >
              Cerrar sesión
            </button>
          </div>
        </div>
      </aside>
      <main className="contenido">
        <Outlet />
      </main>
    </div>
  );
}
