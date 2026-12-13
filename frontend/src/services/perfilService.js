import { api } from "./api";
import { atualizarToken } from "./authService";

export function obterPerfil() {
  return api.get("/api/alunos/me/");
}

export function atualizarPerfil(payload) {
  return api.patch("/api/alunos/me/", payload);
}

export async function alterarSenha(payload) {
  const resposta = await api.post("/api/alunos/me/senha/", payload);
  // Trocar a senha invalida os tokens antigos; o backend devolve um novo.
  if (resposta.data?.access) atualizarToken(resposta.data.access);
  return resposta;
}

export function excluirConta() {
  return api.delete("/api/alunos/me/");
}
