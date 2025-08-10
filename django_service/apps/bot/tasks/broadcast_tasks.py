import logging
import time
from celery import shared_task
from django.conf import settings

from apps.bot.services import admin_service
from apps.bot.utils.vk_client import VKClient

logger = logging.getLogger(__name__)


@shared_task(name="broadcast_message")
def broadcast_message_task(text: str):
    user_ids = admin_service.get_all_user_ids()
    if not user_ids:
        logger.info("Нет пользователей для рассылки.")
        return

    logger.info(f"Начинаю рассылку для {len(user_ids)} пользователей.")
    vk = VKClient(token=settings.VK_GROUP_TOKEN)

    for i in range(0, len(user_ids), 100):
        chunk = user_ids[i : i + 100]
        try:
            vk.send_message(peer_ids=chunk, message=text)
            logger.info(
                f"Отправлена пачка сообщений {i // 100 + 1}/{len(user_ids) // 100 + 1}"
            )
        except Exception as e:
            logger.error(f"Ошибка при отправке пачки сообщений: {e}")
        time.sleep(1)
