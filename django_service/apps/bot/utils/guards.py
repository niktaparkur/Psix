import logging
from typing import Optional
from ..models import VKUser

logger = logging.getLogger(__name__)


def is_callback_valid(user_id: int, conversation_message_id: Optional[int]) -> bool:
    if not conversation_message_id:
        return False

    try:
        user = VKUser.objects.get(vk_id=user_id)
        if user.last_active_menu_id != conversation_message_id:
            logger.info(
                f"Отклонено нажатие на старую кнопку (cmid: {conversation_message_id}) для пользователя {user_id}."
            )
            return False
    except VKUser.DoesNotExist:
        return False

    return True
