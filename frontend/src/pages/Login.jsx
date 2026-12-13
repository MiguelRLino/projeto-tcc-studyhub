import { useEffect, useState } from "react";
import { Link, useNavigate, useLocation } from "react-router-dom";
import { Lock, Mail } from "lucide-react";
import AuthShell from "../components/AuthShell";
import AuthInput from "../components/AuthInput";
import BotaoGoogle from "../components/BotaoGoogle";
import { api, extrairMensagemErro } from "../services/api";
import {
  destinoPosLogin,
  salvarSessao,
  TIPO_ALUNO,
  TIPO_RESPONSAVEL,
} from "../services/authService";

export default function Login() {
  const navigate = useNavigate();
  const location = useLocation();
  const from = location.state?.from || "/dashboard";

  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [lembrar, setLembrar] = useState(false);
  const [erro, setErro] = useState("");
  const [carregando, setCarregando] = useState(false);

  useEffect(() => {
    const salvo = localStorage.getItem("studyhub_lembrar_email");
    if (salvo) {
      setEmail(salvo);
      setLembrar(true);
    }
  }, []);

  async function handleSubmit(e) {
    e.preventDefault();
    setErro("");
    setCarregando(true);
    try {
      const { data } = await api.post("/api/alunos/login/", { email, senha });
      const tipo = data.tipo || TIPO_ALUNO;
      const usuario = data.usuario || data.aluno;
      salvarSessao(data.access, usuario, tipo);
      if (lembrar) {
        localStorage.setItem("studyhub_lembrar_email", email.trim());
      } else {
        localStorage.removeItem("studyhub_lembrar_email");
      }
      navigate(destinoPosLogin(tipo, from), { replace: true });
    } catch (err) {
      setErro(extrairMensagemErro(err));
    } finally {
      setCarregando(false);
    }
  }

  async function enviarCredentialGoogle(credential) {
    if (!credential) return;
    setErro("");
    setCarregando(true);
    try {
      const { data } = await api.post("/api/alunos/login/google/", { credential });
      const tipo = data.tipo || TIPO_ALUNO;
      const usuario = data.usuario || data.aluno;
      salvarSessao(data.access, usuario, tipo);
      navigate(destinoPosLogin(tipo, from), { replace: true });
    } catch (err) {
      setErro(extrairMensagemErro(err));
    } finally {
      setCarregando(false);
    }
  }

  return (
    <AuthShell
      title="Bem-vindo ao StudyHub"
      subtitle="Organize seus estudos de forma inteligente"
    >
      <form onSubmit={handleSubmit} noValidate>
        <AuthInput
          id="email"
          label="Email"
          type="email"
          icon={Mail}
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="seu@email.com"
          required
        />
        <AuthInput
          id="senha"
          label="Senha"
          type="password"
          icon={Lock}
          autoComplete="current-password"
          value={senha}
          onChange={(e) => setSenha(e.target.value)}
          placeholder="••••••••"
          required
        />

        <div className="auth-row-between">
          <label className="auth-check">
            <input
              type="checkbox"
              checked={lembrar}
              onChange={(e) => setLembrar(e.target.checked)}
            />
            Lembrar de mim
          </label>
          <Link to="/esqueci-senha" className="auth-link">
            Esqueceu a senha?
          </Link>
        </div>

        <button type="submit" className="auth-submit" disabled={carregando}>
          {carregando ? "Entrando…" : "Entrar"}
        </button>
      </form>

      {erro ? (
        <p className="auth-error" role="alert">
          {erro}
        </p>
      ) : null}

      <BotaoGoogle
        dica="Entre com sua conta Google (opcional)"
        carregando={carregando}
        onCredential={enviarCredentialGoogle}
        onErro={setErro}
      />

      <div className="auth-card-footer">
        Não tem uma conta?{" "}
        <Link to="/cadastro" className="auth-link">
          Criar conta
        </Link>
      </div>
    </AuthShell>
  );
}
