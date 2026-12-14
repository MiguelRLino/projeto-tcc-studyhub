import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  BookMarked,
  Check,
  Crown,
  Lock,
  MessageCircle,
  Sparkles,
  Users,
} from "lucide-react";
import { extrairMensagemErro } from "../services/api";
import {
  PAGAMENTO_DISPONIVEL,
  criarCheckoutPlus,
  sincronizarAssinatura,
} from "../services/assinaturaService";
import useAssinatura from "../hooks/useAssinatura";
import "../styles/planos.css";

const BENEFICIOS_FREE = [
  "Dashboard e organização",
  "Disciplinas e tarefas",
  "Sessões de estudo",
  "Calendário e relatórios",
];

const BENEFICIOS_PLUS = [
  "Tudo do Free",
  "Caderno Digital completo",
  "Assistente IA para estudos",
  "Notificações via Telegram",
  "Controle dos Pais / Responsáveis",
];

export default function PlanosPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const { assinatura, atualizar, temPlus, carregando } = useAssinatura();
  const [erro, setErro] = useState("");
  const [sucesso, setSucesso] = useState("");
  const [assinando, setAssinando] = useState(false);

  useEffect(() => {
    if (params.get("checkout") !== "sucesso") return undefined;
    let cancelado = false;
    async function confirmar() {
      setSucesso("Confirmando pagamento na AbacatePay…");
      try {
        const { data } = await sincronizarAssinatura();
        if (cancelado) return;
        await atualizar();
        setSucesso(
          data?.mensagem ||
            "Pagamento confirmado! StudyHub Plus liberado."
        );
      } catch (e) {
        if (cancelado) return;
        setErro(extrairMensagemErro(e));
        setSucesso("");
        await atualizar();
      }
    }
    confirmar();
    return () => {
      cancelado = true;
    };
  }, [params, atualizar]);

  async function handleAssinar() {
    setErro("");
    setAssinando(true);
    try {
      const { data } = await criarCheckoutPlus();
      if (data?.url) {
        window.location.href = data.url;
        return;
      }
      setErro("Checkout sem URL de pagamento.");
    } catch (e) {
      setErro(extrairMensagemErro(e));
    } finally {
      setAssinando(false);
    }
  }

  async function handleAtualizarStatus() {
    setErro("");
    setSucesso("");
    try {
      const { data } = await sincronizarAssinatura();
      await atualizar();
      setSucesso(data?.mensagem || "Status atualizado.");
    } catch (e) {
      setErro(extrairMensagemErro(e));
    }
  }

  return (
    <div className="planos-page">
      <header className="planos-hero">
        <p className="planos-eyebrow">StudyHub</p>
        <h1>Escolha o plano ideal para seus estudos</h1>
        <p>
          Comece no Free. Evolua para o Plus e desbloqueie Caderno, IA, Telegram
          e acompanhamento familiar.
        </p>
      </header>

      {erro ? <p className="planos-alert planos-alert-erro">{erro}</p> : null}
      {sucesso ? (
        <p className="planos-alert planos-alert-ok">{sucesso}</p>
      ) : null}

      <div className="planos-grid">
        <article className="planos-card">
          <h2>StudyHub Free</h2>
          <p className="planos-preco">
            Grátis
            <span>/para sempre</span>
          </p>
          <ul>
            {BENEFICIOS_FREE.map((b) => (
              <li key={b}>
                <Check size={16} /> {b}
              </li>
            ))}
          </ul>
          <button type="button" className="planos-btn planos-btn-ghost" disabled>
            {!carregando && !temPlus ? "Plano atual" : "Incluído"}
          </button>
        </article>

        <article className="planos-card planos-card-plus">
          <div className="planos-card-head">
            <h2>StudyHub Plus</h2>
            <span className="planos-badge">
              <Crown size={14} /> Recomendado
            </span>
          </div>
          <p className="planos-preco">
            R$ 29,90
            <span>/mês</span>
          </p>
          <ul>
            {BENEFICIOS_PLUS.map((b) => (
              <li key={b}>
                <Check size={16} /> {b}
              </li>
            ))}
          </ul>
          <div className="planos-plus-icons" aria-hidden>
            <BookMarked size={18} />
            <Sparkles size={18} />
            <MessageCircle size={18} />
            <Users size={18} />
          </div>
          {temPlus ? (
            <button
              type="button"
              className="planos-btn planos-btn-ghost"
              disabled
            >
              Seu plano atual
            </button>
          ) : (
            <button
              type="button"
              className="planos-btn planos-btn-primary"
              onClick={handleAssinar}
              disabled={assinando || !PAGAMENTO_DISPONIVEL}
            >
              {!PAGAMENTO_DISPONIVEL
                ? "Em breve"
                : assinando
                  ? "Redirecionando…"
                  : "Assinar Plus"}
            </button>
          )}
          {!temPlus && PAGAMENTO_DISPONIVEL ? (
            <button
              type="button"
              className="planos-linkish"
              onClick={handleAtualizarStatus}
            >
              Já paguei — confirmar pagamento
            </button>
          ) : null}
        </article>
      </div>

      <button
        type="button"
        className="planos-voltar"
        onClick={() => navigate("/perfil")}
      >
        <Lock size={14} /> Ver Minha Assinatura no Perfil
      </button>
    </div>
  );
}
