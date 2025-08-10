import logging
from typing import Optional

from .vk_client import VKClient, VKApiError
from ..models import VKUser

logger = logging.getLogger(__name__)


def _save_user_menu_id(user: VKUser, cmid: Optional[int]):
    if cmid is not None:
        user.last_active_menu_id = cmid
        user.save(update_fields=["last_active_menu_id"])
        logger.info(f"[User {user.vk_id}] Сохранен новый cmid: {cmid}")


class VKMessenger:
    def __init__(self, vk: VKClient):
        self._vk = vk

    def answer_event(self, event_id: str, user_id: int, peer_id: int):
        try:
            self._vk.send_message_event_answer(event_id, user_id, peer_id)
        except VKApiError as e:
            logger.warning(
                f"Не удалось отправить ответ на событие {event_id} для {user_id}: {e}"
            )

    def send_message(
        self,
        user: VKUser,
        text: str,
        keyboard: Optional[str] = None,
        attachment: Optional[str] = None,
    ):
        try:
            self._vk.send_message(
                peer_ids=[user.vk_id],
                message=text,
                keyboard=keyboard,
                attachment=attachment,
            )
        except VKApiError as e:
            logger.error(f"Не удалось отправить сообщение для {user.vk_id}: {e}")

    def send_menu(
        self, user: VKUser, text: str, keyboard: str, attachment: Optional[str] = None
    ):
        try:
            response = self._vk.send_message(
                peer_ids=[user.vk_id],
                message=text,
                keyboard=keyboard,
                attachment=attachment,
            )
            if (
                response
                and isinstance(response, list)
                and response[0].get("conversation_message_id")
            ):
                cmid = response[0]["conversation_message_id"]
                _save_user_menu_id(user, cmid)
            else:
                logger.warning(
                    f"Не удалось получить cmid для нового меню для {user.vk_id}"
                )
                _save_user_menu_id(user, None)
        except VKApiError as e:
            logger.error(f"Не удалось отправить меню для {user.vk_id}: {e}")
            _save_user_menu_id(user, None)

    def edit_message(self, user: VKUser, text: str, keyboard: str):
        if not user.last_active_menu_id:
            logger.info(
                f"Нет last_active_menu_id для {user.vk_id}. Отправляю новое меню."
            )
            self.send_menu(user, text, keyboard)
            return

        try:
            self._vk.edit_message(
                peer_id=user.vk_id,
                conversation_message_id=user.last_active_menu_id,
                message=text,
                keyboard=keyboard,
            )
            logger.info(
                f"[User {user.vk_id}] Меню (cmid: {user.last_active_menu_id}) отредактировано."
            )
        except VKApiError as e:
            if e.error_code in [909, 924]:
                logger.warning(
                    f"Не удалось отредактировать меню {user.last_active_menu_id} для {user.vk_id} (сообщение устарело): {e}. Отправляю новое."
                )
                self.send_menu(user, text, keyboard)
            else:
                logger.error(
                    f"Неизвестная ошибка при редактировании меню {user.last_active_menu_id} для {user.vk_id}: {e}"
                )
