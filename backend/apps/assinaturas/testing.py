"""Utilitários para testes: liberar o StudyHub Plus para um aluno de teste."""

from apps.assinaturas.features import garantir_assinatura_free


def conceder_plus(*alunos):
    """Concede Plus por concessão administrativa (sem prazo) aos alunos informados."""
    for aluno in alunos:
        assinatura = garantir_assinatura_free(aluno)
        assinatura.concessao_admin = True
        assinatura.concessao_admin_ate = None
        assinatura.save(update_fields=["concessao_admin", "concessao_admin_ate"])
