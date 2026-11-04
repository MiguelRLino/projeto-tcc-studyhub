import django.db.models.deletion
from django.db import migrations, models


def seed_planos_e_assinaturas(apps, schema_editor):
    Plano = apps.get_model("assinaturas", "Plano")
    Assinatura = apps.get_model("assinaturas", "Assinatura")
    Aluno = apps.get_model("alunos", "Aluno")

    free, _ = Plano.objects.get_or_create(
        codigo="FREE",
        defaults={
            "nome": "StudyHub Free",
            "preco_centavos": 0,
            "periodicidade": "NONE",
            "ativo": True,
        },
    )
    Plano.objects.get_or_create(
        codigo="PLUS",
        defaults={
            "nome": "StudyHub Plus",
            "preco_centavos": 2990,
            "periodicidade": "MONTHLY",
            "ativo": True,
        },
    )
    for aluno in Aluno.objects.all().iterator():
        Assinatura.objects.get_or_create(
            aluno_id=aluno.id_aluno,
            defaults={"plano_id": free.id_plano, "status": "FREE"},
        )


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("alunos", "0002_alter_aluno_senha"),
    ]

    operations = [
        migrations.CreateModel(
            name="Plano",
            fields=[
                ("id_plano", models.AutoField(primary_key=True, serialize=False)),
                (
                    "codigo",
                    models.CharField(
                        choices=[("FREE", "StudyHub Free"), ("PLUS", "StudyHub Plus")],
                        max_length=20,
                        unique=True,
                    ),
                ),
                ("nome", models.CharField(max_length=80)),
                ("preco_centavos", models.PositiveIntegerField(default=0)),
                (
                    "periodicidade",
                    models.CharField(
                        choices=[("NONE", "Sem cobrança"), ("MONTHLY", "Mensal")],
                        default="NONE",
                        max_length=20,
                    ),
                ),
                ("ativo", models.BooleanField(default=True)),
                ("abacate_product_id", models.CharField(blank=True, default="", max_length=120)),
                ("data_criacao", models.DateTimeField(auto_now_add=True)),
                ("data_atualizacao", models.DateTimeField(auto_now=True)),
            ],
            options={
                "verbose_name": "Plano",
                "verbose_name_plural": "Planos",
                "db_table": "plano",
                "ordering": ["preco_centavos", "codigo"],
            },
        ),
        migrations.CreateModel(
            name="Assinatura",
            fields=[
                ("id_assinatura", models.AutoField(primary_key=True, serialize=False)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("FREE", "Free"),
                            ("PENDING", "Checkout pendente"),
                            ("ACTIVE", "Ativa"),
                            ("PAST_DUE", "Pagamento em atraso"),
                            ("CANCELED", "Cancelada"),
                            ("EXPIRED", "Expirada"),
                        ],
                        db_index=True,
                        default="FREE",
                        max_length=20,
                    ),
                ),
                ("abacate_customer_id", models.CharField(blank=True, default="", max_length=120)),
                ("abacate_checkout_id", models.CharField(blank=True, default="", max_length=120)),
                (
                    "abacate_subscription_id",
                    models.CharField(blank=True, db_index=True, default="", max_length=120),
                ),
                ("periodo_inicio", models.DateTimeField(blank=True, null=True)),
                ("periodo_fim", models.DateTimeField(blank=True, null=True)),
                ("proxima_renovacao", models.DateTimeField(blank=True, null=True)),
                ("data_cancelamento", models.DateTimeField(blank=True, null=True)),
                ("cancelar_ao_fim_periodo", models.BooleanField(default=False)),
                ("concessao_admin", models.BooleanField(default=False)),
                ("concessao_admin_ate", models.DateTimeField(blank=True, null=True)),
                ("concessao_admin_motivo", models.CharField(blank=True, default="", max_length=255)),
                ("data_criacao", models.DateTimeField(auto_now_add=True)),
                ("data_atualizacao", models.DateTimeField(auto_now=True)),
                (
                    "aluno",
                    models.OneToOneField(
                        db_column="aluno_id_aluno",
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="assinatura",
                        to="alunos.aluno",
                    ),
                ),
                (
                    "plano",
                    models.ForeignKey(
                        db_column="plano_id_plano",
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="assinaturas",
                        to="assinaturas.plano",
                    ),
                ),
            ],
            options={
                "verbose_name": "Assinatura",
                "verbose_name_plural": "Assinaturas",
                "db_table": "assinatura",
            },
        ),
        migrations.CreateModel(
            name="EventoWebhook",
            fields=[
                ("id_evento", models.AutoField(primary_key=True, serialize=False)),
                ("id_externo", models.CharField(max_length=120, unique=True)),
                ("tipo", models.CharField(db_index=True, max_length=80)),
                ("payload", models.JSONField(default=dict)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("RECEIVED", "Recebido"),
                            ("PROCESSED", "Processado"),
                            ("IGNORED", "Ignorado"),
                            ("ERROR", "Erro"),
                        ],
                        default="RECEIVED",
                        max_length=20,
                    ),
                ),
                ("data_recebimento", models.DateTimeField(auto_now_add=True)),
                ("data_processamento", models.DateTimeField(blank=True, null=True)),
                ("erro_resumo", models.CharField(blank=True, default="", max_length=500)),
            ],
            options={
                "verbose_name": "Evento webhook",
                "verbose_name_plural": "Eventos webhook",
                "db_table": "evento_webhook",
                "ordering": ["-data_recebimento"],
            },
        ),
        migrations.CreateModel(
            name="Pagamento",
            fields=[
                ("id_pagamento", models.AutoField(primary_key=True, serialize=False)),
                ("id_externo", models.CharField(max_length=120, unique=True)),
                ("valor_centavos", models.PositiveIntegerField()),
                ("moeda", models.CharField(default="BRL", max_length=3)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("PENDING", "Pendente"),
                            ("PAID", "Pago"),
                            ("FAILED", "Falhou"),
                            ("REFUNDED", "Reembolsado"),
                            ("DISPUTED", "Em disputa"),
                        ],
                        default="PENDING",
                        max_length=20,
                    ),
                ),
                ("metodo", models.CharField(blank=True, default="", max_length=40)),
                ("data_cobranca", models.DateTimeField(blank=True, null=True)),
                ("data_confirmacao", models.DateTimeField(blank=True, null=True)),
                ("recibo_url", models.URLField(blank=True, default="")),
                ("data_criacao", models.DateTimeField(auto_now_add=True)),
                ("data_atualizacao", models.DateTimeField(auto_now=True)),
                (
                    "assinatura",
                    models.ForeignKey(
                        db_column="assinatura_id_assinatura",
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="pagamentos",
                        to="assinaturas.assinatura",
                    ),
                ),
            ],
            options={
                "verbose_name": "Pagamento",
                "verbose_name_plural": "Pagamentos",
                "db_table": "pagamento",
                "ordering": ["-data_criacao"],
            },
        ),
        migrations.RunPython(seed_planos_e_assinaturas, noop_reverse),
    ]
