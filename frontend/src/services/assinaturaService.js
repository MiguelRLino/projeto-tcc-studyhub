import { api } from "./api";

/** Mude para true quando a cobrança do Plus estiver testada e liberada. */
export const PAGAMENTO_DISPONIVEL = false;

export function listarPlanos() {
  return api.get("/api/planos/");
}

export function obterMinhaAssinatura() {
  return api.get("/api/assinatura/minha/");
}

export function criarCheckoutPlus() {
  return api.post("/api/assinatura/checkout/");
}

export function cancelarAssinatura() {
  return api.post("/api/assinatura/cancelar/");
}

export function sincronizarAssinatura() {
  return api.post("/api/assinatura/sincronizar/");
}

export function listarPagamentos() {
  return api.get("/api/assinatura/pagamentos/");
}
