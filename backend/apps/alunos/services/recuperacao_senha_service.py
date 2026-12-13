"""Token e e-mail para redefinição de senha."""

from datetime import datetime, timedelta, timezone

import jwt
from urllib.parse import quote

from django.conf import settings
from django.core.mail import send_mail

from apps.alunos.models import Aluno
from apps.alunos.services.auth_service import (
    CLAIM_SENHA,
    impressao_confere,
    impressao_senha,
)

RESET_EXPIRATION_HOURS = int(getattr(settings, "PASSWORD_RESET_HOURS", "1"))


def criar_token_recuperacao(id_aluno: int) -> str:
    """
    Token de redefinição de senha. Carrega a impressão da senha atual (`sv`):
    depois que a senha é trocada, o mesmo link deixa de funcionar (uso único).
    """
    senha_hash = (
        Aluno.objects.filter(pk=id_aluno).values_list("senha", flat=True).first() or ""
    )
    exp = datetime.now(timezone.utc) + timedelta(hours=RESET_EXPIRATION_HOURS)
    payload = {
        "id_aluno": id_aluno,
        "purpose": "password_reset",
        CLAIM_SENHA: impressao_senha(senha_hash),
        "exp": exp,
        "iat": datetime.now(timezone.utc),
    }
    token = jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    return token if isinstance(token, str) else token.decode("utf-8")


def validar_token_recuperacao(token: str) -> Aluno | None:
    """Retorna o aluno se o token for válido, não expirado e ainda não utilizado."""
    try:
        data = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
    except jwt.PyJWTError:
        return None
    if data.get("purpose") != "password_reset":
        return None
    aluno = Aluno.objects.filter(pk=data.get("id_aluno")).first()
    if aluno is None or not impressao_confere(data, aluno.senha):
        return None
    return aluno


def montar_link_redefinicao(token: str) -> str:
    base = getattr(settings, "FRONTEND_URL", "http://localhost:5173").rstrip("/")
    token_codificado = quote(token, safe="")
    return f"{base}/redefinir-senha?token={token_codificado}"


def enviar_email_recuperacao(aluno: Aluno, token: str) -> None:
    link = montar_link_redefinicao(token)
    assunto = "StudyHub — Redefinir sua senha"
    mensagem = (
        f"Olá, {aluno.nome}!\n\n"
        "Recebemos um pedido para redefinir a senha da sua conta no StudyHub.\n"
        f"Acesse o link abaixo (válido por {RESET_EXPIRATION_HOURS} hora(s)):\n\n"
        f"{link}\n\n"
        "Se você não solicitou isso, ignore este e-mail.\n\n"
        "— Equipe StudyHub"
    )
    remetente = getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@studyhub.local")
    send_mail(
        assunto,
        mensagem,
        remetente,
        [aluno.email],
        fail_silently=False,
    )
