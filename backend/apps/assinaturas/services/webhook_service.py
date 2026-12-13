"""Processamento idempotente de webhooks AbacatePay v2."""

from __future__ import annotations

import hmac
import logging
from hashlib import sha256

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.assinaturas.models import Assinatura, EventoWebhook, StatusWebhook
from apps.assinaturas.services.assinatura_service import (
    ativar_plus_pago,
    cancelar_assinatura_local,
    marcar_falha_pagamento,
    renovar_plus,
)

logger = logging.getLogger(__name__)

EVENTOS_ASSINATURA = {
    "subscription.completed",
    "subscription.renewed",
    "subscription.payment_failed",
    "subscription.cancelled",
}


def validar_webhook_secret(query_secret: str | None) -> bool:
    esperado = getattr(settings, "ABACATEPAY_WEBHOOK_SECRET", "").strip()
    if not esperado:
        # Sem secret configurado o webhook só é aceito em DEBUG (desenvolvimento local).
        # Em produção (DEBUG=False) é sempre rejeitado.
        return bool(settings.DEBUG)
    if not query_secret:
        return False
    return hmac.compare_digest(str(query_secret), esperado)


def validar_assinatura_corpo(corpo: bytes, signature_header: str | None) -> bool:
    """
    X-Webhook-Signature: HMAC-SHA256 do corpo.
    Se o header não vier, não bloqueamos quando o secret da URL já validou.
    """
    if not signature_header:
        return True
    # Chave pública de integridade — se configurada
    key = getattr(settings, "ABACATEPAY_WEBHOOK_SIGNING_KEY", "").strip()
    if not key:
        return True
    esperado = hmac.new(key.encode(), corpo, sha256).hexdigest()
    recebida = signature_header.replace("sha256=", "").strip()
    return hmac.compare_digest(esperado, recebida)


def _localizar_assinatura(data: dict) -> Assinatura | None:
    sub = data.get("subscription") or {}
    customer = data.get("customer") or {}
    checkout = data.get("checkout") or {}
    sub_id = sub.get("id") or ""
    customer_id = customer.get("id") or ""
    checkout_id = checkout.get("id") or ""

    qs = Assinatura.objects.select_related("aluno", "plano")
    if sub_id:
        found = qs.filter(abacate_subscription_id=sub_id).first()
        if found:
            return found
    if checkout_id:
        found = qs.filter(abacate_checkout_id=checkout_id).first()
        if found:
            return found
    if customer_id:
        found = qs.filter(abacate_customer_id=customer_id).order_by("-data_atualizacao").first()
        if found:
            return found

    # metadata.aluno_id no checkout
    meta = checkout.get("metadata") or sub.get("metadata") or {}
    aluno_id = meta.get("aluno_id")
    if aluno_id:
        return qs.filter(aluno_id=aluno_id).first()
    return None


def processar_evento(payload: dict) -> EventoWebhook:
    """
    Registra e processa um evento do webhook de forma idempotente.

    O processamento roda numa transação própria. Se falhar, as alterações
    da assinatura são desfeitas, mas o evento fica salvo com status ERROR
    (fora da transação desfeita) e a exceção sobe para a view responder 500
    — assim a AbacatePay tenta de novo.
    """
    evento_id = str(payload.get("id") or "")
    tipo = str(payload.get("event") or "")
    if not evento_id or not tipo:
        raise ValueError("Payload de webhook inválido.")

    existente = EventoWebhook.objects.filter(id_externo=evento_id).first()
    if existente and existente.status == StatusWebhook.PROCESSED:
        return existente

    evento, _ = EventoWebhook.objects.update_or_create(
        id_externo=evento_id,
        defaults={
            "tipo": tipo,
            "payload": payload,
            "status": StatusWebhook.RECEIVED,
            "erro_resumo": "",
        },
    )

    if tipo not in EVENTOS_ASSINATURA:
        evento.status = StatusWebhook.IGNORED
        evento.data_processamento = timezone.now()
        evento.save(update_fields=["status", "data_processamento", "erro_resumo"])
        return evento

    try:
        with transaction.atomic():
            _aplicar_evento(tipo, payload.get("data") or {})
            evento.status = StatusWebhook.PROCESSED
            evento.data_processamento = timezone.now()
            evento.erro_resumo = ""
            evento.save(update_fields=["status", "data_processamento", "erro_resumo"])
    except Exception as exc:
        logger.exception("Erro ao processar webhook %s", evento_id)
        evento.status = StatusWebhook.ERROR
        evento.data_processamento = timezone.now()
        evento.erro_resumo = str(exc)[:500]
        evento.save(update_fields=["status", "data_processamento", "erro_resumo"])
        raise

    return evento


def _aplicar_evento(tipo: str, data: dict) -> None:
    assinatura = _localizar_assinatura(data)
    if not assinatura:
        raise ValueError("Assinatura local não encontrada para o evento.")

    sub = data.get("subscription") or {}
    payment = data.get("payment")
    customer = data.get("customer") or {}
    metodo = ""
    payer = data.get("payerInformation") or {}
    if isinstance(payer, dict):
        metodo = payer.get("method") or ""

    if tipo == "subscription.completed":
        ativar_plus_pago(
            assinatura,
            subscription_id=sub.get("id") or "",
            customer_id=customer.get("id") or "",
            payment=payment,
            metodo=metodo,
        )
    elif tipo == "subscription.renewed":
        if sub.get("id"):
            assinatura.abacate_subscription_id = sub["id"]
            assinatura.save(update_fields=["abacate_subscription_id", "data_atualizacao"])
        renovar_plus(assinatura, payment=payment, metodo=metodo)
    elif tipo == "subscription.payment_failed":
        marcar_falha_pagamento(assinatura)
    elif tipo == "subscription.cancelled":
        cancelar_assinatura_local(assinatura)
