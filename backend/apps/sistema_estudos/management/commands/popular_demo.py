"""
Cria contas e dados de demonstração para a gravação do vídeo da pré-banca.

Uso:
    python manage.py popular_demo           # cria as contas (se ainda não existirem)
    python manage.py popular_demo --reset   # apaga as contas de demonstração e recria

Contas criadas (senha de todas: Demo@2026):
    aluno Free ........ ana.free@example.com
    aluno Plus ........ bruno.plus@example.com   (Plus liberado por concessão administrativa)
    responsável ....... carla.responsavel@example.com   (vinculado ao aluno Plus)

As datas são calculadas a partir do dia em que o comando roda, então rode-o
no mesmo dia (ou na véspera) da gravação.
"""

import random
from datetime import time, timedelta
from decimal import Decimal

from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.alunos.models import Aluno
from apps.alunos.services.perfil_service import excluir_aluno_e_dados
from apps.assinaturas.features import garantir_assinatura_free
from apps.assistente_ia.models import ConversaIA
from apps.cadernos.models import Caderno, PaginaCaderno
from apps.cadernos.services import registrar_log_caderno
from apps.cadernos.utils import calcular_metricas_conteudo
from apps.responsaveis.models import (
    Parentesco,
    Responsavel,
    ResponsavelAluno,
    StatusVinculo,
)
from apps.sistema_estudos.models import (
    Disciplina,
    SessaoEstudo,
    LogAtividade,
    SessaoPlanejada,
    Tarefa,
)

SENHA = "Demo@2026"
EMAIL_FREE = "ana.free@example.com"
EMAIL_PLUS = "bruno.plus@example.com"
EMAIL_RESPONSAVEL = "carla.responsavel@example.com"


# --------------------------------------------------------------------------- #
# Conteúdo do caderno (formato JSON do editor Tiptap)
# --------------------------------------------------------------------------- #
def _t(texto, negrito=False):
    no = {"type": "text", "text": texto}
    if negrito:
        no["marks"] = [{"type": "bold"}]
    return no


def _p(*partes):
    return {"type": "paragraph", "content": list(partes)}


def _h(texto, nivel=2):
    return {"type": "heading", "attrs": {"level": nivel}, "content": [_t(texto)]}


def _lista(*itens):
    return {
        "type": "bulletList",
        "content": [{"type": "listItem", "content": [_p(_t(i))]} for i in itens],
    }


def _tarefas(*itens):
    return {
        "type": "taskList",
        "content": [
            {"type": "taskItem", "attrs": {"checked": feito}, "content": [_p(_t(texto))]}
            for texto, feito in itens
        ],
    }


PAGINA_LIGACOES = {
    "type": "doc",
    "content": [
        _h("Ligações químicas"),
        _p(
            _t("Os átomos se ligam para ficar mais estáveis, geralmente buscando "),
            _t("oito elétrons na camada de valência", negrito=True),
            _t(" (regra do octeto)."),
        ),
        _h("Tipos de ligação", 3),
        _lista(
            "Iônica: transferência de elétrons entre metal e ametal (ex.: NaCl).",
            "Covalente: compartilhamento de elétrons entre ametais (ex.: H₂O, CO₂).",
            "Metálica: mar de elétrons livres entre cátions metálicos (ex.: Fe, Cu).",
        ),
        _h("Como identificar", 3),
        _p(
            _t("Diferença de eletronegatividade "),
            _t("maior que 1,7", negrito=True),
            _t(" costuma indicar ligação iônica; abaixo disso, covalente."),
        ),
        _h("Para revisar", 3),
        _tarefas(
            ("Fazer os exercícios 1 a 10 do capítulo 4", True),
            ("Montar tabela de propriedades: iônicos x moleculares", False),
            ("Revisar geometria molecular", False),
        ),
    ],
}

PAGINA_ESTEQUIOMETRIA = {
    "type": "doc",
    "content": [
        _h("Estequiometria"),
        _p(_t("É o cálculo das quantidades de reagentes e produtos em uma reação química.")),
        _h("Passo a passo", 3),
        {
            "type": "orderedList",
            "content": [
                {"type": "listItem", "content": [_p(_t(i))]}
                for i in (
                    "Escrever e balancear a equação.",
                    "Converter os dados para mol.",
                    "Usar a proporção dos coeficientes.",
                    "Converter o resultado para a unidade pedida.",
                )
            ],
        },
        _h("Exemplo", 3),
        _p(
            _t("2 H₂ + O₂ → 2 H₂O: "),
            _t("4 g de H₂ (2 mol) formam 36 g de água (2 mol).", negrito=True),
        ),
    ],
}

CONVERSAS_IA = [
    (
        "Qual a diferença entre ligação iônica e ligação covalente?",
        "Na **ligação iônica**, um átomo transfere elétrons para outro: normalmente um metal "
        "perde elétrons e vira cátion, e um ametal ganha elétrons e vira ânion. Os íons de "
        "cargas opostas se atraem, como no sal de cozinha (NaCl).\n\n"
        "Na **ligação covalente**, os átomos compartilham pares de elétrons. Ela acontece entre "
        "ametais, como na água (H₂O) e no gás carbônico (CO₂).\n\n"
        "Dica: compostos iônicos costumam ser sólidos com alto ponto de fusão e conduzem "
        "corrente quando dissolvidos em água; os covalentes, em geral, não.",
    ),
    (
        "Me explica o que é velocidade média com um exemplo.",
        "Velocidade média é a distância percorrida dividida pelo tempo gasto: "
        "**v = Δs / Δt**.\n\n"
        "Exemplo: um ônibus percorre 120 km em 2 horas. A velocidade média é "
        "120 ÷ 2 = **60 km/h**. Isso não quer dizer que ele andou sempre a 60 km/h; ele pode "
        "ter parado e acelerado, mas, na média, foi como se andasse a 60 km/h o tempo todo.\n\n"
        "Para converter de km/h para m/s, divida por 3,6: 60 km/h ≈ 16,7 m/s.",
    ),
    (
        "Como posso montar um cronograma de estudos para a semana de provas?",
        "Uma forma simples de montar o cronograma:\n\n"
        "1. Liste as provas com as datas e dê um peso de dificuldade para cada matéria.\n"
        "2. Comece pelas provas mais próximas e pelas matérias mais difíceis.\n"
        "3. Divida o estudo em blocos de 50 minutos com 10 de pausa.\n"
        "4. Reserve o último dia antes de cada prova só para revisão e exercícios.\n"
        "5. Deixe uma folga por dia para imprevistos.\n\n"
        "No StudyHub, você pode registrar esses blocos como sessões planejadas no calendário "
        "e acompanhar nos relatórios se está batendo a meta semanal.",
    ),
]


class Command(BaseCommand):
    help = "Cria contas e dados de demonstração (aluno Free, aluno Plus e responsável)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Apaga as contas de demonstração existentes e cria tudo de novo.",
        )

    def handle(self, *args, **options):
        existentes = Aluno.objects.filter(email__in=[EMAIL_FREE, EMAIL_PLUS])
        if existentes.exists() or Responsavel.objects.filter(email=EMAIL_RESPONSAVEL).exists():
            if not options["reset"]:
                self.stdout.write(
                    self.style.WARNING(
                        "As contas de demonstração já existem. "
                        "Use --reset para apagar e criar de novo."
                    )
                )
                return
            for aluno in existentes:
                excluir_aluno_e_dados(aluno)
            Responsavel.objects.filter(email=EMAIL_RESPONSAVEL).delete()
            self.stdout.write("Contas de demonstração anteriores removidas.")

        self.rng = random.Random(2026)
        self.hoje = timezone.localdate()

        with transaction.atomic():
            free = self._criar_aluno_free()
            plus = self._criar_aluno_plus()
            self._criar_responsavel(plus)

        self.stdout.write(self.style.SUCCESS("Dados de demonstração criados!"))
        self.stdout.write("")
        self.stdout.write(f"  Aluno Free ...... {EMAIL_FREE}")
        self.stdout.write(f"  Aluno Plus ...... {EMAIL_PLUS}")
        self.stdout.write(f"  Responsável ..... {EMAIL_RESPONSAVEL}")
        self.stdout.write(f"  Senha de todas .. {SENHA}")
        self.stdout.write("")
        self.stdout.write(
            f"  Free: {free.disciplinas.count()} disciplinas, "
            f"{Tarefa.objects.filter(disciplina__aluno=free).count()} tarefas, "
            f"{free.sessoes_estudo.count()} sessões"
        )
        self.stdout.write(
            f"  Plus: {plus.disciplinas.count()} disciplinas, "
            f"{Tarefa.objects.filter(disciplina__aluno=plus).count()} tarefas, "
            f"{plus.sessoes_estudo.count()} sessões, "
            f"{plus.cadernos.count()} caderno, {plus.conversas_ia.count()} conversas com a IA"
        )

    # ------------------------------------------------------------------ #
    # Contas
    # ------------------------------------------------------------------ #
    def _novo_aluno(self, nome, email):
        aluno = Aluno.objects.create(nome=nome, email=email, senha=make_password(SENHA))
        garantir_assinatura_free(aluno)
        return aluno

    def _criar_aluno_free(self):
        aluno = self._novo_aluno("Ana Souza", EMAIL_FREE)
        d = self._disciplinas(
            aluno,
            [("Matemática", 4), ("Língua Portuguesa", 2), ("Biologia", 3), ("História", 3)],
        )
        self._tarefas(
            [
                (d["Matemática"], "Lista de exercícios de funções do 2º grau", -2, time(23, 59), "pendente"),
                (d["Língua Portuguesa"], "Resumo do capítulo 5: Modernismo", 1, time(18, 0), "pendente"),
                (d["Biologia"], "Relatório da aula prática sobre células", 4, time(20, 0), "pendente"),
                (d["História"], "Seminário sobre a Revolução Industrial", 9, time(19, 0), "pendente"),
                (d["Matemática"], "Exercícios de logaritmo", -6, time(23, 0), "concluida"),
                (d["Biologia"], "Questionário sobre mitose e meiose", -10, time(22, 0), "concluida"),
            ]
        )
        self._sessoes(aluno, d, pesos={"Matemática": 4, "Língua Portuguesa": 2, "Biologia": 3, "História": 2})
        self._planejadas(
            aluno,
            [
                (d["Matemática"], 1, 90, "Revisar funções antes de entregar a lista"),
                (d["Biologia"], 3, 60, "Escrever o relatório da aula prática"),
                (d["História"], 6, 120, "Montar os slides do seminário"),
            ],
        )
        return aluno

    def _criar_aluno_plus(self):
        aluno = self._novo_aluno("Bruno Lima", EMAIL_PLUS)
        assinatura = garantir_assinatura_free(aluno)
        assinatura.concessao_admin = True
        assinatura.concessao_admin_ate = None
        assinatura.save(update_fields=["concessao_admin", "concessao_admin_ate"])

        d = self._disciplinas(aluno, [("Química", 5), ("Física", 4), ("Inglês", 2)])
        self._tarefas(
            [
                (d["Física"], "Lista de cinemática: exercícios 1 a 15", -1, time(23, 59), "pendente"),
                (d["Química"], "Estudar estequiometria para a prova", 1, time(8, 0), "pendente"),
                (d["Inglês"], "Redação: My favorite place", 5, time(21, 0), "pendente"),
                (d["Química"], "Relatório do experimento de pH", -5, time(22, 0), "concluida"),
                (d["Física"], "Resumo das leis de Newton", -8, time(20, 0), "concluida"),
            ]
        )
        self._sessoes(aluno, d, pesos={"Química": 4, "Física": 3, "Inglês": 1})
        self._planejadas(
            aluno,
            [
                (d["Química"], 1, 120, "Exercícios de estequiometria"),
                (d["Física"], 2, 90, "Refazer a lista de cinemática"),
            ],
        )

        caderno = Caderno.objects.create(
            aluno=aluno,
            disciplina=d["Química"],
            titulo="Química — 2º ano",
            descricao="Resumos e exercícios de Química",
            cor="#22c55e",
            ordem=1,
        )
        agora = timezone.now()
        logs = [
            (
                "CRIAR_CADERNO",
                f'Aluno criou o caderno "{caderno.titulo}".',
                "caderno",
                caderno.pk,
                timedelta(days=9),
            )
        ]
        for ordem, (titulo, conteudo, favorita) in enumerate(
            [
                ("Ligações químicas", PAGINA_LIGACOES, True),
                ("Estequiometria", PAGINA_ESTEQUIOMETRIA, False),
            ],
            start=1,
        ):
            palavras, caracteres = calcular_metricas_conteudo(conteudo)
            pagina = PaginaCaderno.objects.create(
                caderno=caderno,
                titulo=titulo,
                conteudo=conteudo,
                ordem=ordem,
                favorita=favorita,
                quantidade_palavras=palavras,
                quantidade_caracteres=caracteres,
            )
            logs.append(
                (
                    "CRIAR_PAGINA",
                    f'Aluno criou a página "{titulo}" no caderno "{caderno.titulo}".',
                    "pagina_caderno",
                    pagina.pk,
                    timedelta(days=9 - 4 * ordem, hours=2),
                )
            )

        # Registra as atividades como a API faria, com datas espalhadas nos últimos dias
        for acao, descricao, tabela, registro, atras in logs:
            registrar_log_caderno(
                aluno, acao, descricao, tabela_afetada=tabela, id_registro_afetado=registro
            )
            LogAtividade.objects.filter(aluno=aluno, acao=acao, id_registro_afetado=registro).update(
                data_hora=agora - atras
            )

        for dias_atras, (pergunta, resposta) in zip((6, 3, 1), CONVERSAS_IA):
            conversa = ConversaIA.objects.create(aluno=aluno, pergunta=pergunta, resposta=resposta)
            ConversaIA.objects.filter(pk=conversa.pk).update(
                data_criacao=agora - timedelta(days=dias_atras, hours=self.rng.randint(1, 5))
            )
        return aluno

    def _criar_responsavel(self, aluno):
        responsavel = Responsavel.objects.create(
            nome="Carla Lima", email=EMAIL_RESPONSAVEL, senha=make_password(SENHA)
        )
        ResponsavelAluno.objects.create(
            aluno=aluno,
            responsavel=responsavel,
            parentesco=Parentesco.MAE,
            status=StatusVinculo.ATIVO,
            data_aceitacao=timezone.now() - timedelta(days=7),
        )

    # ------------------------------------------------------------------ #
    # Dados de estudo
    # ------------------------------------------------------------------ #
    def _disciplinas(self, aluno, itens):
        return {
            nome: Disciplina.objects.create(aluno=aluno, nome=nome, nivel_dificuldade=nivel)
            for nome, nivel in itens
        }

    def _tarefas(self, itens):
        for disciplina, descricao, dias, hora, status in itens:
            Tarefa.objects.create(
                disciplina=disciplina,
                descricao=descricao,
                data_entrega=self.hoje + timedelta(days=dias),
                hora_entrega=hora,
                status_tarefa=status,
            )

    def _sessoes(self, aluno, disciplinas, pesos):
        """Sessões nos últimos 21 dias (incluindo hoje), com 0,5 a 2,5 h cada."""
        nomes = list(pesos)
        lista_pesos = [pesos[n] for n in nomes]
        inicio_semana = self.hoje - timedelta(days=self.hoje.weekday())
        for dias_atras in range(20, -1, -1):
            dia = self.hoje - timedelta(days=dias_atras)
            semana_atual = dia >= inicio_semana
            folga = dia.weekday() == 6 or self.rng.random() < 0.15  # domingos e alguns dias de folga
            if folga and not semana_atual:
                continue
            # A semana atual recebe mais horas para a meta semanal aparecer bem preenchida
            quantidade = self.rng.choice((2, 3)) if semana_atual else self.rng.choice((1, 1, 2, 2, 3))
            opcoes = (1, 1.5, 2, 2.5) if semana_atual else (0.5, 0.75, 1, 1, 1.5, 1.5, 2, 2.5)
            for _ in range(quantidade):
                nome = self.rng.choices(nomes, weights=lista_pesos)[0]
                horas = Decimal(self.rng.choice(opcoes)).quantize(Decimal("0.01"))
                SessaoEstudo.objects.create(
                    aluno=aluno,
                    disciplina=disciplinas[nome],
                    tempo_estudo=horas,
                    data_sessao=dia,
                    nivel_dificuldade=disciplinas[nome].nivel_dificuldade,
                )

    def _planejadas(self, aluno, itens):
        for disciplina, dias, minutos, observacao in itens:
            SessaoPlanejada.objects.create(
                aluno=aluno,
                disciplina=disciplina,
                data_planejada=self.hoje + timedelta(days=dias),
                duracao_prevista_minutos=minutos,
                observacao=observacao,
            )
