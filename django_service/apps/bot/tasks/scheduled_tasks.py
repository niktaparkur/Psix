import logging
import random
import time
from celery import shared_task
from django.conf import settings
from django.utils import timezone
from datetime import timedelta

from apps.bot.services import (
    admin_service,
    payment_service,
    rating_service,
    reporting_service,
)
from apps.bot.utils.vk_client import VKClient
from apps.bot.utils.vk_messenger import VKMessenger
from apps.bot.utils.string_utils import get_string
from apps.bot.keyboards import user_keyboards
from apps.bot.models import Access
from apps.bot.models import VKUser

logger = logging.getLogger(__name__)

# --- Задачи по расписанию (Celery Beat) ---


@shared_task(name="sync_vk_donuts")
def sync_vk_donuts_task():
    logger.info("Запускаю задачу синхронизации VK Donut...")
    vk = VKClient(token=settings.VK_GROUP_TOKEN)

    try:
        actual_donut_ids = {
            member["id"]
            for member in vk.get_group_members(
                group_id=settings.VK_GROUP_ID, filter_str="donut"
            )
        }
        logger.info(f"Получено {len(actual_donut_ids)} активных донов из VK API.")
    except Exception as e:
        logger.error(f"Не удалось получить список донов из VK API: {e}", exc_info=True)
        return

    db_donut_ids = set(
        Access.objects.filter(source=Access.Source.VK_DONUT).values_list(
            "user__vk_id", flat=True
        )
    )
    logger.info(f"В базе данных числится {len(db_donut_ids)} донов.")

    users_to_grant_access = actual_donut_ids - db_donut_ids
    users_to_revoke_access = db_donut_ids - actual_donut_ids

    if users_to_grant_access:
        logger.info(
            f"Обнаружено {len(users_to_grant_access)} новых донов. Выдаю доступ."
        )
        for user_id in users_to_grant_access:
            payment_service.PaymentService.grant_access(
                user_id, source=Access.Source.VK_DONUT, days=30
            )

    if users_to_revoke_access:
        logger.info(
            f"Обнаружено {len(users_to_revoke_access)} отписавшихся. Отзываю доступ."
        )
        for user_id in users_to_revoke_access:
            payment_service.PaymentService.revoke_access(user_id)

    logger.info("Синхронизация VK Donut завершена.")


@shared_task(name="send_expiration_warnings")
def send_expiration_warnings_task():
    logger.info("Запускаю задачу отправки уведомлений об истечении подписки...")
    now = timezone.now().date()
    warning_dates = [now + timedelta(days=3), now + timedelta(days=1)]

    accesses_to_warn = Access.objects.filter(
        expires_at__in=warning_dates
    ).select_related("user")
    if not accesses_to_warn:
        logger.info("Нет подписок для уведомления.")
        return

    vk = VKClient(token=settings.VK_GROUP_TOKEN)
    messenger = VKMessenger(vk)
    count = 0
    for access in accesses_to_warn:
        user = access.user
        text = get_string(
            "notifications.access_expiring_soon",
            expiry_date=access.expires_at.strftime("%d.%m.%Y"),
        )
        messenger.send_message(
            user, text, user_keyboards.get_back_to_main_menu_keyboard()
        )
        count += 1
    logger.info(f"Отправлено {count} уведомлений об истечении подписки.")


@shared_task(name="update_ratings_and_advise")
def update_ratings_and_advise_task():
    logger.info("Запускаю ежедневный пересчет рейтингов...")
    pairs_to_advise = rating_service.RatingService.update_all_pairs_ratings()
    if not pairs_to_advise:
        logger.info("Пар для отправки советов не найдено.")
        return

    advice_list = get_string("advice_list")
    if not isinstance(advice_list, list) or not advice_list:
        logger.error("Список советов (advice_list) не найден или пуст в strings.yml.")
        return

    vk = VKClient(token=settings.VK_GROUP_TOKEN)
    messenger = VKMessenger(vk)
    for pair in pairs_to_advise:
        advice_text = random.choice(advice_list)
        message = get_string("notifications.rating_advice", advice_text=advice_text)
        messenger.send_message(
            pair.inviter, message, user_keyboards.get_back_to_main_menu_keyboard()
        )
        messenger.send_message(
            pair.receiver, message, user_keyboards.get_back_to_main_menu_keyboard()
        )
    logger.info(f"Успешно отправлено советов для {len(pairs_to_advise)} пар.")


@shared_task(name="send_monthly_comparison_reports")
def send_monthly_comparison_reports_task():
    logger.info("Запускаю формирование ежемесячных отчетов...")
    pairs, all_ratings = (
        reporting_service.ReportingService.get_all_active_pairs_with_ratings()
    )
    if len(pairs) < 2:
        logger.info("Недостаточно пар для сравнения, отчеты не будут отправлены.")
        return

    vk = VKClient(token=settings.VK_GROUP_TOKEN)
    messenger = VKMessenger(vk)
    for pair in pairs:
        percentile = reporting_service.ReportingService.calculate_percentile_rank(
            pair.current_rating, all_ratings
        )
        message = get_string("notifications.monthly_report", percentile=percentile)
        messenger.send_message(
            pair.inviter, message, user_keyboards.get_back_to_main_menu_keyboard()
        )
        messenger.send_message(
            pair.receiver, message, user_keyboards.get_back_to_main_menu_keyboard()
        )
    logger.info(f"Успешно отправлено ежемесячных отчетов для {len(pairs)} пар.")
