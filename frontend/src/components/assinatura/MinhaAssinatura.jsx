import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Crown, CreditCard, Sparkles } from "lucide-react";
import { extrairMensagemErro } from "../../services/api";
import {
  PAGAMENTO_DISPONIVEL,
  cancelarAssinatura,
  criarCheckoutPlus,
  listarPagamentos,
  sincronizarAssinatura,
} from "../../services/assinaturaService";
import useAssinatura from "../../hooks/useAssinatura";
import "../../styles/planos.css";

const STATUS_ASSINATURA = {
  FREE: { label: "Gratuito", tom: "neutro" },
  PENDING: { label: "Pagamento pendente", tom: "aviso" },
  ACTIVE: { label: "Ativo", tom: "ok" },
  PAST_DUE: { label: "Pagamento em atraso", tom: "alerta" },
  CANCELED: { label: "Cancelado", tom: "neutro" },
  EXPIRED: { label: "Expirado", tom: "neutro" },
};

const STATUS_PAGAMENTO = {
  PENDING: "Pendente",
  PAID: "Pago",
  FAILED: "Falhou",
  REFUNDED: "Reembolsado",
  DISPUTED: "Em disputa",
};

function formatarData(iso) {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleDateString("pt-BR");
  } catch {
    return "—";
  }
}

function formatarValor(centavos) {
  return (Number(centavos || 0) / 100).toLocaleString("pt-BR", {
    style: "currency",
    currency: "BRL",
  });
}

function rotuloStatus(codigo) {
  return STATUS_ASSINATURA[codigo] || { label: codigo || "—", tom: "neutro" };
}

export default function MinhaAssinatura({ onMensagem }) {
  const navigate = useNavigate();
  const { assinatura, temPlus, atualizar, carregando } = useAssinatura();
  const [pagamentos, setPagamentos] = useState([]);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let ativo = true;
    listarPagamentos()
      .then(({ data }) => {
        if (ativo) setPagamentos(data.itens || []);
      })
      .catch(() => {
        if (ativo) setPagamentos([]);
      });
    return () => {
      ativo = false;
    };
  }, [assinatura.status, assinatura.tem_plus]);

  async function handleAssinar() {
    setBusy(true);
    try {
      const { data } = await criarCheckoutPlus();
      if (data?.url) window.location.href = data.url;
      else onMensagem?.("Checkout sem URL.", true);
    } catch (e) {
      onMensagem?.(extrairMensagemErro(e), true);
    } finally {
      setBusy(false);
    }
  }

  async function handleConfirmarPagamento() {
    setBusy(true);
    try {
      const { data } = await sincronizarAssinatura();
      onMensagem?.(data?.mensagem || "Status atualizado.", false);
      await atualizar();
    } catch (e) {
      onMensagem?.(extrairMensagemErro(e), true);
    } finally {
      setBusy(false);
    }
  }

  async function handleCancelar() {
    if (
      !window.confirm(
        "Cancelar o StudyHub Plus? A AbacatePay encerra cobranças futuras. Se ainda houver período pago, o acesso permanece até a data indicada."
      )
    ) {
      return;
    }
    setBusy(true);
    try {
      const { data } = await cancelarAssinatura();
      onMensagem?.(data.mensagem || "Assinatura cancelada.", false);
      await atualizar();
    } catch (e) {
      onMensagem?.(extrairMensagemErro(e), true);
    } finally {
      setBusy(false);
    }
  }

  // Plus liberado pela administração, sem pagamento envolvido
  const cortesia =
    temPlus && assinatura.concessao_admin && assinatura.status !== "ACTIVE";
  const statusInfo = cortesia
    ? { label: "Cortesia", tom: "ok" }
    : rotuloStatus(assinatura.status);
  const nomePlano = temPlus ? "StudyHub Plus" : "StudyHub Free";
  let valorPlano = "Grátis";
  if (cortesia) valorPlano = "Sem cobrança";
  else if (temPlus) valorPlano = "R$ 29,90/mês";

  return (
    <section className="shell-perfil-card sh-assinatura">
      <div className="sh-assinatura-head">
        <div className="sh-assinatura-icon" aria-hidden>
          <Crown size={22} />
        </div>
        <div className="sh-assinatura-titles">
          <h2>Minha Assinatura</h2>
          <p>Gerencie seu plano StudyHub</p>
        </div>
        <span className={`sh-assinatura-badge sh-assinatura-badge--${statusInfo.tom}`}>
          {statusInfo.label}
        </span>
      </div>

      {carregando ? (
        <p className="shell-muted">Carregando…</p>
      ) : (
        <>
          <div className="sh-assinatura-grid">
            <div className="sh-assinatura-item">
              <span className="sh-assinatura-label">Plano atual</span>
              <strong className="sh-assinatura-value">
                {nomePlano}
                {temPlus ? (
                  <Sparkles size={14} className="sh-assinatura-spark" aria-hidden />
                ) : null}
              </strong>
            </div>
            <div className="sh-assinatura-item">
              <span className="sh-assinatura-label">Valor</span>
              <strong className="sh-assinatura-value">{valorPlano}</strong>
            </div>
            <div className="sh-assinatura-item">
              <span className="sh-assinatura-label">Status</span>
              <strong className="sh-assinatura-value">{statusInfo.label}</strong>
            </div>
            {(temPlus && !cortesia) || assinatura.periodo_fim ? (
              <div className="sh-assinatura-item">
                <span className="sh-assinatura-label">
                  {temPlus && assinatura.status === "ACTIVE"
                    ? "Próxima renovação"
                    : "Acesso até"}
                </span>
                <strong className="sh-assinatura-value">
                  {formatarData(
                    assinatura.proxima_renovacao || assinatura.periodo_fim
                  )}
                </strong>
              </div>
            ) : null}
          </div>

          {assinatura.status === "PENDING" ? (
            <p className="sh-assinatura-hint">
              Detectamos um checkout em andamento. Se você já concluiu o
              pagamento na AbacatePay, clique em{" "}
              <strong>Confirmar pagamento</strong> abaixo (em localhost o
              webhook não chega automaticamente).
            </p>
          ) : null}

          <div className="sh-assinatura-actions">
            {!temPlus ? (
              <>
                {assinatura.status === "PENDING" ? (
                  <button
                    type="button"
                    className="shell-btn-primary sh-assinatura-cta"
                    onClick={handleConfirmarPagamento}
                    disabled={busy}
                  >
                    {busy ? "Confirmando…" : "Confirmar pagamento"}
                  </button>
                ) : null}
                <button
                  type="button"
                  className={
                    assinatura.status === "PENDING"
                      ? "shell-btn-secondary"
                      : "shell-btn-primary sh-assinatura-cta"
                  }
                  onClick={handleAssinar}
                  disabled={busy || !PAGAMENTO_DISPONIVEL}
                >
                  <Crown size={16} aria-hidden />
                  {!PAGAMENTO_DISPONIVEL
                    ? "StudyHub Plus em breve"
                    : busy && assinatura.status !== "PENDING"
                      ? "Abrindo checkout…"
                      : assinatura.status === "PENDING"
                        ? "Gerar novo checkout"
                        : "Assinar StudyHub Plus"}
                </button>
              </>
            ) : (
              <>
                <button
                  type="button"
                  className="shell-btn-secondary"
                  onClick={() => navigate("/planos")}
                >
                  Gerenciar assinatura
                </button>
                {!cortesia ? (
                  <button
                    type="button"
                    className="shell-btn-danger-outline"
                    onClick={handleCancelar}
                    disabled={busy}
                  >
                    Cancelar assinatura
                  </button>
                ) : null}
              </>
            )}
            {!temPlus ? (
              <button
                type="button"
                className="sh-assinatura-link"
                onClick={() => navigate("/planos")}
              >
                Comparar planos
              </button>
            ) : null}
          </div>

          {pagamentos.length > 0 ? (
            <div className="sh-assinatura-pagamentos">
              <h3>
                <CreditCard size={15} aria-hidden />
                Histórico de pagamentos
              </h3>
              <ul>
                {pagamentos.slice(0, 8).map((p) => (
                  <li key={p.id_pagamento}>
                    <span className="sh-assinatura-pag-valor">
                      {formatarValor(p.valor_centavos)}
                    </span>
                    <span
                      className={`sh-assinatura-pag-status sh-assinatura-pag-status--${(
                        p.status || ""
                      ).toLowerCase()}`}
                    >
                      {STATUS_PAGAMENTO[p.status] || p.status}
                    </span>
                    <span className="sh-assinatura-pag-data">
                      {formatarData(p.data_confirmacao || p.data_cobranca)}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </>
      )}
    </section>
  );
}
