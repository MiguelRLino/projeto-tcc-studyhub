import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Crown, CreditCard } from "lucide-react";
import { extrairMensagemErro } from "../../services/api";
import {
  cancelarAssinatura,
  criarCheckoutPlus,
  listarPagamentos,
} from "../../services/assinaturaService";
import useAssinatura from "../../hooks/useAssinatura";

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

  return (
    <section className="shell-perfil-card shell-assinatura-card">
      <div className="shell-perfil-card-head">
        <div className="shell-perfil-icon" aria-hidden>
          <Crown size={20} />
        </div>
        <div>
          <h2>Minha Assinatura</h2>
          <p>Gerencie seu plano StudyHub</p>
        </div>
      </div>

      {carregando ? (
        <p className="shell-muted">Carregando…</p>
      ) : (
        <>
          <dl className="shell-perfil-dl">
            <div>
              <dt>Plano atual</dt>
              <dd>{temPlus ? "StudyHub Plus" : "StudyHub Free"}</dd>
            </div>
            <div>
              <dt>Valor</dt>
              <dd>{temPlus ? "R$ 29,90/mês" : "Grátis"}</dd>
            </div>
            <div>
              <dt>Status</dt>
              <dd>{assinatura.status}</dd>
            </div>
            {temPlus ? (
              <div>
                <dt>Próxima renovação / acesso até</dt>
                <dd>
                  {formatarData(
                    assinatura.proxima_renovacao || assinatura.periodo_fim
                  )}
                </dd>
              </div>
            ) : null}
          </dl>

          <div className="shell-perfil-actions" style={{ gap: "0.5rem" }}>
            {!temPlus ? (
              <button
                type="button"
                className="shell-btn-primary"
                onClick={handleAssinar}
                disabled={busy}
              >
                Assinar StudyHub Plus
              </button>
            ) : (
              <>
                <button
                  type="button"
                  className="shell-btn-secondary"
                  onClick={() => navigate("/planos")}
                >
                  Gerenciar assinatura
                </button>
                <button
                  type="button"
                  className="shell-btn-danger-outline"
                  onClick={handleCancelar}
                  disabled={busy}
                >
                  Cancelar assinatura
                </button>
              </>
            )}
          </div>

          {pagamentos.length > 0 ? (
            <div style={{ marginTop: "1rem" }}>
              <h3 style={{ fontSize: "0.95rem", marginBottom: "0.5rem" }}>
                <CreditCard size={14} style={{ marginRight: 6 }} />
                Histórico de pagamentos
              </h3>
              <ul style={{ margin: 0, paddingLeft: "1.1rem" }}>
                {pagamentos.slice(0, 8).map((p) => (
                  <li key={p.id_pagamento} style={{ marginBottom: "0.35rem" }}>
                    {formatarValor(p.valor_centavos)} · {p.status} ·{" "}
                    {formatarData(p.data_confirmacao || p.data_cobranca)}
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
