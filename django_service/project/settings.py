import os
from pathlib import Path
from celery.schedules import crontab

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# --- Безопасность и Сеть ---
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY")
DEBUG = os.environ.get("DEBUG", "False").lower() == "true"
SERVER_IP = os.environ.get("SERVER_IP", "localhost")
DOMAIN_NAME = os.environ.get("DOMAIN_NAME", "localhost")

ALLOWED_HOSTS = [SERVER_IP, DOMAIN_NAME, "localhost", "127.0.0.1"]

# ВНИМАНИЕ: Для работы по HTTP CSRF_TRUSTED_ORIGINS должен содержать http:// схему.
USE_X_FORWARDED_HOST = True
# Эта строка говорит Django доверять заголовку, который Nginx добавляет,
# чтобы сообщить, что исходный запрос был сделан по HTTPS.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# ВНИМАНИЕ: Установите в True, только если используете HTTPS
CSRF_COOKIE_SECURE = False
SESSION_COOKIE_SECURE = False

# --- ИЗМЕНЕНИЕ ---
# Django будет проверять заголовок Origin. Добавим обе версии (http и https)
# чтобы конфигурация работала и сейчас, и после подключения SSL-сертификата.
CSRF_TRUSTED_ORIGINS = [
    f"http://{DOMAIN_NAME}",
    f"https://{DOMAIN_NAME}",
]

# Application definition
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Наши приложения
    "apps.bot.apps.BotConfig",
    # Сторонние приложения
    "django_celery_beat",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # Для обслуживания статики
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "project.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "project.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": os.environ.get("DB_NAME"),
        "USER": os.environ.get("DB_USER"),
        "PASSWORD": os.environ.get("DB_PASSWORD"),
        "HOST": os.environ.get("DB_HOST"),
        "PORT": os.environ.get("DB_PORT", "3306"),
    }
}

# --- Настройки паролей ---
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- Локализация ---
LANGUAGE_CODE = "ru-ru"
TIME_ZONE = "Europe/Moscow"
USE_I18N = True
USE_TZ = True

# --- Статические файлы ---
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# --- Тип первичного ключа ---
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Переменные окружения для VK ---
VK_GROUP_TOKEN = os.environ.get("VK_GROUP_TOKEN")
VK_GROUP_ID = os.environ.get("VK_GROUP_ID")
ADMIN_ID = int(os.environ.get("ADMIN_ID", 0))

# --- Celery ---
REDIS_URL = f"redis://{os.environ.get('REDIS_HOST', 'redis')}:{os.environ.get('REDIS_PORT', '6379')}/0"
CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL
CELERY_ACCEPT_CONTENT = ["application/json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE

CELERY_BEAT_SCHEDULE = {
    "sync-vk-donuts-every-4-hours": {
        "task": "sync_vk_donuts",
        "schedule": crontab(minute="0", hour="*/4"),
    },
    "send-expiration-warnings-daily": {
        "task": "send_expiration_warnings",
        "schedule": crontab(minute="0", hour="10"),
    },
    "update-ratings-and-advise-daily": {
        "task": "update_ratings_and_advise",
        "schedule": crontab(minute="0", hour="12"),
    },
    "send-monthly-reports": {
        "task": "send_monthly_comparison_reports",
        "schedule": crontab(day_of_month=1, hour=9, minute=0),
    },
}

# --- Безопасность для прокси (Nginx) ---
USE_X_FORWARDED_HOST = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# ВНИМАНИЕ: Установите в True, только если используете HTTPS
CSRF_COOKIE_SECURE = False
SESSION_COOKIE_SECURE = False

# --- Логирование (вывод в консоль) ---
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "%(asctime)s [%(levelname)s] [%(name)s:%(lineno)d] - %(message)s",
        },
    },
    "handlers": {
        "console": {
            "level": "INFO",
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
    },
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": True,
        },
        "interaction": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        # Корневой логгер для всех остальных приложений (celery, etc.)
        "": {
            "handlers": ["console"],
            "level": "INFO",
        },
    },
}
