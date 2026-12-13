"""Geração e validação de JWT (aluno ou responsável)."""

import hashlib
import hmac
from datetime import datetime, timedelta, timezone

import jwt
from django.conf import settings

TIPO_ALUNO = "ALUNO"
TIPO_RESPONSAVEL = "RESPONSAVEL"
TIPOS_VALIDOS = (TIPO_ALUNO, TIPO_RESPONSAVEL)

# Claim com a "impressão" do hash da senha atual. Quando a senha muda,
# a impressão muda e todos os tokens emitidos antes deixam de valer.
CLAIM_SENHA = "sv"


def impressao_senha(senha_hash: str) -> str:
    """
    Resumo curto e não reversível do hash da senha, assinado com a chave do JWT.
    Não expõe o hash (nem permite descobrir a senha) e muda sempre que a senha muda.
    """
    chave = str(settings.JWT_SECRET_KEY).encode("utf-8")
    return hmac.new(chave, (senha_hash or "").encode("utf-8"), hashlib.sha256).hexdigest()[:20]


def impressao_confere(payload: dict, senha_hash: str) -> bool:
    recebida = payload.get(CLAIM_SENHA)
    if not recebida:
        return False
    return hmac.compare_digest(str(recebida), impressao_senha(senha_hash))


def _senha_hash_do_usuario(tipo: str, id_usuario: int) -> str:
    if tipo == TIPO_RESPONSAVEL:
        from apps.responsaveis.models import Responsavel

        modelo = Responsavel
    else:
        from apps.alunos.models import Aluno

        modelo = Aluno
    return modelo.objects.filter(pk=id_usuario).values_list("senha", flat=True).first() or ""


def criar_token_acesso(
    id_aluno: int | None = None,
    *,
    tipo: str = TIPO_ALUNO,
    id_responsavel: int | None = None,
) -> str:
    """
    Compatível com o fluxo antigo: criar_token_acesso(id_aluno).
    Também aceita tipo=RESPONSAVEL com id_responsavel.
    """
    agora = datetime.now(timezone.utc)
    payload = {
        "tipo": tipo,
        "exp": agora + timedelta(hours=getattr(settings, "JWT_EXPIRATION_HOURS", 24)),
        "iat": agora,
    }
    if tipo == TIPO_RESPONSAVEL:
        if id_responsavel is None:
            raise ValueError("id_responsavel é obrigatório para tipo RESPONSAVEL")
        payload["id_responsavel"] = id_responsavel
        id_usuario = id_responsavel
    else:
        if id_aluno is None:
            raise ValueError("id_aluno é obrigatório para tipo ALUNO")
        payload["id_aluno"] = id_aluno
        payload["tipo"] = TIPO_ALUNO
        id_usuario = id_aluno

    payload[CLAIM_SENHA] = impressao_senha(_senha_hash_do_usuario(payload["tipo"], id_usuario))

    token = jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    return token if isinstance(token, str) else token.decode("utf-8")


def decodificar_token(token: str) -> dict | None:
    """
    Decodifica um token de ACESSO. Tokens com outra finalidade
    (ex.: recuperação de senha, que têm `purpose`) são recusados.
    """
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
    except jwt.PyJWTError:
        return None
    if payload.get("purpose"):
        return None
    if payload.get("tipo") not in TIPOS_VALIDOS:
        return None
    return payload
