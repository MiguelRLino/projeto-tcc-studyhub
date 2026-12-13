"""
Configurações do Django — Plataforma de Organização de Estudos.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
# Sempre carrega variáveis do arquivo na pasta do backend (não depende do cwd).
load_dotenv(BASE_DIR / ".env")

# Padrão seguro: sem .env o servidor sobe com DEBUG=False.
# Em desenvolvimento, defina DJANGO_DEBUG=True no backend/.env.
DEBUG = os.getenv("DJANGO_DEBUG", "False").lower() in ("1", "true", "yes")

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "").strip()
if not SECRET_KEY:
    if not DEBUG:
        from django.core.exceptions import ImproperlyConfigured

        raise ImproperlyConfigured(
            "Defina DJANGO_SECRET_KEY no backend/.env (obrigatório com DEBUG=False)."
        )
    SECRET_KEY = "django-insecure-dev-only-change-in-production"

ALLOWED_HOSTS = [
    h.strip()
    for h in os.getenv("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")
    if h.strip()
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "corsheaders",
    "apps.alunos",
    "apps.sistema_estudos",
    "apps.cadernos",
    "apps.assistente_ia",
    "apps.telegram",
    "apps.responsaveis",
    "apps.assinaturas",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Vercel — hosts do próprio projeto e HTTPS atrás do proxy (VERCEL é definida pela plataforma)
if os.getenv("VERCEL"):
    _hosts_vercel = [
        h
        for h in (os.getenv("VERCEL_PROJECT_PRODUCTION_URL"), os.getenv("VERCEL_URL"))
        if h
    ]
    ALLOWED_HOSTS += _hosts_vercel
    CSRF_TRUSTED_ORIGINS = [f"https://{h}" for h in _hosts_vercel]
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

# MySQL — variáveis em .env (ver .env.example na raiz do backend)
DATABASES = {
    "default": {
        # TiDB Cloud (produção): MYSQL_ENGINE=django_tidb
        "ENGINE": os.getenv("MYSQL_ENGINE", "django.db.backends.mysql"),
        "NAME": os.getenv("MYSQL_DATABASE", "sistema_estudos"),
        "USER": os.getenv("MYSQL_USER", "root"),
        "PASSWORD": os.getenv("MYSQL_PASSWORD", ""),
        "HOST": os.getenv("MYSQL_HOST", "127.0.0.1"),
        "PORT": os.getenv("MYSQL_PORT", "3306"),
        "OPTIONS": {
            "charset": "utf8mb4",
            "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
        },
    }
}
# Bancos na nuvem exigem conexão criptografada (com verificação do certificado)
if os.getenv("MYSQL_SSL", "False").lower() in ("1", "true", "yes"):
    import certifi

    DATABASES["default"]["OPTIONS"]["ssl"] = {"ca": certifi.where()}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
# No Vercel o disco é somente leitura: defina UPLOADS_HABILITADOS=False
UPLOADS_HABILITADOS = os.getenv("UPLOADS_HABILITADOS", "True").lower() in ("1", "true", "yes")
CADERNO_IMAGEM_MAX_MB = int(os.getenv("CADERNO_IMAGEM_MAX_MB", "5"))
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# JWT simples (acesso à API após login)
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", SECRET_KEY)
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = int(os.getenv("JWT_EXPIRATION_HOURS", "24"))

# Google Identity Services — mesmo ID do cliente OAuth tipo “Web” (termina em .apps.googleusercontent.com)
GOOGLE_OAUTH_CLIENT_ID = os.getenv("GOOGLE_OAUTH_CLIENT_ID", "").strip()

# Link no e-mail de recuperação de senha (URL do frontend Vite)
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173").strip().rstrip("/")
PASSWORD_RESET_HOURS = int(os.getenv("PASSWORD_RESET_HOURS", "1"))
RESPONSAVEL_CONVITE_HORAS = int(os.getenv("RESPONSAVEL_CONVITE_HORAS", "48"))

# Assistente IA (chaves somente no backend): usa o Groq se houver chave; senão, o Gemini
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "").strip() or "openai/gpt-oss-120b"
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "").strip()

# Telegram — notificações (token somente no backend)
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_BOT_USERNAME = os.getenv("TELEGRAM_BOT_USERNAME", "").strip()

# AbacatePay — assinaturas (chaves somente no backend)
ABACATEPAY_API_KEY = os.getenv("ABACATEPAY_API_KEY", "").strip()
ABACATEPAY_WEBHOOK_SECRET = os.getenv("ABACATEPAY_WEBHOOK_SECRET", "").strip()
ABACATEPAY_WEBHOOK_SIGNING_KEY = os.getenv("ABACATEPAY_WEBHOOK_SIGNING_KEY", "").strip()
ABACATEPAY_BASE_URL = os.getenv(
    "ABACATEPAY_BASE_URL", "https://api.abacatepay.com/v2"
).strip().rstrip("/")
ABACATEPAY_PLUS_PRODUCT_ID = os.getenv("ABACATEPAY_PLUS_PRODUCT_ID", "").strip()
ABACATEPAY_METHODS = os.getenv("ABACATEPAY_METHODS", "CARD").strip()
BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").strip().rstrip("/")

# Limites das rotas de login/cadastro/recuperação (ver apps/alunos/throttles.py)
AUTH_THROTTLE_RATES = {
    "login": os.getenv("THROTTLE_LOGIN", "10/min"),
    "cadastro": os.getenv("THROTTLE_CADASTRO", "20/hour"),
    "recuperar_senha": os.getenv("THROTTLE_RECUPERAR_SENHA", "5/hour"),
    "redefinir_senha": os.getenv("THROTTLE_REDEFINIR_SENHA", "20/hour"),
}

# Cache — limite de uso do Assistente IA e contadores de tentativas
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "studyhub-cache",
    }
}
# Com várias instâncias (Vercel) a memória não é compartilhada: guarda os contadores no banco
if os.getenv("CACHE_NO_BANCO", "False").lower() in ("1", "true", "yes"):
    CACHES["default"] = {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "django_cache",
    }

# E-mail — sem EMAIL_HOST usa console (link aparece no terminal do Django)
EMAIL_HOST = os.getenv("EMAIL_HOST", "").strip()
if EMAIL_HOST:
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
    EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "").strip()
    EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "").strip()
    EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "True").lower() in ("1", "true", "yes")
    DEFAULT_FROM_EMAIL = os.getenv(
        "DEFAULT_FROM_EMAIL", EMAIL_HOST_USER or "noreply@studyhub.local"
    )
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
    DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "StudyHub <noreply@studyhub.local>")

# CORS — frontend Vite (React)
CORS_ALLOWED_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "CORS_ALLOWED_ORIGINS",
        "http://127.0.0.1:5173,http://localhost:5173",
    ).split(",")
    if o.strip()
]
CORS_ALLOW_CREDENTIALS = True

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.alunos.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.AllowAny",
    ],
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": os.getenv("THROTTLE_ANON", "300/hour"),
        "user": os.getenv("THROTTLE_USER", "5000/hour"),
    },
    "EXCEPTION_HANDLER": "apps.alunos.exceptions.custom_exception_handler",
}
