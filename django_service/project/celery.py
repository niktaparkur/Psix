import os
from celery import Celery

# Устанавливаем переменную окружения для настроек Django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "project.settings")

# Создаем экземпляр Celery
app = Celery("project")

# Загружаем конфигурацию из настроек Django (все переменные с префиксом CELERY_)
app.config_from_object("django.conf:settings", namespace="CELERY")

app.conf.imports = (
    "apps.bot.tasks.bot_tasks",
    "apps.bot.tasks.broadcast_tasks",
    "apps.bot.tasks.export_tasks",
    "apps.bot.tasks.scheduled_tasks",
)


# Автоматически находим файлы tasks.py во всех приложениях Django
app.autodiscover_tasks()
