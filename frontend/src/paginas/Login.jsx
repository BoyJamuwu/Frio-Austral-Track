import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { INICIO } from "../menu";

export default function Login() {
  const { usuario, login, aviso } = useAuth();
  const [datos, setDatos] = useState({ username: "", password: "" });
  const [error, setError] = useState("");
  const [ocupado, setOcupado] = useState(false);
  const navegar = useNavigate();

  if (usuario) return <Navigate to={INICIO[usuario.rol] || "/"} replace />;

  async function enviar(e) {
    e.preventDefault();
    if (!datos.username.trim() || !datos.password) {
      setError("Ingrese usuario y contraseña.");
      return;
    }
    setOcupado(true);
    setError("");
    try {
      const u = await login(datos.username.trim(), datos.password);
      navegar(INICIO[u.rol] || "/", { replace: true });
    } catch (err) {
      setError(err.estado === 429 ? "Demasiados intentos. Espere un minuto e intente nuevamente." : err.message);
    } finally {
      setOcupado(false);
    }
  }

  return (
    <div className="login-fondo">
      <form className="login-caja" onSubmit={enviar}>
        <div className="login-marca">
          <img src="/favicon.svg" alt="" width="44" height="44" />
          <div>
            <h1>Frío-Austral Track</h1>
            <p>Logística, monitoreo térmico y trazabilidad de la cadena de frío</p>
          </div>
        </div>
        {aviso && <div className="error-general">{aviso}</div>}
        <label className="campo">
          <span className="campo-etiqueta">Usuario</span>
          <input autoFocus autoComplete="username" value={datos.username} onChange={(e) => setDatos({ ...datos, username: e.target.value })} />
        </label>
        <label className="campo">
          <span className="campo-etiqueta">Contraseña</span>
          <input type="password" autoComplete="current-password" value={datos.password} onChange={(e) => setDatos({ ...datos, password: e.target.value })} />
        </label>
        {error && <div className="error-general">{error}</div>}
        <button className="btn btn-primario btn-bloque" disabled={ocupado}>{ocupado ? "Ingresando…" : "Iniciar sesión"}</button>
        <Link className="enlace" to="/verificar">Verificar un certificado de cadena de frío</Link>
      </form>
    </div>
  );
}
