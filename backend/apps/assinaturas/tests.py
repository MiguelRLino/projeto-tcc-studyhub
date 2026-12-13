from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.hashers import make_password
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.alunos.models import Aluno
from apps.alunos.services.auth_service import criar_token_acesso
from apps.assinaturas.features import aluno_tem_recurso, garantir_assinatura_free
from apps.assinaturas.models import (
    Assinatura,
    CodigoPlano,
    EventoWebhook,
    Pagamento,
    StatusAssinatura,
    StatusPagamento,
    StatusWebhook,
)
from apps.assinaturas.services.assinatura_service import ativar_plus_pago
from apps.assinaturas.services.webhook_service import processar_evento
from apps.sistema_estudos.models import Disciplina, Tarefa


@override_settings(
    ABACATEPAY_API_KEY="test_key",
    ABACATEPAY_WEBHOOK_SECRET="segredo-teste",
    ABACATEPAY_PLUS_PRODUCT_ID="prod_plus_test",
    FRONTEND_URL="http://localhost:5173",
)
class AssinaturasTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.aluno = Aluno.objects.create(
            nome="Aluno Free",
            email="free@teste.com",
            senha=make_password("senha12345"),
        )
        self.ass = garantir_assinatura_free(self.aluno)
        self.token = criar_token_acesso(self.aluno.id_aluno)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.token}")
        self.disciplina = Disciplina.objects.create(
            aluno=self.aluno, nome="Matemática"
        )
        self.tarefa = Tarefa.objects.create(
            disciplina=self.disciplina,
            descricao="Lista 1",
            status_tarefa="pendente",
        )

    def _ativar_plus(self):
        ativar_plus_pago(
            self.ass,
            subscription_id="subs_test123",
            customer_id="cust_test",
            payment={
                "id": "char_first",
                "amount": 2990,
                "paidAmount": 2990,
                "status": "PAID",
                "methods": ["CARD"],
            },
            metodo="CARD",
        )
        self.ass.refresh_from_db()

    def test_novo_aluno_recebe_free(self):
        self.assertEqual(self.ass.plano.codigo, CodigoPlano.FREE)
        self.assertEqual(self.ass.status, StatusAssinatura.FREE)
        self.assertFalse(aluno_tem_recurso(self.aluno, "caderno_digital"))

    def test_free_acessa_tarefas(self):
        resp = self.client.get("/api/tarefas/")
        self.assertEqual(resp.status_code, 200)

    def test_free_acessa_disciplinas(self):
        resp = self.client.get("/api/disciplinas/")
        self.assertEqual(resp.status_code, 200)

    def test_free_nao_acessa_caderno(self):
        resp = self.client.get("/api/cadernos/")
        self.assertEqual(resp.status_code, 403)
        raw = str(resp.data)
        self.assertTrue(
            "PLAN_UPGRADE_REQUIRED" in raw or "Plus" in raw or "detail" in raw
        )

    def test_free_nao_chama_gemini(self):
        resp = self.client.post(
            "/api/assistente/perguntar/",
            {"pergunta": "oi"},
            format="json",
        )
        self.assertEqual(resp.status_code, 403)

    def test_free_nao_telegram(self):
        resp = self.client.get("/api/telegram/configuracao/")
        self.assertEqual(resp.status_code, 403)

    def test_free_nao_cadastra_responsaveis(self):
        resp = self.client.post(
            "/api/responsaveis/convidar/",
            {"nome": "Pai", "email": "pai@teste.com", "parentesco": "PAI"},
            format="json",
        )
        self.assertEqual(resp.status_code, 403)

    @patch("apps.assinaturas.services.assinatura_service.AbacatePayClient")
    def test_checkout_preco_correto(self, mock_cls):
        mock = mock_cls.return_value
        mock.configurado = True
        mock.criar_cliente.return_value = {"id": "cust_1"}
        mock.criar_checkout_assinatura.return_value = {
            "id": "bill_1",
            "url": "https://app.abacatepay.com/pay/bill_1",
            "amount": 2990,
            "status": "PENDING",
        }
        resp = self.client.post("/api/assinatura/checkout/", format="json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["amount_centavos"], 2990)
        self.ass.refresh_from_db()
        self.assertEqual(self.ass.status, StatusAssinatura.PENDING)
        self.assertFalse(self.ass.tem_acesso_plus())

    def test_checkout_pendente_nao_ativa_plus(self):
        self.ass.status = StatusAssinatura.PENDING
        self.ass.save(update_fields=["status"])
        self.assertFalse(aluno_tem_recurso(self.aluno, "assistente_ia"))

    def test_pagamento_confirmado_ativa_plus(self):
        self._ativar_plus()
        self.assertTrue(self.ass.tem_acesso_plus())
        self.assertTrue(aluno_tem_recurso(self.aluno, "caderno_digital"))

    def test_plus_acessa_caderno(self):
        self._ativar_plus()
        resp = self.client.get("/api/cadernos/")
        self.assertEqual(resp.status_code, 200)

    def test_plus_acessa_assistente_historico(self):
        self._ativar_plus()
        resp = self.client.get("/api/assistente/historico/")
        self.assertEqual(resp.status_code, 200)

    def test_plus_acessa_telegram(self):
        self._ativar_plus()
        resp = self.client.get("/api/telegram/configuracao/")
        self.assertEqual(resp.status_code, 200)

    def test_plus_pode_listar_responsaveis(self):
        self._ativar_plus()
        resp = self.client.get("/api/responsaveis/meus-responsaveis/")
        self.assertEqual(resp.status_code, 200)

    def test_renovacao_mantem_plus(self):
        self._ativar_plus()
        fim_antes = self.ass.periodo_fim
        processar_evento(
            {
                "id": "log_renew_1",
                "event": "subscription.renewed",
                "data": {
                    "subscription": {"id": "subs_test123", "status": "ACTIVE"},
                    "customer": {"id": "cust_test"},
                    "payment": {
                        "id": "char_renew",
                        "amount": 2990,
                        "paidAmount": 2990,
                        "status": "PAID",
                        "methods": ["CARD"],
                    },
                    "checkout": {"id": "bill_x", "metadata": {"aluno_id": str(self.aluno.id_aluno)}},
                },
            }
        )
        self.ass.refresh_from_db()
        self.assertEqual(self.ass.status, StatusAssinatura.ACTIVE)
        self.assertGreaterEqual(self.ass.periodo_fim, fim_antes)
        self.assertTrue(Pagamento.objects.filter(id_externo="char_renew").exists())

    def test_cobranca_recusada(self):
        self._ativar_plus()
        processar_evento(
            {
                "id": "log_fail_1",
                "event": "subscription.payment_failed",
                "data": {
                    "subscription": {"id": "subs_test123", "status": "ACTIVE"},
                    "customer": {"id": "cust_test"},
                },
            }
        )
        self.ass.refresh_from_db()
        self.assertEqual(self.ass.status, StatusAssinatura.PAST_DUE)
        # Ainda no período pago
        self.assertTrue(self.ass.tem_acesso_plus())

    def test_webhook_duplicado_idempotente(self):
        payload = {
            "id": "log_dup_1",
            "event": "subscription.completed",
            "data": {
                "subscription": {"id": "subs_new", "status": "ACTIVE"},
                "customer": {"id": "cust_test"},
                "payment": {
                    "id": "char_dup",
                    "amount": 2990,
                    "paidAmount": 2990,
                    "status": "PAID",
                },
                "checkout": {
                    "id": "bill_dup",
                    "metadata": {"aluno_id": str(self.aluno.id_aluno)},
                },
            },
        }
        processar_evento(payload)
        processar_evento(payload)
        self.assertEqual(EventoWebhook.objects.filter(id_externo="log_dup_1").count(), 1)
        self.assertEqual(Pagamento.objects.filter(id_externo="char_dup").count(), 1)

    def test_webhook_invalido_rejeitado(self):
        resp = self.client.post(
            "/api/pagamentos/webhooks/abacatepay/?webhookSecret=errado",
            {"id": "x", "event": "subscription.completed"},
            format="json",
        )
        self.assertEqual(resp.status_code, 401)

    def test_cancelamento_mantem_periodo(self):
        self._ativar_plus()
        with patch(
            "apps.assinaturas.services.assinatura_service.AbacatePayClient"
        ) as mock_cls:
            mock = mock_cls.return_value
            mock.configurado = True
            mock.cancelar_assinatura.return_value = {"id": "subs_test123", "status": "CANCELLED"}
            resp = self.client.post("/api/assinatura/cancelar/", format="json")
        self.assertEqual(resp.status_code, 200)
        self.ass.refresh_from_db()
        self.assertEqual(self.ass.status, StatusAssinatura.CANCELED)
        self.assertTrue(self.ass.tem_acesso_plus())

    def test_expiracao_remove_plus(self):
        self._ativar_plus()
        self.ass.periodo_fim = timezone.now() - timedelta(days=1)
        self.ass.status = StatusAssinatura.CANCELED
        self.ass.save()
        self.assertFalse(self.ass.tem_acesso_plus())
        self.assertFalse(aluno_tem_recurso(self.aluno, "telegram"))

    def test_dados_preservados_apos_downgrade(self):
        from apps.cadernos.models import Caderno

        self._ativar_plus()
        Caderno.objects.create(aluno=self.aluno, titulo="Bio", ordem=1)
        self.ass.periodo_fim = timezone.now() - timedelta(hours=1)
        self.ass.status = StatusAssinatura.EXPIRED
        self.ass.save()
        self.assertEqual(Caderno.objects.filter(aluno=self.aluno).count(), 1)

    def test_reativacao_recupera_acesso(self):
        from apps.cadernos.models import Caderno

        self._ativar_plus()
        Caderno.objects.create(aluno=self.aluno, titulo="Quim", ordem=1)
        self.ass.periodo_fim = timezone.now() - timedelta(hours=1)
        self.ass.status = StatusAssinatura.EXPIRED
        self.ass.save()
        self.assertEqual(self.client.get("/api/cadernos/").status_code, 403)
        ativar_plus_pago(
            self.ass,
            subscription_id="subs_again",
            payment={"id": "char_again", "amount": 2990, "paidAmount": 2990, "status": "PAID"},
        )
        resp = self.client.get("/api/cadernos/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 1)

    def test_usuario_nao_altera_preco(self):
        with patch(
            "apps.assinaturas.services.assinatura_service.AbacatePayClient"
        ) as mock_cls:
            mock = mock_cls.return_value
            mock.configurado = True
            mock.criar_cliente.return_value = {"id": "cust_1"}
            mock.criar_checkout_assinatura.return_value = {
                "id": "bill_bad",
                "url": "https://x",
                "amount": 100,
                "status": "PENDING",
            }
            resp = self.client.post("/api/assinatura/checkout/", {"preco": 1}, format="json")
        self.assertEqual(resp.status_code, 502)

    def test_minha_assinatura_endpoint(self):
        resp = self.client.get("/api/assinatura/minha/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["plano"], "FREE")
        self.assertFalse(resp.data["tem_plus"])


class WebhookErroPersisteTests(TestCase):
    def test_evento_com_falha_fica_registrado_como_erro(self):
        payload = {
            "id": "evt_sem_assinatura",
            "event": "subscription.completed",
            "data": {"subscription": {"id": "subs_inexistente"}},
        }
        with self.assertRaises(ValueError):
            processar_evento(payload)
        evento = EventoWebhook.objects.get(id_externo="evt_sem_assinatura")
        self.assertEqual(evento.status, StatusWebhook.ERROR)
        self.assertIn("não encontrada", evento.erro_resumo)
