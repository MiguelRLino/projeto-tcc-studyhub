import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { GoogleLogin } from "@react-oauth/google";
import { Lock, Mail, User } from "lucide-react";
import AuthShell from "../components/AuthShell";
import AuthInput from "../components/AuthInput";
import { api, extrairMensagemErro } from "../services/api";
import { salvarSessao, TIPO_ALUNO } from "../services/authService";

const googleClientId = import.meta.env.VITE_GOOGLE_CLIENT_ID || "";

export default function Cadastro() {
  const navigate = useNavigate();
  const [nome, setNome] = useState("");
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [erro, setErro] = useState("");
  const [carregando, setCarregando] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setErro("");
    setCarregando(true);
    try {
      const { data } = await api.post("/api/alunos/cadastro/", {
        nome,
        email,
        senha,
      });
      salvarSessao(data.access, data.usuario || data.aluno, data.tipo || TIPO_ALUNO);
      navigate("/dashboard", { replace: true });
    } catch (err) {
      setErro(extrairMensagemErro(err));
    } finally {
      setCarregando(false);
    }
  }

  // O endpoint de login com Google cria a conta quando o e-mail ainda não existe.
  async function enviarCredentialGoogle(credential) {
    if (!credential) return;
    setErro("");
    setCarregando(true);
    try {
      const { data } = await api.post("/api/alunos/login/google/", { credential });
      salvarSessao(data.access, data.usuario || data.aluno, data.tipo || TIPO_ALUNO);
      navigate("/dashboard", { replace: true });
    } catch (err) {
      setErro(extrairMensagemErro(err));
    } finally {
      setCarregando(false);
    }
  }

  return (
    <AuthShell
      title="Crie sua conta no StudyHub"
      subtitle="Preencha os dados abaixo para começar a organizar seus estudos"
    >
      <form onSubmit={handleSubmit} noValidate>
        <AuthInput
          id="nome"
          label="Nome completo"
          type="text"
          icon={User}
          autoComplete="name"
          value={nome}
          onChange={(e) => setNome(e.target.value)}
          placeholder="Seu nome"
          required
          maxLength={100}
        />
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
          maxLength={150}
        />
        <AuthInput
          id="senha"
          label="Senha"
          type="password"
          icon={Lock}
          autoComplete="new-password"
          value={senha}
          onChange={(e) => setSenha(e.target.value)}
          placeholder="Mínimo 8 caracteres"
          required
          minLength={8}
        />

        {erro ? (
          <p className="auth-error" role="alert">
            {erro}
          </p>
        ) : null}

        <button type="submit" className="auth-submit" disabled={carregando}>
          {carregando ? "Criando conta…" : "Criar conta"}
        </button>
      </form>

      {googleClientId ? (
        <>
          <div className="auth-divider" role="separator">
            <span>ou</span>
          </div>
          <p className="auth-google-hint">Cadastre-se com sua conta Google (opcional)</p>
          <div className={`auth-google-wrap${carregando ? " auth-google-wrap--busy" : ""}`}>
            <GoogleLogin
              onSuccess={(res) => enviarCredentialGoogle(res.credential)}
              onError={() => setErro("Não foi possível usar o Google. Tente de novo.")}
              theme="filled_black"
              size="large"
              text="continue_with"
              shape="pill"
              width={340}
              locale="pt-BR"
            />
          </div>
        </>
      ) : (
        <p className="auth-google-missing">
          Para habilitar o botão Google, defina <code>VITE_GOOGLE_CLIENT_ID</code> no{" "}
          <code>.env</code> do frontend.
        </p>
      )}

      <div className="auth-card-footer">
        Já tem uma conta?{" "}
        <Link to="/login" className="auth-link">
          Entrar
        </Link>
      </div>
    </AuthShell>
  );
}
