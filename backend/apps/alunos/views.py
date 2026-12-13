import logging
import secrets

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.alunos.models import Aluno
from apps.alunos.throttles import (
    CadastroThrottle,
    LoginThrottle,
    RecuperarSenhaThrottle,
    RedefinirSenhaThrottle,
)
from apps.responsaveis.permissions import IsAluno
from apps.alunos.serializers import (
    AlunoAlterarSenhaSerializer,
    AlunoCadastroSerializer,
    AlunoGoogleCredentialSerializer,
    AlunoLoginSerializer,
    AlunoPerfilUpdateSerializer,
    AlunoPublicoSerializer,
    AlunoRecuperarSenhaConfirmarSerializer,
    AlunoRecuperarSenhaSolicitarSerializer,
)
from apps.alunos.services.auth_service import criar_token_acesso
from apps.alunos.services.perfil_service import excluir_aluno_e_dados, montar_perfil_completo
from apps.alunos.services.recuperacao_senha_service import (
    criar_token_recuperacao,
    enviar_email_recuperacao,
    montar_link_redefinicao,
    validar_token_recuperacao,
)


class AlunoCadastroView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [CadastroThrottle]

    def post(self, request):
        from apps.responsaveis.models import Responsavel

        serializer = AlunoCadastroSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        if Responsavel.objects.filter(email__iexact=email).exists():
            return Response(
                {
                    "erro": "Este e-mail já está em uso por uma conta de responsável.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        aluno = serializer.save()
        from apps.assinaturas.features import garantir_assinatura_free

        garantir_assinatura_free(aluno)
        token = criar_token_acesso(aluno.id_aluno)
        return Response(
            {
                "mensagem": "Cadastro realizado com sucesso.",
                "tipo": "ALUNO",
                "aluno": AlunoPublicoSerializer(aluno).data,
                "usuario": AlunoPublicoSerializer(aluno).data,
                "access": token,
            },
            status=status.HTTP_201_CREATED,
        )


class AlunoLoginView(APIView):
    """Login unificado: tenta Aluno e, se não achar, Responsável."""

    permission_classes = [AllowAny]
    throttle_classes = [LoginThrottle]

    def post(self, request):
        from apps.alunos.services.auth_service import TIPO_RESPONSAVEL
        from apps.responsaveis.models import Responsavel

        serializer = AlunoLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        senha = serializer.validated_data["senha"]

        aluno = Aluno.objects.filter(email__iexact=email).first()
        if aluno is not None:
            if not check_password(senha, aluno.senha):
                return Response(
                    {"erro": "E-mail ou senha incorretos."},
                    status=status.HTTP_401_UNAUTHORIZED,
                )
            token = criar_token_acesso(aluno.id_aluno)
            publico = AlunoPublicoSerializer(aluno).data
            return Response(
                {
                    "mensagem": "Login realizado com sucesso.",
                    "tipo": "ALUNO",
                    "aluno": publico,
                    "usuario": publico,
                    "access": token,
                },
                status=status.HTTP_200_OK,
            )

        responsavel = Responsavel.objects.filter(email__iexact=email).first()
        if responsavel is not None:
            if not check_password(senha, responsavel.senha):
                return Response(
                    {"erro": "E-mail ou senha incorretos."},
                    status=status.HTTP_401_UNAUTHORIZED,
                )
            token = criar_token_acesso(
                tipo=TIPO_RESPONSAVEL,
                id_responsavel=responsavel.id_responsavel,
            )
            usuario = {
                "id_responsavel": responsavel.id_responsavel,
                "nome": responsavel.nome,
                "email": responsavel.email,
            }
            return Response(
                {
                    "mensagem": "Login realizado com sucesso.",
                    "tipo": TIPO_RESPONSAVEL,
                    "usuario": usuario,
                    "access": token,
                },
                status=status.HTTP_200_OK,
            )

        return Response(
            {"erro": "E-mail ou senha incorretos."},
            status=status.HTTP_401_UNAUTHORIZED,
        )


class AlunoGoogleLoginView(APIView):
    """Login opcional com Google (cria conta na primeira vez se o e-mail ainda não existir)."""

    permission_classes = [AllowAny]
    throttle_classes = [LoginThrottle]

    def post(self, request):
        if not getattr(settings, "GOOGLE_OAUTH_CLIENT_ID", ""):
            return Response(
                {
                    "erro": "Login Google não configurado no servidor. Defina GOOGLE_OAUTH_CLIENT_ID no .env.",
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        serializer = AlunoGoogleCredentialSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        credential = serializer.validated_data["credential"]

        try:
            from google.auth.transport import requests as google_requests
            from google.oauth2 import id_token

            idinfo = id_token.verify_oauth2_token(
                credential,
                google_requests.Request(),
                settings.GOOGLE_OAUTH_CLIENT_ID,
            )
        except ValueError:
            return Response(
                {"erro": "Credencial Google inválida ou expirada. Tente novamente."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        iss = idinfo.get("iss")
        if iss not in ("accounts.google.com", "https://accounts.google.com"):
            return Response(
                {"erro": "Token com origem inválida."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        email = (idinfo.get("email") or "").strip().lower()
        if not email:
            return Response(
                {"erro": "Sua conta Google não retornou um e-mail."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not idinfo.get("email_verified"):
            return Response(
                {"erro": "Confirme o e-mail na sua conta Google antes de entrar."},
                status=status.HTTP_403_FORBIDDEN,
            )

        nome_google = (idinfo.get("name") or "").strip()
        nome = (nome_google or email.split("@")[0])[:100]

        from apps.responsaveis.models import Responsavel

        if Responsavel.objects.filter(email__iexact=email).exists():
            return Response(
                {
                    "erro": "Este e-mail pertence a uma conta de responsável. Use e-mail/senha.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            aluno = Aluno.objects.get(email__iexact=email)
            if (not (aluno.nome or "").strip()) and nome:
                aluno.nome = nome
                aluno.save(update_fields=["nome"])
        except Aluno.DoesNotExist:
            aluno = Aluno.objects.create(
                nome=nome,
                email=email,
                senha=make_password(secrets.token_urlsafe(64)),
            )

        from apps.assinaturas.features import garantir_assinatura_free

        garantir_assinatura_free(aluno)
        token = criar_token_acesso(aluno.id_aluno)
        publico = AlunoPublicoSerializer(aluno).data
        return Response(
            {
                "mensagem": "Login realizado com sucesso.",
                "tipo": "ALUNO",
                "usuario": publico,
                "aluno": publico,
                "access": token,
            },
            status=status.HTTP_200_OK,
        )


class AlunoPerfilView(APIView):
    permission_classes = [IsAuthenticated, IsAluno]

    def get(self, request):
        return Response(montar_perfil_completo(request.user), status=status.HTTP_200_OK)

    def patch(self, request):
        aluno = request.user
        serializer = AlunoPerfilUpdateSerializer(
            aluno, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(montar_perfil_completo(aluno), status=status.HTTP_200_OK)

    def delete(self, request):
        excluir_aluno_e_dados(request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AlunoRecuperarSenhaSolicitarView(APIView):
    """Envia e-mail com link para redefinir senha (se o e-mail existir)."""

    permission_classes = [AllowAny]
    throttle_classes = [RecuperarSenhaThrottle]

    def post(self, request):
        serializer = AlunoRecuperarSenhaSolicitarSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]

        mensagem_ok = {
            "mensagem": (
                "Se este e-mail estiver cadastrado, você receberá um link "
                "para redefinir a senha em instantes."
            ),
        }

        try:
            aluno = Aluno.objects.get(email__iexact=email)
        except Aluno.DoesNotExist:
            return Response(mensagem_ok, status=status.HTTP_200_OK)

        token = criar_token_recuperacao(aluno.id_aluno)
        try:
            enviar_email_recuperacao(aluno, token)
        except Exception as exc:
            logging.getLogger(__name__).exception(
                "Falha ao enviar e-mail de recuperação para %s", email
            )
            detalhe = (
                f" Detalhe: {exc}" if settings.DEBUG else ""
            )
            return Response(
                {
                    "erro": (
                        "Não foi possível enviar o e-mail. Verifique a configuração "
                        "de SMTP no servidor ou tente mais tarde."
                        + detalhe
                    ),
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        resposta = dict(mensagem_ok)
        if settings.DEBUG:
            resposta["token_desenvolvimento"] = token
            resposta["link_desenvolvimento"] = montar_link_redefinicao(token)
        return Response(resposta, status=status.HTTP_200_OK)


class AlunoRecuperarSenhaConfirmarView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [RedefinirSenhaThrottle]

    def post(self, request):
        serializer = AlunoRecuperarSenhaConfirmarSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        aluno = validar_token_recuperacao(serializer.validated_data["token"])
        if aluno is None:
            # Inválido, expirado ou já utilizado (a senha mudou desde a emissão)
            return Response(
                {"erro": "Link inválido ou expirado. Solicite uma nova recuperação de senha."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        aluno.senha = make_password(serializer.validated_data["senha_nova"])
        aluno.save(update_fields=["senha"])
        return Response(
            {"mensagem": "Senha redefinida com sucesso. Você já pode entrar."},
            status=status.HTTP_200_OK,
        )


class AlunoAlterarSenhaView(APIView):
    permission_classes = [IsAuthenticated, IsAluno]

    def post(self, request):
        serializer = AlunoAlterarSenhaSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        aluno = request.user
        aluno.senha = make_password(serializer.validated_data["senha_nova"])
        aluno.save(update_fields=["senha"])
        # Sessões antigas deixam de valer; devolve um token novo para esta sessão.
        return Response(
            {
                "mensagem": "Senha alterada com sucesso.",
                "access": criar_token_acesso(aluno.id_aluno),
            },
            status=status.HTTP_200_OK,
        )
