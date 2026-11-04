import { useCallback, useEffect, useState } from "react";
import { extrairMensagemErro } from "../services/api";
import { obterMinhaAssinatura } from "../services/assinaturaService";
import { ehAluno, estaAutenticado } from "../services/authService";

const estadoVazio = {
  plano: "FREE",
  plano_nome: "StudyHub Free",
  status: "FREE",
  tem_plus: false,
  recursos: {
    caderno_digital: false,
    assistente_ia: false,
    telegram: false,
    responsaveis: false,
  },
};

export default function useAssinatura() {
  const [assinatura, setAssinatura] = useState(estadoVazio);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState("");

  const atualizar = useCallback(async () => {
    if (!estaAutenticado() || !ehAluno()) {
      setAssinatura(estadoVazio);
      setCarregando(false);
      return estadoVazio;
    }
    setCarregando(true);
    setErro("");
    try {
      const { data } = await obterMinhaAssinatura();
      setAssinatura({ ...estadoVazio, ...data });
      return data;
    } catch (e) {
      setErro(extrairMensagemErro(e));
      return estadoVazio;
    } finally {
      setCarregando(false);
    }
  }, []);

  useEffect(() => {
    atualizar();
  }, [atualizar]);

  function temRecurso(recurso) {
    if (assinatura.tem_plus) return true;
    return Boolean(assinatura.recursos?.[recurso]);
  }

  return {
    assinatura,
    carregando,
    erro,
    atualizar,
    temRecurso,
    temPlus: Boolean(assinatura.tem_plus),
  };
}
