from django.core.management.base import BaseCommand

from apps.assinaturas.features import obter_ou_criar_plano
from apps.assinaturas.models import CodigoPlano
from apps.assinaturas.services.abacatepay_client import AbacatePayClient, AbacatePayError


class Command(BaseCommand):
    help = "Cria o produto StudyHub Plus (MONTHLY R$ 29,90) na AbacatePay e salva o ID."

    def handle(self, *args, **options):
        client = AbacatePayClient()
        if not client.configurado:
            self.stderr.write("Configure ABACATEPAY_API_KEY no .env antes.")
            return
        try:
            produto = client.criar_produto_plus()
        except AbacatePayError as exc:
            self.stderr.write(f"Erro: {exc.mensagem}")
            return
        pid = produto.get("id") or ""
        plano = obter_ou_criar_plano(CodigoPlano.PLUS)
        plano.abacate_product_id = pid
        plano.preco_centavos = int(produto.get("price") or 2990)
        plano.save(update_fields=["abacate_product_id", "preco_centavos", "data_atualizacao"])
        self.stdout.write(
            self.style.SUCCESS(
                f"Produto Plus criado/atualizado: {pid}. "
                f"Também defina ABACATEPAY_PLUS_PRODUCT_ID={pid} no .env."
            )
        )
