from unittest.mock import patch

from django.contrib.auth.hashers import make_password
from django.core.cache import cache
from django.test import SimpleTestCase, override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from apps.alunos.models import Aluno
from apps.alunos.services.auth_service import criar_token_acesso
from apps.assistente_ia.models import ConversaIA
from apps.assistente_ia.services import (
    LIMITE_PERGUNTAS_POR_HORA,
    IAConfigError,
    IAIndisponivelError,
    LimiteUsoAtingidoError,
    gerar_resposta_ia,
)
from apps.sistema_estudos.models import LogAtividade
from apps.assinaturas.testing import conceder_plus


class AssistenteIAPITestCase(APITestCase):
    def setUp(self):
        cache.clear()
        self.aluno_a = Aluno.objects.create(
            nome="Aluno A",
            email="ia-a@test.com",
            senha=make_password("senha123"),
        )
        self.aluno_b = Aluno.objects.create(
            nome="Aluno B",
            email="ia-b@test.com",
            senha=make_password("senha123"),
        )
        conceder_plus(self.aluno_a, self.aluno_b)
        self.auth_a = {"HTTP_AUTHORIZATION": f"Bearer {criar_token_acesso(self.aluno_a.pk)}"}
        self.auth_b = {"HTTP_AUTHORIZATION": f"Bearer {criar_token_acesso(self.aluno_b.pk)}"}

    @patch("apps.assistente_ia.services.gerar_resposta_ia")
    def test_pergunta_valida_salva_e_retorna_resposta(self, mock_ia):
        mock_ia.return_value = "Resposta didática sobre normalização."

        res = self.client.post(
            "/api/assistente/perguntar/",
            {"pergunta": "Explique normalização de forma simples."},
            format="json",
            **self.auth_a,
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["resposta"], "Resposta didática sobre normalização.")
        self.assertEqual(ConversaIA.objects.filter(aluno=self.aluno_a).count(), 1)
        log = LogAtividade.objects.filter(acao="CONSULTA_IA", aluno=self.aluno_a).first()
        self.assertIsNotNone(log)
        mock_ia.assert_called_once()

    def test_nao_autenticado_nao_pergunta(self):
        res = self.client.post(
            "/api/assistente/perguntar/",
            {"pergunta": "Teste"},
            format="json",
        )
        self.assertIn(res.status_code, (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))

    def test_pergunta_vazia_retorna_erro(self):
        res = self.client.post(
            "/api/assistente/perguntar/",
            {"pergunta": "   "},
            format="json",
            **self.auth_a,
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue("erro" in res.data or "erros" in res.data)

    def test_pergunta_grande_demais_retorna_erro(self):
        res = self.client.post(
            "/api/assistente/perguntar/",
            {"pergunta": "a" * 2001},
            format="json",
            **self.auth_a,
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    @patch("apps.assistente_ia.services.gerar_resposta_ia")
    def test_falha_ia_nao_salva_conversa(self, mock_ia):
        mock_ia.side_effect = IAIndisponivelError("falha")

        res = self.client.post(
            "/api/assistente/perguntar/",
            {"pergunta": "Teste falha"},
            format="json",
            **self.auth_a,
        )
        self.assertEqual(res.status_code, status.HTTP_502_BAD_GATEWAY)
        self.assertEqual(ConversaIA.objects.count(), 0)
        self.assertNotIn("GEMINI", str(res.data).upper())

    @patch("apps.assistente_ia.services.gerar_resposta_ia")
    def test_historico_isolado_entre_alunos(self, mock_ia):
        mock_ia.return_value = "Ok"
        self.client.post(
            "/api/assistente/perguntar/",
            {"pergunta": "Privado"},
            format="json",
            **self.auth_a,
        )
        res_b = self.client.get("/api/assistente/historico/", **self.auth_b)
        self.assertEqual(res_b.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_b.data), 0)

        res_a = self.client.get("/api/assistente/historico/", **self.auth_a)
        self.assertEqual(len(res_a.data), 1)

    @patch("apps.assistente_ia.services.gerar_resposta_ia")
    def test_soft_delete_historico(self, mock_ia):
        mock_ia.return_value = "Resposta"
        post = self.client.post(
            "/api/assistente/perguntar/",
            {"pergunta": "Apagar depois"},
            format="json",
            **self.auth_a,
        )
        conversa_id = ConversaIA.objects.first().pk

        delete = self.client.delete(
            f"/api/assistente/historico/{conversa_id}/",
            **self.auth_a,
        )
        self.assertEqual(delete.status_code, status.HTTP_204_NO_CONTENT)
        conversa = ConversaIA.objects.get(pk=conversa_id)
        self.assertIsNotNone(conversa.data_exclusao)

        lista = self.client.get("/api/assistente/historico/", **self.auth_a)
        self.assertEqual(len(lista.data), 0)

    @patch("apps.assistente_ia.services.gerar_resposta_ia")
    def test_limite_uso_por_hora(self, mock_ia):
        mock_ia.return_value = "Resposta"

        for i in range(LIMITE_PERGUNTAS_POR_HORA):
            res = self.client.post(
                "/api/assistente/perguntar/",
                {"pergunta": f"Pergunta {i}"},
                format="json",
                **self.auth_a,
            )
            self.assertEqual(res.status_code, status.HTTP_200_OK)

        res_limite = self.client.post(
            "/api/assistente/perguntar/",
            {"pergunta": "Ultrapassou limite"},
            format="json",
            **self.auth_a,
        )
        self.assertEqual(res_limite.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn("limite", res_limite.data["erro"].lower())

    @patch("apps.assistente_ia.services.gerar_resposta_ia")
    def test_aluno_b_nao_apaga_historico_de_aluno_a(self, mock_ia):
        mock_ia.return_value = "Resposta"
        self.client.post(
            "/api/assistente/perguntar/",
            {"pergunta": "Minha pergunta"},
            format="json",
            **self.auth_a,
        )
        conversa_id = ConversaIA.objects.first().pk
        res = self.client.delete(
            f"/api/assistente/historico/{conversa_id}/",
            **self.auth_b,
        )
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    @patch("apps.assistente_ia.services.gerar_resposta_ia")
    def test_resposta_erro_nao_expoe_api_key(self, mock_ia):
        mock_ia.side_effect = IAConfigError("key ausente")
        res = self.client.post(
            "/api/assistente/perguntar/",
            {"pergunta": "Teste"},
            format="json",
            **self.auth_a,
        )
        self.assertEqual(res.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        corpo = str(res.data).lower()
        self.assertNotIn("gemini_api_key", corpo)
        self.assertNotIn("key ausente", corpo)


@override_settings(
    GROQ_API_KEY="chave-falsa",
    GROQ_MODEL="modelo-teste",
    GEMINI_API_KEY="",
    GEMINI_MODEL="",
)
class GerarRespostaIATestCase(SimpleTestCase):
    """Escolha do provedor e tratamento das respostas do Groq (sem rede)."""

    def _resposta(self, mock_post, status_code=200, conteudo="Olá"):
        mock_post.return_value.status_code = status_code
        mock_post.return_value.ok = status_code < 400
        mock_post.return_value.text = "erro"
        mock_post.return_value.json.return_value = {
            "choices": [{"message": {"content": conteudo}}]
        }

    @patch("apps.assistente_ia.services.requests.post")
    def test_usa_groq_quando_ha_chave(self, mock_post):
        self._resposta(mock_post, conteudo="  Quatro  ")
        self.assertEqual(gerar_resposta_ia("2+2?"), "Quatro")
        corpo = mock_post.call_args.kwargs["json"]
        self.assertEqual(corpo["model"], "modelo-teste")
        self.assertIn("2+2?", corpo["messages"][1]["content"])

    @patch("apps.assistente_ia.services.requests.post")
    def test_remove_negrito_e_titulos_da_resposta(self, mock_post):
        self._resposta(mock_post, conteudo="## Plano\n**Dia 1 – Soma**\n- 2 ** 3 = 8")
        self.assertEqual(gerar_resposta_ia("Oi"), "Plano\nDia 1 – Soma\n- 2 ** 3 = 8")

    @patch("apps.assistente_ia.services.requests.post")
    def test_limite_do_groq_vira_mensagem_de_limite(self, mock_post):
        self._resposta(mock_post, status_code=429)
        with self.assertRaises(LimiteUsoAtingidoError):
            gerar_resposta_ia("Oi")

    @patch("apps.assistente_ia.services.requests.post")
    def test_recusa_ou_resposta_vazia_vira_indisponivel(self, mock_post):
        for status_code, conteudo in ((401, "x"), (200, "")):
            self._resposta(mock_post, status_code=status_code, conteudo=conteudo)
            with self.assertRaises(IAIndisponivelError):
                gerar_resposta_ia("Oi")

    @override_settings(GROQ_API_KEY="", GEMINI_API_KEY="outra", GEMINI_MODEL="m")
    @patch("apps.assistente_ia.services._chamar_gemini", return_value="Via Gemini")
    def test_sem_groq_usa_gemini(self, mock_gemini):
        self.assertEqual(gerar_resposta_ia("Oi"), "Via Gemini")

    @override_settings(GROQ_API_KEY="")
    def test_sem_nenhuma_chave_avisa_configuracao(self):
        with self.assertRaises(IAConfigError):
            gerar_resposta_ia("Oi")
