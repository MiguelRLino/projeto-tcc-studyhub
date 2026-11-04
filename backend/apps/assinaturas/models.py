from django.db import models
from django.utils import timezone

from apps.alunos.models import Aluno


class CodigoPlano(models.TextChoices):
    FREE = "FREE", "StudyHub Free"
    PLUS = "PLUS", "StudyHub Plus"


class Periodicidade(models.TextChoices):
    NONE = "NONE", "Sem cobrança"
    MONTHLY = "MONTHLY", "Mensal"


class StatusAssinatura(models.TextChoices):
    FREE = "FREE", "Free"
    PENDING = "PENDING", "Checkout pendente"
    ACTIVE = "ACTIVE", "Ativa"
    PAST_DUE = "PAST_DUE", "Pagamento em atraso"
    CANCELED = "CANCELED", "Cancelada"
    EXPIRED = "EXPIRED", "Expirada"


class StatusPagamento(models.TextChoices):
    PENDING = "PENDING", "Pendente"
    PAID = "PAID", "Pago"
    FAILED = "FAILED", "Falhou"
    REFUNDED = "REFUNDED", "Reembolsado"
    DISPUTED = "DISPUTED", "Em disputa"


class StatusWebhook(models.TextChoices):
    RECEIVED = "RECEIVED", "Recebido"
    PROCESSED = "PROCESSED", "Processado"
    IGNORED = "IGNORED", "Ignorado"
    ERROR = "ERROR", "Erro"


class Plano(models.Model):
    id_plano = models.AutoField(primary_key=True)
    codigo = models.CharField(max_length=20, choices=CodigoPlano.choices, unique=True)
    nome = models.CharField(max_length=80)
    preco_centavos = models.PositiveIntegerField(default=0)
    periodicidade = models.CharField(
        max_length=20,
        choices=Periodicidade.choices,
        default=Periodicidade.NONE,
    )
    ativo = models.BooleanField(default=True)
    abacate_product_id = models.CharField(max_length=120, blank=True, default="")
    data_criacao = models.DateTimeField(auto_now_add=True)
    data_atualizacao = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "plano"
        ordering = ["preco_centavos", "codigo"]
        verbose_name = "Plano"
        verbose_name_plural = "Planos"

    def __str__(self) -> str:
        return f"{self.nome} ({self.codigo})"

    @property
    def preco_reais(self) -> str:
        return f"{self.preco_centavos / 100:.2f}".replace(".", ",")


class Assinatura(models.Model):
    id_assinatura = models.AutoField(primary_key=True)
    aluno = models.OneToOneField(
        Aluno,
        on_delete=models.CASCADE,
        related_name="assinatura",
        db_column="aluno_id_aluno",
    )
    plano = models.ForeignKey(
        Plano,
        on_delete=models.PROTECT,
        related_name="assinaturas",
        db_column="plano_id_plano",
    )
    status = models.CharField(
        max_length=20,
        choices=StatusAssinatura.choices,
        default=StatusAssinatura.FREE,
        db_index=True,
    )
    abacate_customer_id = models.CharField(max_length=120, blank=True, default="")
    abacate_checkout_id = models.CharField(max_length=120, blank=True, default="")
    abacate_subscription_id = models.CharField(
        max_length=120, blank=True, default="", db_index=True
    )
    periodo_inicio = models.DateTimeField(null=True, blank=True)
    periodo_fim = models.DateTimeField(null=True, blank=True)
    proxima_renovacao = models.DateTimeField(null=True, blank=True)
    data_cancelamento = models.DateTimeField(null=True, blank=True)
    cancelar_ao_fim_periodo = models.BooleanField(default=False)
    # Concessão administrativa (suporte/testes) — não inventa pagamento
    concessao_admin = models.BooleanField(default=False)
    concessao_admin_ate = models.DateTimeField(null=True, blank=True)
    concessao_admin_motivo = models.CharField(max_length=255, blank=True, default="")
    data_criacao = models.DateTimeField(auto_now_add=True)
    data_atualizacao = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "assinatura"
        verbose_name = "Assinatura"
        verbose_name_plural = "Assinaturas"

    def __str__(self) -> str:
        return f"{self.aluno_id} → {self.plano.codigo} ({self.status})"

    def tem_acesso_plus(self, agora=None) -> bool:
        agora = agora or timezone.now()
        if self.concessao_admin and (
            self.concessao_admin_ate is None or self.concessao_admin_ate >= agora
        ):
            return True
        if self.status == StatusAssinatura.ACTIVE:
            return self.periodo_fim is None or self.periodo_fim >= agora
        # Cancelada / atraso: Plus só até o fim do período já pago
        if self.status in (StatusAssinatura.CANCELED, StatusAssinatura.PAST_DUE):
            return bool(self.periodo_fim and self.periodo_fim >= agora)
        return False


class Pagamento(models.Model):
    id_pagamento = models.AutoField(primary_key=True)
    assinatura = models.ForeignKey(
        Assinatura,
        on_delete=models.CASCADE,
        related_name="pagamentos",
        db_column="assinatura_id_assinatura",
    )
    id_externo = models.CharField(max_length=120, unique=True)
    valor_centavos = models.PositiveIntegerField()
    moeda = models.CharField(max_length=3, default="BRL")
    status = models.CharField(
        max_length=20,
        choices=StatusPagamento.choices,
        default=StatusPagamento.PENDING,
    )
    metodo = models.CharField(max_length=40, blank=True, default="")
    data_cobranca = models.DateTimeField(null=True, blank=True)
    data_confirmacao = models.DateTimeField(null=True, blank=True)
    recibo_url = models.URLField(blank=True, default="")
    data_criacao = models.DateTimeField(auto_now_add=True)
    data_atualizacao = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "pagamento"
        ordering = ["-data_criacao"]
        verbose_name = "Pagamento"
        verbose_name_plural = "Pagamentos"

    def __str__(self) -> str:
        return f"{self.id_externo} ({self.status})"


class EventoWebhook(models.Model):
    id_evento = models.AutoField(primary_key=True)
    id_externo = models.CharField(max_length=120, unique=True)
    tipo = models.CharField(max_length=80, db_index=True)
    payload = models.JSONField(default=dict)
    status = models.CharField(
        max_length=20,
        choices=StatusWebhook.choices,
        default=StatusWebhook.RECEIVED,
    )
    data_recebimento = models.DateTimeField(auto_now_add=True)
    data_processamento = models.DateTimeField(null=True, blank=True)
    erro_resumo = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        db_table = "evento_webhook"
        ordering = ["-data_recebimento"]
        verbose_name = "Evento webhook"
        verbose_name_plural = "Eventos webhook"

    def __str__(self) -> str:
        return f"{self.tipo} ({self.id_externo})"
