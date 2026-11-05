import json
import logging

from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.assinaturas.features import serializar_assinatura
from apps.assinaturas.models import Pagamento, Plano
from apps.assinaturas.serializers import PagamentoSerializer, PlanoSerializer
from apps.assinaturas.services.assinatura_service import (
    AssinaturaErro,
    criar_checkout_plus,
    sincronizar_assinatura_com_provedor,
    solicitar_cancelamento,
)
from apps.assinaturas.services.webhook_service import (
    processar_evento,
    validar_assinatura_corpo,
    validar_webhook_secret,
)
from apps.responsaveis.permissions import IsAluno

logger = logging.getLogger(__name__)


# re-export helper used below
def _expirar(aluno):
    from apps.assinaturas.features import obter_assinatura
    from apps.assinaturas.services.assinatura_service import expirar_se_necessario

    return expirar_se_necessario(obter_assinatura(aluno))


class PlanosListAPIView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        planos = Plano.objects.filter(ativo=True).order_by("preco_centavos")
        return Response({"itens": PlanoSerializer(planos, many=True).data})


class MinhaAssinaturaAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAluno]

    def get(self, request):
        _expirar(request.user)
        return Response(serializar_assinatura(request.user))


class CheckoutPlusAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAluno]

    def post(self, request):
        try:
            data = criar_checkout_plus(request.user)
        except AssinaturaErro as exc:
            return Response({"erro": exc.mensagem}, status=exc.status_code)
        return Response(data, status=status.HTTP_201_CREATED)


class CancelarAssinaturaAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAluno]

    def post(self, request):
        try:
            data = solicitar_cancelamento(request.user)
        except AssinaturaErro as exc:
            return Response({"erro": exc.mensagem}, status=exc.status_code)
        return Response(data)


class SincronizarAssinaturaAPIView(APIView):
    """Confirma pagamento consultando a AbacatePay (útil sem webhook em localhost)."""

    permission_classes = [IsAuthenticated, IsAluno]

    def post(self, request):
        try:
            data = sincronizar_assinatura_com_provedor(request.user)
        except AssinaturaErro as exc:
            return Response({"erro": exc.mensagem}, status=exc.status_code)
        return Response(data)


class MeusPagamentosAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAluno]

    def get(self, request):
        from apps.assinaturas.features import obter_assinatura

        ass = obter_assinatura(request.user)
        qs = Pagamento.objects.filter(assinatura=ass).order_by("-data_criacao")[:50]
        return Response({"itens": PagamentoSerializer(qs, many=True).data})


class AbacatePayWebhookAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        secret = request.query_params.get("webhookSecret") or request.query_params.get(
            "webhook_secret"
        )
        if not validar_webhook_secret(secret):
            return Response({"erro": "Webhook não autorizado."}, status=401)

        corpo = request.body or b""
        sig = request.headers.get("X-Webhook-Signature") or request.headers.get(
            "x-webhook-signature"
        )
        if not validar_assinatura_corpo(corpo, sig):
            return Response({"erro": "Assinatura do webhook inválida."}, status=401)

        try:
            payload = json.loads(corpo.decode("utf-8") or "{}")
        except (UnicodeDecodeError, json.JSONDecodeError):
            return Response({"erro": "JSON inválido."}, status=400)

        try:
            evento = processar_evento(payload)
        except ValueError as exc:
            logger.warning("Webhook rejeitado: %s", exc)
            return Response({"erro": str(exc)}, status=400)
        except Exception:
            # Retorna 500 para a AbacatePay retentar; evento fica com status ERROR
            return Response({"erro": "Falha ao processar."}, status=500)

        return Response(
            {"ok": True, "evento": evento.id_externo, "status": evento.status},
            status=200,
        )
