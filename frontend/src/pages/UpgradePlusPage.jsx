import { useNavigate, useSearchParams } from "react-router-dom";
import { Crown, Lock } from "lucide-react";
import { PAGAMENTO_DISPONIVEL } from "../services/assinaturaService";
import "../styles/planos.css";

const LABELS = {
  caderno_digital: "Caderno Digital",
  assistente_ia: "Assistente IA",
  telegram: "Telegram",
  responsaveis: "Controle dos Pais / Responsáveis",
};

export default function UpgradePlusPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const recurso = params.get("recurso") || "";
  const nome = LABELS[recurso] || "Este recurso";

  function handleVoltar() {
    // Quem abriu pelo endereço não tem página anterior dentro do site.
    if (window.history.state?.idx > 0) navigate(-1);
    else navigate("/dashboard");
  }

  return (
    <div className="planos-page planos-upgrade">
      <div className="planos-upgrade-card">
        <div className="planos-upgrade-icon" aria-hidden>
          <Lock size={28} />
        </div>
        <h1>Exclusivo do StudyHub Plus</h1>
        <p>
          <strong>{nome}</strong> faz parte do plano Plus, de{" "}
          <strong>R$ 29,90/mês</strong>.
          {!PAGAMENTO_DISPONIVEL ? " A assinatura estará disponível em breve." : null}
        </p>
        <ul>
          <li>Caderno Digital</li>
          <li>Assistente IA para estudos</li>
          <li>Notificações no Telegram</li>
          <li>Acompanhamento de responsáveis</li>
        </ul>
        <button
          type="button"
          className="planos-btn planos-btn-primary"
          onClick={() => navigate("/planos")}
        >
          <Crown size={16} /> Conhecer o Plus
        </button>
        <button
          type="button"
          className="planos-linkish"
          onClick={handleVoltar}
        >
          Voltar
        </button>
      </div>
    </div>
  );
}
