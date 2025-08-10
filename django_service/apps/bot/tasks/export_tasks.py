import logging
from celery import shared_task
from django.conf import settings
from django.utils import timezone

from apps.bot.models import VKUser
from apps.bot.services import export_service, pair_service
from apps.bot.utils.vk_client import VKClient
from apps.bot.utils.vk_messenger import VKMessenger
from apps.bot.utils.string_utils import get_string

logger = logging.getLogger(__name__)


@shared_task(name="generate_and_send_export")
def generate_and_send_export_task(user_id: int, period_days: int):
    logger.info(f"Запускаю задачу экспорта для пользователя {user_id}...")
    try:
        user = VKUser.objects.get(vk_id=user_id)
    except VKUser.DoesNotExist:
        logger.error(f"Не удалось выполнить экспорт: пользователь {user_id} не найден.")
        return

    pair_obj = pair_service.find_active_pair(user)
    partner = (
        pair_obj.inviter
        if pair_obj and pair_obj.receiver == user
        else pair_obj.receiver if pair_obj else None
    )

    excel_buffer = export_service.generate_excel_report_for_user(
        user, partner, period_days
    )

    vk = VKClient(token=settings.VK_GROUP_TOKEN)
    filename = f"history_{user_id}_{timezone.now().strftime('%Y-%m-%d')}.xlsx"

    attachment_string = vk.upload_document(
        peer_id=user_id, file_io=excel_buffer, filename=filename
    )

    messenger = VKMessenger(vk)
    if attachment_string:
        messenger.send_message(
            user, get_string("feedback.export_ready"), attachment=attachment_string
        )
        logger.info(f"Экспорт для {user_id} успешно завершен и отправлен.")
    else:
        messenger.send_message(user, get_string("errors.export_failed"))
        logger.error(
            f"Не удалось отправить экспорт для {user_id}: ошибка загрузки документа."
        )
