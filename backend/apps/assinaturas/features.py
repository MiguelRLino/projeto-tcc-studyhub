"""Controle centralizado de recursos por plano."""

from __future__ import annotations

from apps.alunos.models import Aluno
from apps.assinaturas.models import CodigoPlano, Plano, StatusAssinatura

RECURSO_CADERNO = "caderno_digital"
RECURSO_ASSISTENTE = "assistente_ia"
RECURSO_TELEGRAM = "telegram"
RECURSO_RESPONSAVEIS = "responsaveis"

RECURSOS_PLUS = frozenset(
    {
        RECURSO_CADERNO,
        RECURSO_ASSISTENTE,
        RECURSO_TELEGRAM,
        RECURSO_RESPONSAVEIS,
    }
)

RECURSOS_FREE = frozenset()  # Free não inclui nenhum recurso premium


def obter_ou_criar_plano(codigo: str) -> Plano:
    defaults = {
        CodigoPlano.FREE: {
            "nome": "StudyHub Free",
            "preco_centavos": 0,
            "periodicidade": "NONE",
        },
        CodigoPlano.PLUS: {
            "nome": "StudyHub Plus",
            "preco_centavos": 2990,
            "periodicidade": "MONTHLY",
        },
    }
    base = defaults.get(codigo, {"nome": codigo, "preco_centavos": 0, "periodicidade": "NONE"})
    plano, _ = Plano.objects.get_or_create(codigo=codigo, defaults={**base, "ativo": True})
    return plano


def garantir_assinatura_free(aluno: Aluno):
    from apps.assinaturas.models import Assinatura

    plano_free = obter_ou_criar_plano(CodigoPlano.FREE)
    assinatura, created = Assinatura.objects.get_or_create(
        aluno=aluno,
        defaults={"plano": plano_free, "status": StatusAssinatura.FREE},
    )
    if created:
        return assinatura
    return assinatura


def obter_assinatura(aluno: Aluno):
    return garantir_assinatura_free(aluno)


def aluno_tem_plus(aluno: Aluno) -> bool:
    if aluno is None:
        return False
    assinatura = obter_assinatura(aluno)
    return assinatura.tem_acesso_plus()


def aluno_tem_recurso(aluno: Aluno, recurso: str) -> bool:
    if recurso not in RECURSOS_PLUS:
        return True  # recurso não premium
    return aluno_tem_plus(aluno)


def recursos_do_aluno(aluno: Aluno) -> dict[str, bool]:
    plus = aluno_tem_plus(aluno)
    return {r: plus for r in RECURSOS_PLUS}


def serializar_assinatura(aluno: Aluno) -> dict:
    ass = obter_assinatura(aluno)
    plus = ass.tem_acesso_plus()
    return {
        "plano": ass.plano.codigo,
        "plano_nome": ass.plano.nome,
        "status": ass.status,
        "preco_centavos": ass.plano.preco_centavos if plus else 0,
        "tem_plus": plus,
        "periodo_inicio": ass.periodo_inicio.isoformat() if ass.periodo_inicio else None,
        "periodo_fim": ass.periodo_fim.isoformat() if ass.periodo_fim else None,
        "proxima_renovacao": (
            ass.proxima_renovacao.isoformat() if ass.proxima_renovacao else None
        ),
        "data_cancelamento": (
            ass.data_cancelamento.isoformat() if ass.data_cancelamento else None
        ),
        "cancelar_ao_fim_periodo": ass.cancelar_ao_fim_periodo,
        "concessao_admin": bool(
            ass.concessao_admin
            and (ass.concessao_admin_ate is None or ass.tem_acesso_plus())
        ),
        "recursos": recursos_do_aluno(aluno),
    }
