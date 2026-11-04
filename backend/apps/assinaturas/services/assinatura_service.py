"""Regras de negócio de assinatura / checkout."""

from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.alunos.models import Aluno
from apps.assinaturas.features import garantir_assinatura_free, obter_ou_criar_plano
from apps.assinaturas.models import (
    Assinatura,
    CodigoPlano,
    Pagamento,
    StatusAssinatura,
    StatusPagamento,
)
from apps.assinaturas.services.abacatepay_client import AbacatePayClient, AbacatePayError


class AssinaturaErro(Exception):
    def __init__(self, mensagem: str, status_code: int = 400):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.status_code = status_code


def _periodo_mensal(inicio=None):
    inicio = inicio or timezone.now()
    return inicio, inicio + timedelta(days=30)


def produto_plus_id() -> str:
    plano = obter_ou_criar_plano(CodigoPlano.PLUS)
    pid = (plano.abacate_product_id or "").strip() or getattr(
        settings, "ABACATEPAY_PLUS_PRODUCT_ID", ""
    ).strip()
    if not pid:
        raise AssinaturaErro(
            "Produto Plus não configurado. Defina ABACATEPAY_PLUS_PRODUCT_ID no .env "
            "ou rode o comando para criar o produto na AbacatePay.",
            status_code=503,
        )
    if not plano.abacate_product_id:
        plano.abacate_product_id = pid
        plano.save(update_fields=["abacate_product_id", "data_atualizacao"])
    return pid


@transaction.atomic
def criar_checkout_plus(aluno: Aluno) -> dict:
    assinatura = garantir_assinatura_free(aluno)
    if assinatura.tem_acesso_plus() and assinatura.status == StatusAssinatura.ACTIVE:
        raise AssinaturaErro("Você já possui o StudyHub Plus ativo.")

    # Evita duplicar checkouts pendentes reutilizando o mesmo se ainda aberto
    client = AbacatePayClient()
    if not client.configurado:
        raise AssinaturaErro(
            "Pagamentos ainda não configurados. Configure ABACATEPAY_API_KEY no backend.",
            status_code=503,
        )

    product_id = produto_plus_id()
    customer_id = assinatura.abacate_customer_id or None
    if not customer_id:
        try:
            customer = client.criar_cliente(
                email=aluno.email,
                name=aluno.nome,
                metadata={"aluno_id": aluno.id_aluno},
            )
            customer_id = customer.get("id") or ""
            if customer_id:
                assinatura.abacate_customer_id = customer_id
        except AbacatePayError:
            # Checkout pode coletar dados do cliente se customerId omitido
            customer_id = None

    frontend = getattr(settings, "FRONTEND_URL", "http://localhost:5173").rstrip("/")
    external_id = f"aluno-{aluno.id_aluno}-plus"
    try:
        checkout = client.criar_checkout_assinatura(
            product_id=product_id,
            customer_id=customer_id or None,
            external_id=external_id,
            return_url=f"{frontend}/planos",
            completion_url=f"{frontend}/planos?checkout=sucesso",
            metadata={"aluno_id": str(aluno.id_aluno)},
        )
    except AbacatePayError as exc:
        raise AssinaturaErro(exc.mensagem, status_code=exc.status_code or 502) from exc

    amount = int(checkout.get("amount") or 2990)
    if amount != 2990:
        raise AssinaturaErro(
            "Preço do checkout divergente do plano Plus (R$ 29,90).",
            status_code=502,
        )

    plano_plus = obter_ou_criar_plano(CodigoPlano.PLUS)
    assinatura.plano = plano_plus
    assinatura.status = StatusAssinatura.PENDING
    assinatura.abacate_checkout_id = checkout.get("id") or ""
    if customer_id:
        assinatura.abacate_customer_id = customer_id
    assinatura.save(
        update_fields=[
            "plano",
            "status",
            "abacate_checkout_id",
            "abacate_customer_id",
            "data_atualizacao",
        ]
    )

    url = checkout.get("url")
    if not url:
        raise AssinaturaErro("Checkout criado sem URL de pagamento.", status_code=502)

    return {
        "checkout_id": checkout.get("id"),
        "url": url,
        "amount_centavos": amount,
        "status": checkout.get("status"),
    }


def ativar_plus_pago(
    assinatura: Assinatura,
    *,
    subscription_id: str,
    customer_id: str = "",
    payment: dict | None = None,
    metodo: str = "",
) -> None:
    plano_plus = obter_ou_criar_plano(CodigoPlano.PLUS)
    inicio, fim = _periodo_mensal()
    assinatura.plano = plano_plus
    assinatura.status = StatusAssinatura.ACTIVE
    assinatura.abacate_subscription_id = subscription_id or assinatura.abacate_subscription_id
    if customer_id:
        assinatura.abacate_customer_id = customer_id
    assinatura.periodo_inicio = inicio
    assinatura.periodo_fim = fim
    assinatura.proxima_renovacao = fim
    assinatura.data_cancelamento = None
    assinatura.cancelar_ao_fim_periodo = False
    assinatura.save()

    if payment:
        _registrar_pagamento(assinatura, payment, metodo=metodo, status=StatusPagamento.PAID)


def renovar_plus(
    assinatura: Assinatura,
    *,
    payment: dict | None = None,
    metodo: str = "",
) -> None:
    agora = timezone.now()
    base = assinatura.periodo_fim if assinatura.periodo_fim and assinatura.periodo_fim > agora else agora
    inicio, fim = _periodo_mensal(base)
    assinatura.status = StatusAssinatura.ACTIVE
    assinatura.periodo_inicio = inicio
    assinatura.periodo_fim = fim
    assinatura.proxima_renovacao = fim
    assinatura.save(
        update_fields=[
            "status",
            "periodo_inicio",
            "periodo_fim",
            "proxima_renovacao",
            "data_atualizacao",
        ]
    )
    if payment:
        _registrar_pagamento(assinatura, payment, metodo=metodo, status=StatusPagamento.PAID)


def marcar_falha_pagamento(assinatura: Assinatura) -> None:
    if assinatura.status == StatusAssinatura.ACTIVE:
        assinatura.status = StatusAssinatura.PAST_DUE
        assinatura.save(update_fields=["status", "data_atualizacao"])


def cancelar_assinatura_local(assinatura: Assinatura, *, imediato_provedor: bool = True) -> None:
    """
    Após cancelamento na AbacatePay (imediato no provedor):
    - para de renovar;
    - mantém Plus local até periodo_fim se ainda válido.
    """
    agora = timezone.now()
    assinatura.data_cancelamento = agora
    assinatura.cancelar_ao_fim_periodo = True
    if assinatura.periodo_fim and assinatura.periodo_fim > agora:
        assinatura.status = StatusAssinatura.CANCELED
    else:
        _voltar_free(assinatura)
        return
    assinatura.save(
        update_fields=[
            "status",
            "data_cancelamento",
            "cancelar_ao_fim_periodo",
            "data_atualizacao",
        ]
    )


def _voltar_free(assinatura: Assinatura) -> None:
    plano_free = obter_ou_criar_plano(CodigoPlano.FREE)
    assinatura.plano = plano_free
    assinatura.status = StatusAssinatura.FREE
    assinatura.proxima_renovacao = None
    assinatura.cancelar_ao_fim_periodo = False
    assinatura.save(
        update_fields=[
            "plano",
            "status",
            "proxima_renovacao",
            "cancelar_ao_fim_periodo",
            "data_atualizacao",
        ]
    )


def expirar_se_necessario(assinatura: Assinatura) -> Assinatura:
    agora = timezone.now()
    if assinatura.tem_acesso_plus(agora):
        return assinatura
    if assinatura.status in (
        StatusAssinatura.CANCELED,
        StatusAssinatura.PAST_DUE,
        StatusAssinatura.ACTIVE,
        StatusAssinatura.EXPIRED,
    ):
        if assinatura.periodo_fim and assinatura.periodo_fim < agora:
            assinatura.status = StatusAssinatura.EXPIRED
            _voltar_free(assinatura)
    return assinatura


def _registrar_pagamento(
    assinatura: Assinatura,
    payment: dict,
    *,
    metodo: str = "",
    status: str = StatusPagamento.PAID,
) -> Pagamento | None:
    pid = payment.get("id")
    if not pid:
        return None
    valor = int(payment.get("paidAmount") or payment.get("amount") or 2990)
    obj, created = Pagamento.objects.get_or_create(
        id_externo=str(pid),
        defaults={
            "assinatura": assinatura,
            "valor_centavos": valor,
            "moeda": payment.get("currency") or "BRL",
            "status": status,
            "metodo": metodo or ",".join(payment.get("methods") or []) or "",
            "data_cobranca": timezone.now(),
            "data_confirmacao": timezone.now() if status == StatusPagamento.PAID else None,
            "recibo_url": payment.get("receiptUrl") or "",
        },
    )
    if not created and status == StatusPagamento.PAID and obj.status != StatusPagamento.PAID:
        obj.status = StatusPagamento.PAID
        obj.data_confirmacao = timezone.now()
        obj.recibo_url = payment.get("receiptUrl") or obj.recibo_url
        obj.save()
    return obj


@transaction.atomic
def solicitar_cancelamento(aluno: Aluno) -> dict:
    assinatura = garantir_assinatura_free(aluno)
    if not assinatura.abacate_subscription_id:
        if assinatura.tem_acesso_plus() and assinatura.concessao_admin:
            cancelar_assinatura_local(assinatura)
            return {
                "mensagem": "Concessão administrativa encerrada.",
                "acesso_ate": (
                    assinatura.periodo_fim.isoformat() if assinatura.periodo_fim else None
                ),
            }
        raise AssinaturaErro("Não há assinatura Plus ativa para cancelar.")

    client = AbacatePayClient()
    try:
        client.cancelar_assinatura(assinatura.abacate_subscription_id)
    except AbacatePayError as exc:
        raise AssinaturaErro(exc.mensagem, status_code=exc.status_code or 502) from exc

    cancelar_assinatura_local(assinatura)
    return {
        "mensagem": (
            "Assinatura cancelada na AbacatePay. "
            "O acesso Plus permanece até o fim do período já pago."
            if assinatura.periodo_fim and assinatura.periodo_fim > timezone.now()
            else "Assinatura cancelada. Você voltou ao plano Free."
        ),
        "status": assinatura.status,
        "acesso_ate": (
            assinatura.periodo_fim.isoformat() if assinatura.periodo_fim else None
        ),
        "cancelamento_provedor": "imediato",
    }
