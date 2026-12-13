"""Serviços do Assistente IA — Groq (ou Gemini), limite de uso e logs."""

import logging
import re

import requests
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from apps.assistente_ia.models import ConversaIA
from apps.sistema_estudos.models import LogAtividade

logger = logging.getLogger(__name__)

INSTRUCAO_BASE = (
    "Você é o Assistente de Estudos do StudyHub. Sua função é ajudar estudantes "
    "a entender conteúdos, organizar seus estudos e revisar matérias. "
    "Responda sempre em português do Brasil, de forma simples, didática e objetiva. "
    "Não invente informações. Caso não tenha certeza, informe isso claramente. "
    "Escreva em texto simples, pois a tela não formata Markdown: não use asteriscos, "
    "cerquilhas, tabelas nem LaTeX. Para listas, use números ou hífens."
)

PERGUNTA_MAX_CARACTERES = 2000
LIMITE_PERGUNTAS_POR_HORA = 10
CACHE_LIMITE_PREFIX = "assistente_ia_limite"
CACHE_LIMITE_TTL = 3600

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_TIMEOUT_SEGUNDOS = 30
# Inclui o raciocínio interno do modelo, que também consome tokens
GROQ_MAX_TOKENS = 2500


class IAConfigError(Exception):
    """Configuração da IA ausente ou inválida."""


class IAIndisponivelError(Exception):
    """Falha ao comunicar com o serviço de IA."""


class LimiteUsoAtingidoError(Exception):
    """Aluno atingiu o limite de perguntas por hora."""


def validar_pergunta(pergunta: str) -> str:
    texto = (pergunta or "").strip()
    if not texto:
        raise ValueError("Informe sua pergunta.")
    if len(texto) > PERGUNTA_MAX_CARACTERES:
        raise ValueError(
            f"A pergunta deve ter no máximo {PERGUNTA_MAX_CARACTERES} caracteres."
        )
    return texto


def _chave_limite(aluno_id: int) -> str:
    return f"{CACHE_LIMITE_PREFIX}:{aluno_id}"


def obter_uso_atual(aluno_id: int) -> int:
    return int(cache.get(_chave_limite(aluno_id), 0))


def verificar_limite_uso(aluno_id: int) -> None:
    if obter_uso_atual(aluno_id) >= LIMITE_PERGUNTAS_POR_HORA:
        raise LimiteUsoAtingidoError(
            "Você atingiu o limite de perguntas. Tente novamente mais tarde."
        )


def registrar_uso(aluno_id: int) -> None:
    chave = _chave_limite(aluno_id)
    atual = cache.get(chave)
    if atual is None:
        cache.set(chave, 1, timeout=CACHE_LIMITE_TTL)
    else:
        try:
            cache.incr(chave)
        except ValueError:
            cache.set(chave, 1, timeout=CACHE_LIMITE_TTL)


def _remover_markdown(texto: str) -> str:
    """Tira negrito e títulos: a tela mostra texto puro e os símbolos apareceriam."""
    texto = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"\1", texto)
    return re.sub(r"^#{1,6}[ \t]+", "", texto, flags=re.MULTILINE)


def _chamar_groq(instrucao: str, conteudo: str) -> str:
    """Groq — API compatível com o formato de chat da OpenAI."""
    resposta = requests.post(
        GROQ_URL,
        headers={"Authorization": f"Bearer {settings.GROQ_API_KEY}"},
        json={
            "model": settings.GROQ_MODEL,
            "messages": [
                {"role": "system", "content": instrucao},
                {"role": "user", "content": conteudo},
            ],
            "max_completion_tokens": GROQ_MAX_TOKENS,
        },
        timeout=GROQ_TIMEOUT_SEGUNDOS,
    )
    if resposta.status_code == 429:
        logger.warning("Groq: limite de uso da conta atingido.")
        raise LimiteUsoAtingidoError(
            "O assistente está com muitos pedidos agora. Tente novamente em alguns minutos."
        )
    if not resposta.ok:
        # O corpo traz só o motivo da recusa (ex.: chave inválida, modelo desativado)
        logger.error("Groq recusou: HTTP %s %s", resposta.status_code, resposta.text[:300])
        raise IAIndisponivelError("Não foi possível obter resposta da IA.")
    return resposta.json()["choices"][0]["message"].get("content") or ""


def _chamar_gemini(instrucao: str, conteudo: str) -> str:
    if not settings.GEMINI_MODEL:
        logger.error("GEMINI_MODEL não configurado.")
        raise IAConfigError("Serviço de IA não configurado.")

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    response = client.models.generate_content(
        model=settings.GEMINI_MODEL,
        contents=conteudo,
        config=types.GenerateContentConfig(system_instruction=instrucao),
    )
    return getattr(response, "text", None) or ""


def gerar_resposta_ia(
    pergunta: str,
    *,
    instrucao: str | None = None,
    contexto: str | None = None,
) -> str:
    """
    Envia a pergunta à IA e retorna o texto da resposta.
    Usa o Groq se GROQ_API_KEY estiver definida; senão, o Gemini.
    Reutilizável por outros módulos (ex.: Caderno Digital).
    """
    pergunta = validar_pergunta(pergunta)

    if settings.GROQ_API_KEY:
        chamar = _chamar_groq
    elif settings.GEMINI_API_KEY:
        chamar = _chamar_gemini
    else:
        logger.error("Nenhuma chave de IA configurada (GROQ_API_KEY ou GEMINI_API_KEY).")
        raise IAConfigError("Serviço de IA não configurado.")

    partes = []
    if contexto and str(contexto).strip():
        partes.append(f"Contexto adicional:\n{str(contexto).strip()}\n\n")
    partes.append(f"Pergunta do aluno:\n{pergunta}")

    try:
        texto = chamar(instrucao or INSTRUCAO_BASE, "".join(partes)).strip()
    except (IAConfigError, IAIndisponivelError, LimiteUsoAtingidoError):
        raise
    except Exception as exc:
        logger.exception("Erro ao chamar a IA: %s", type(exc).__name__)
        raise IAIndisponivelError("Não foi possível obter resposta da IA.") from exc
    if not texto:
        raise IAIndisponivelError("Resposta vazia da IA.")
    return _remover_markdown(texto)


def registrar_log_consulta(aluno, conversa_id: int) -> None:
    LogAtividade.objects.create(
        aluno=aluno,
        acao="CONSULTA_IA",
        tabela_afetada="conversa_ia",
        id_registro_afetado=conversa_id,
        descricao="Aluno realizou uma consulta ao Assistente IA.",
        data_hora=timezone.now(),
    )


def salvar_conversa(aluno, pergunta: str, resposta: str) -> ConversaIA:
    return ConversaIA.objects.create(
        aluno=aluno,
        pergunta=pergunta,
        resposta=resposta,
    )


def processar_pergunta(aluno, pergunta: str) -> ConversaIA:
    """Fluxo completo: validação, limite, IA, persistência e log."""
    texto = validar_pergunta(pergunta)
    verificar_limite_uso(aluno.pk)
    resposta = gerar_resposta_ia(texto)
    conversa = salvar_conversa(aluno, texto, resposta)
    registrar_uso(aluno.pk)
    registrar_log_consulta(aluno, conversa.pk)
    return conversa
