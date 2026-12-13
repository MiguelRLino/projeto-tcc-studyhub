from rest_framework.authentication import BaseAuthentication

from apps.alunos.models import Aluno
from apps.alunos.services.auth_service import (
    TIPO_ALUNO,
    TIPO_RESPONSAVEL,
    decodificar_token,
    impressao_confere,
)


class JWTAuthentication(BaseAuthentication):
    """
    Lê `Authorization: Bearer <token>` e anexa Aluno ou Responsavel em `request.user`.

    O token só é aceito se a impressão da senha (`sv`) ainda corresponder à senha
    atual — assim, trocar ou redefinir a senha encerra as sessões antigas.
    """

    keyword = b"Bearer"

    def authenticate_header(self, request):
        # Faz o DRF responder 401 (e não 403) quando o token falta ou expirou,
        # para o frontend saber que precisa refazer o login.
        return 'Bearer realm="api"'

    def authenticate(self, request):
        header = request.META.get("HTTP_AUTHORIZATION")
        if not header:
            return None
        try:
            scheme, token = header.split(None, 1)
        except ValueError:
            return None
        if scheme.lower() != "bearer":
            return None
        token = token.strip()
        if not token:
            return None

        payload = decodificar_token(token)
        if not payload:
            return None

        if payload["tipo"] == TIPO_RESPONSAVEL:
            id_resp = payload.get("id_responsavel")
            if not id_resp:
                return None
            from apps.responsaveis.models import Responsavel

            responsavel = Responsavel.objects.filter(pk=id_resp).first()
            if responsavel is None or not impressao_confere(payload, responsavel.senha):
                return None
            responsavel.is_authenticated = True  # type: ignore[attr-defined]
            responsavel.tipo_usuario = TIPO_RESPONSAVEL  # type: ignore[attr-defined]
            return responsavel, token

        id_aluno = payload.get("id_aluno")
        if not id_aluno:
            return None
        aluno = Aluno.objects.filter(pk=id_aluno).first()
        if aluno is None or not impressao_confere(payload, aluno.senha):
            return None
        aluno.is_authenticated = True  # type: ignore[attr-defined]
        aluno.tipo_usuario = TIPO_ALUNO  # type: ignore[attr-defined]
        return aluno, token
