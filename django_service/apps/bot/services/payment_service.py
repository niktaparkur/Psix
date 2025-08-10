import logging
from datetime import timedelta, date
from typing import Optional

from django.utils import timezone
from apps.bot.models import VKUser
from apps.bot.models import Access

logger = logging.getLogger(__name__)


def _grant_access_db(user: VKUser, source: Access.Source, days: int) -> date:
    access, created = Access.objects.get_or_create(
        user=user, defaults={"source": source}
    )

    today = timezone.now().date()
    start_date = (
        access.expires_at if access.expires_at and access.expires_at > today else today
    )

    new_expiry_date = start_date + timedelta(days=days)

    access.expires_at = new_expiry_date
    access.source = source
    access.save()

    logger.info(
        f"Доступ для пользователя {user.vk_id} продлен до {access.expires_at} через '{source}'."
    )
    return access.expires_at


def _revoke_access_db(user: VKUser):
    updated_count = Access.objects.filter(user=user).update(expires_at=None)
    if updated_count > 0:
        logger.info(f"Доступ для пользователя {user.vk_id} был отозван.")


class PaymentService:
    @staticmethod
    def grant_access(
        user_id: int, source: Access.Source, days: int = 30
    ) -> Optional[date]:
        try:
            user = VKUser.objects.get(vk_id=user_id)
            return _grant_access_db(user, source, days)
        except VKUser.DoesNotExist:
            logger.error(
                f"Попытка предоставить доступ несуществующему пользователю {user_id}"
            )
            return None

    @staticmethod
    def revoke_access(user_id: int):
        try:
            user = VKUser.objects.get(vk_id=user_id)
            _revoke_access_db(user)
        except VKUser.DoesNotExist:
            logger.warning(
                f"Попытка отозвать доступ у несуществующего пользователя {user_id}"
            )
