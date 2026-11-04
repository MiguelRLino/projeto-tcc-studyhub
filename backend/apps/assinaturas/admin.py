from django.contrib import admin

from apps.assinaturas.models import Assinatura, EventoWebhook, Pagamento, Plano


@admin.register(Plano)
class PlanoAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nome", "preco_centavos", "periodicidade", "ativo", "abacate_product_id")
    list_filter = ("ativo", "codigo")
    search_fields = ("codigo", "nome", "abacate_product_id")
    readonly_fields = ("data_criacao", "data_atualizacao")


class PagamentoInline(admin.TabularInline):
    model = Pagamento
    extra = 0
    readonly_fields = (
        "id_externo",
        "valor_centavos",
        "status",
        "metodo",
        "data_cobranca",
        "data_confirmacao",
    )
    can_delete = False


@admin.register(Assinatura)
class AssinaturaAdmin(admin.ModelAdmin):
    list_display = (
        "id_assinatura",
        "aluno",
        "plano",
        "status",
        "abacate_subscription_id",
        "periodo_inicio",
        "periodo_fim",
        "proxima_renovacao",
        "data_cancelamento",
        "concessao_admin",
    )
    list_filter = ("status", "plano__codigo", "concessao_admin")
    search_fields = (
        "aluno__email",
        "aluno__nome",
        "abacate_subscription_id",
        "abacate_checkout_id",
        "abacate_customer_id",
    )
    readonly_fields = (
        "abacate_customer_id",
        "abacate_checkout_id",
        "abacate_subscription_id",
        "data_criacao",
        "data_atualizacao",
    )
    inlines = [PagamentoInline]
    # Evita editar IDs externos livremente — concessao_admin é o caminho seguro de suporte


@admin.register(Pagamento)
class PagamentoAdmin(admin.ModelAdmin):
    list_display = (
        "id_pagamento",
        "assinatura",
        "id_externo",
        "valor_centavos",
        "status",
        "metodo",
        "data_confirmacao",
    )
    list_filter = ("status",)
    search_fields = ("id_externo", "assinatura__aluno__email")
    readonly_fields = ("id_externo", "data_criacao", "data_atualizacao")


@admin.register(EventoWebhook)
class EventoWebhookAdmin(admin.ModelAdmin):
    list_display = (
        "id_evento",
        "tipo",
        "id_externo",
        "status",
        "data_recebimento",
        "data_processamento",
    )
    list_filter = ("status", "tipo")
    search_fields = ("id_externo", "tipo", "erro_resumo")
    readonly_fields = ("id_externo", "payload", "data_recebimento", "data_processamento")
