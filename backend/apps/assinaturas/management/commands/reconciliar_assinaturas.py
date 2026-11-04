from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.assinaturas.models import Assinatura, StatusAssinatura
from apps.assinaturas.services.abacatepay_client import AbacatePayClient, AbacatePayError
from apps.assinaturas.services.assinatura_service import (
    cancelar_assinatura_local,
    expirar_se_necessario,
)


class Command(BaseCommand):
    help = "Reconcilia assinaturas locais com a AbacatePay e expira períodos vencidos."

    def handle(self, *args, **options):
        agora = timezone.now()
        expandidas = 0
        for ass in Assinatura.objects.exclude(status=StatusAssinatura.FREE).iterator():
            antes = ass.status
            expirar_se_necessario(ass)
            ass.refresh_from_db()
            if ass.status != antes:
                expandidas += 1

        client = AbacatePayClient()
        sincronizadas = 0
        if client.configurado:
            qs = Assinatura.objects.exclude(abacate_subscription_id="").exclude(
                status=StatusAssinatura.FREE
            )
            for ass in qs.iterator():
                try:
                    remoto = client.obter_assinatura(ass.abacate_subscription_id)
                except AbacatePayError as exc:
                    self.stderr.write(f"Falha ao consultar {ass.id_assinatura}: {exc.mensagem}")
                    continue
                status_remoto = (remoto.get("status") or "").upper()
                if status_remoto == "CANCELLED" and ass.status != StatusAssinatura.CANCELED:
                    cancelar_assinatura_local(ass)
                    sincronizadas += 1
                elif status_remoto == "ACTIVE" and ass.status != StatusAssinatura.ACTIVE:
                    # Não ativa sem evidência de pagamento; só corrige se já havia período
                    if ass.periodo_fim and ass.periodo_fim >= agora:
                        ass.status = StatusAssinatura.ACTIVE
                        ass.save(update_fields=["status", "data_atualizacao"])
                        sincronizadas += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Reconciliação ok. Expiradas/ajustadas={expandidas}, sincronizadas={sincronizadas}."
            )
        )
