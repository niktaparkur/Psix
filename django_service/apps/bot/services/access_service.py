from typing import Optional
from apps.bot.models import VKUser
from apps.bot.models import Access


class AccessService:
    @staticmethod
    def is_user_active(user: VKUser) -> bool:
        try:
            return user.access.is_active
        except Access.DoesNotExist:
            return False

    @staticmethod
    def get_access_object(user: VKUser) -> Optional[Access]:
        return Access.objects.filter(user=user).first()
