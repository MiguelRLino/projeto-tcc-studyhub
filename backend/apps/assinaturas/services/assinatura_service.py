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


def _primeiro_item(data) -> dict | None:
    if isinstance(data, list):
        return data[0] if data else None
    if isinstance(data, dict):
        # envelope { data: [...] } já vem desembrulhado no client; ainda assim
        itens = data.get("data") if "data" in data else None
        if isinstance(itens, list):
            return itens[0] if itens else None
        if data.get("id"):
            return data
    return None


@transaction.atomic
def sincronizar_assinatura_com_provedor(aluno: Aluno) -> dict:
    """
    Consulta a AbacatePay pelo checkout/subscription locais.
    Necessário em desenvolvimento (webhook não chega em localhost) e para
    reconciliar quando um webhook for perdido.
    """
    assinatura = garantir_assinatura_free(aluno)
    if assinatura.tem_acesso_plus() and assinatura.status == StatusAssinatura.ACTIVE:
        from apps.assinaturas.features import serializar_assinatura

        return {
            "atualizado": False,
            "mensagem": "StudyHub Plus já está ativo.",
            "assinatura": serializar_assinatura(aluno),
        }

    client = AbacatePayClient()
    if not client.configurado:
        raise AssinaturaErro(
            "Pagamentos ainda não configurados. Configure ABACATEPAY_API_KEY no backend.",
            status_code=503,
        )

    checkout_id = (assinatura.abacate_checkout_id or "").strip()
    if not checkout_id and not assinatura.abacate_subscription_id:
        raise AssinaturaErro(
            "Nenhum checkout pendente encontrado. Clique em Assinar Plus novamente.",
            status_code=400,
        )

    remoto_sub = None
    checkout = None

    if checkout_id:
        try:
            checkout = client.obter_checkout_assinatura(checkout_id)
        except AbacatePayError as exc:
            raise AssinaturaErro(exc.mensagem, status_code=exc.status_code or 502) from exc

        status_checkout = (checkout.get("status") or "").upper()
        if status_checkout == "PAID":
            try:
                lista = client.listar_assinaturas(checkoutId=checkout_id)
            except AbacatePayError as exc:
                raise AssinaturaErro(exc.mensagem, status_code=exc.status_code or 502) from exc
            remoto_sub = _primeiro_item(lista)
        elif status_checkout in ("PENDING", "EXPIRED", "CANCELLED"):
            from apps.assinaturas.features import serializar_assinatura

            return {
                "atualizado": False,
                "mensagem": (
                    "Pagamento ainda não confirmado na AbacatePay."
                    if status_checkout == "PENDING"
                    else f"Checkout com status {status_checkout}."
                ),
                "checkout_status": status_checkout,
                "assinatura": serializar_assinatura(aluno),
            }

    if not remoto_sub and assinatura.abacate_subscription_id:
        try:
            remoto_sub = client.obter_assinatura(assinatura.abacate_subscription_id)
        except AbacatePayError as exc:
            raise AssinaturaErro(exc.mensagem, status_code=exc.status_code or 502) from exc

    if not remoto_sub:
        raise AssinaturaErro(
            "Assinatura ainda não encontrada na AbacatePay. Aguarde alguns segundos e tente de novo.",
            status_code=404,
        )

    status_remoto = (remoto_sub.get("status") or "").upper()
    if status_remoto != "ACTIVE":
        from apps.assinaturas.features import serializar_assinatura

        return {
            "atualizado": False,
            "mensagem": f"Assinatura no provedor está {status_remoto}.",
            "assinatura": serializar_assinatura(aluno),
        }

    customer_id = remoto_sub.get("customerId") or (
        checkout.get("customerId") if checkout else ""
    ) or ""
    payment = None
    if checkout:
        payment = {
            "id": f"sync_{checkout.get('id')}",
            "amount": checkout.get("paidAmount") or checkout.get("amount") or 2990,
            "paidAmount": checkout.get("paidAmount") or checkout.get("amount") or 2990,
            "status": "PAID",
            "methods": checkout.get("methods") or [remoto_sub.get("method") or "CARD"],
            "receiptUrl": checkout.get("receiptUrl") or "",
            "currency": "BRL",
        }

    ativar_plus_pago(
        assinatura,
        subscription_id=remoto_sub.get("id") or "",
        customer_id=customer_id or "",
        payment=payment,
        metodo=remoto_sub.get("method") or "",
    )

    # Ajusta datas com o ciclo oficial da AbacatePay, quando vierem
    from datetime import datetime, time

    from django.utils.dateparse import parse_date, parse_datetime

    def _parse_dt(valor):
        if not valor:
            return None
        dt = parse_datetime(str(valor))
        if dt:
            return timezone.make_aware(dt) if timezone.is_naive(dt) else dt
        d = parse_date(str(valor))
        if not d:
            return None
        dt = datetime.combine(d, time(23, 59, 59))
        return timezone.make_aware(dt) if timezone.is_naive(dt) else dt

    inicio = _parse_dt(remoto_sub.get("currentPeriodStart"))
    fim = _parse_dt(
        remoto_sub.get("currentPeriodEnd") or remoto_sub.get("nextChargeAt")
    )
    if inicio or fim:
        assinatura.refresh_from_db()
        campos = []
        if inicio:
            assinatura.periodo_inicio = inicio
            campos.append("periodo_inicio")
        if fim:
            assinatura.periodo_fim = fim
            assinatura.proxima_renovacao = fim
            campos.extend(["periodo_fim", "proxima_renovacao"])
        campos.append("data_atualizacao")
        assinatura.save(update_fields=campos)

    from apps.assinaturas.features import serializar_assinatura

    return {
        "atualizado": True,
        "mensagem": "Pagamento confirmado! StudyHub Plus liberado.",
        "assinatura": serializar_assinatura(aluno),
    }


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
