import axios from "axios";
import { limparSessao } from "./authService";

const baseURL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

export const api = axios.create({
  baseURL,
  headers: {
    "Content-Type": "application/json",
  },
});

/** Rotas públicas: não enviar JWT velho (senão o backend pode falhar antes da view). */
function requisicaoPublicaSemAuth(config) {
  const url = `${config.baseURL || ""}${config.url || ""}`;
  return (
    url.includes("/api/alunos/login/google/") ||
    url.includes("/api/alunos/login/") ||
    url.includes("/api/alunos/cadastro/") ||
    url.includes("/api/alunos/recuperar-senha/") ||
    url.includes("/api/responsaveis/convites/validar/") ||
    url.includes("/api/responsaveis/login/") ||
    url.includes("/api/planos/") ||
    url.includes("/api/pagamentos/webhooks/")
  );
}

api.interceptors.request.use((config) => {
  if (requisicaoPublicaSemAuth(config)) {
    delete config.headers.Authorization;
    return config;
  }
  const token = localStorage.getItem("access_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

/**
 * Sessão expirada ou token invalidado (ex.: senha trocada em outro dispositivo):
 * o backend responde 401 → limpa a sessão local e volta para o login.
 */
api.interceptors.response.use(
  (response) => response,
  (error) => {
    const config = error.config || {};
    const enviouToken = Boolean(config.headers?.Authorization);
    if (
      error.response?.status === 401 &&
      enviouToken &&
      !requisicaoPublicaSemAuth(config)
    ) {
      limparSessao();
      if (window.location.pathname !== "/login") {
        window.location.assign("/login");
      }
    }
    return Promise.reject(error);
  },
);

/**
 * Extrai mensagem legível de erro do backend (DRF / nosso handler).
 */
export function extrairMensagemErro(error) {
  const data = error.response?.data;
  if (!data) return error.message || "Erro de conexão. Tente novamente.";
  if (typeof data.erro === "string") return data.erro;
  // Erros com código (ex.: PLAN_UPGRADE_REQUIRED) já trazem a frase pronta.
  if (data.erros?.code && typeof data.erros.message === "string") {
    return data.erros.message;
  }
  if (data.erros) {
    const partes = [];
    for (const [campo, msgs] of Object.entries(data.erros)) {
      if (Array.isArray(msgs)) partes.push(`${campo}: ${msgs.join(" ")}`);
      else partes.push(`${campo}: ${msgs}`);
    }
    return partes.join(" ") || "Dados inválidos.";
  }
  if (typeof data.detail === "string") return data.detail;
  return "Não foi possível concluir a operação.";
}
