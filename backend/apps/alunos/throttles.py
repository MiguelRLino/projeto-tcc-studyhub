"""
Limites de tentativas nas rotas públicas de autenticação (proteção contra força bruta).

Os limites ficam em settings.AUTH_THROTTLE_RATES e podem ser ajustados pelo .env.
"""

from django.conf import settings
from rest_framework.throttling import SimpleRateThrottle

LIMITES_PADRAO = {
    "login": "10/min",
    "cadastro": "20/hour",
    "recuperar_senha": "5/hour",
    "redefinir_senha": "20/hour",
}


class _AuthThrottle(SimpleRateThrottle):
    """Base: lê o limite das settings a cada requisição e identifica por IP (+ e-mail)."""

    usar_email = False

    def get_rate(self):
        limites = {**LIMITES_PADRAO, **getattr(settings, "AUTH_THROTTLE_RATES", {})}
        return limites.get(self.scope)

    def get_cache_key(self, request, view):
        identificador = self.get_ident(request)
        if self.usar_email:
            email = ""
            try:
                email = str(request.data.get("email") or "").strip().lower()
            except AttributeError:
                pass
            identificador = f"{identificador}:{email}"
        return self.cache_format % {"scope": self.scope, "ident": identificador}

    def wait(self):
        # Garante que o cabeçalho Retry-After seja um número inteiro de segundos
        espera = super().wait()
        return None if espera is None else max(1, int(espera))


class LoginThrottle(_AuthThrottle):
    """Por IP + e-mail: limita tentativas de senha numa mesma conta."""

    scope = "login"
    usar_email = True


class CadastroThrottle(_AuthThrottle):
    scope = "cadastro"


class RecuperarSenhaThrottle(_AuthThrottle):
    """Pedido de link de recuperação: evita spam de e-mails para uma conta."""

    scope = "recuperar_senha"
    usar_email = True


class RedefinirSenhaThrottle(_AuthThrottle):
    scope = "redefinir_senha"
