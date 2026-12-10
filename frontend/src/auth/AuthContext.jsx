import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, renovarToken, sesion } from "../api/cliente";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [usuario, setUsuario] = useState(null);
  const [cargando, setCargando] = useState(true);
  const [aviso, setAviso] = useState("");

  // Al recargar la página se recupera la sesión con el refresh token (si existe).
  useEffect(() => {
    let activo = true;
    (async () => {
      if (sesion.refresh()) {
        try {
          await renovarToken();
          const perfil = await api.get("/auth/me/");
          if (activo) setUsuario(perfil);
        } catch {
          sesion.limpiar();
        }
      }
      if (activo) setCargando(false);
    })();
    const quitar = sesion.alExpirar(() => {
      setUsuario(null);
      setAviso("Su sesión expiró. Inicie sesión nuevamente.");
    });
    return () => {
      activo = false;
      quitar();
    };
  }, []);

  const login = useCallback(async (username, password) => {
    const datos = await api.post("/auth/login/", { username, password });
    sesion.guardar(datos);
    setAviso("");
    setUsuario(datos.usuario);
    return datos.usuario;
  }, []);

  const logout = useCallback(async () => {
    const refresh = sesion.refresh();
    try {
      if (refresh) await api.post("/auth/logout/", { refresh }); // el backend invalida el refresh token
    } catch {
      /* aunque falle, se limpia la sesión local */
    }
    sesion.limpiar();
    setUsuario(null);
  }, []);

  const tieneRol = useCallback((...roles) => Boolean(usuario && roles.includes(usuario.rol)), [usuario]);

  return (
    <AuthContext.Provider value={{ usuario, cargando, login, logout, tieneRol, aviso }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
