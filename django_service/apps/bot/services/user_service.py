import logging
from typing import Tuple, Optional
from apps.bot.models import VKUser
from apps.bot.utils.vk_client import VKClient
from apps.bot.utils.validation import validate_and_parse_date

logger = logging.getLogger(__name__)


class UserService:
    @staticmethod
    def register_or_get_user(
        user_id: int, vk: VKClient
    ) -> Tuple[Optional[VKUser], bool]:
        try:
            user, created = VKUser.objects.get_or_create(vk_id=user_id)

            if created:
                logger.info(f"Регистрируется новый пользователь с ID: {user_id}")
                try:
                    user_info_list = vk.get_users(
                        user_ids=[user_id],
                        fields=["first_name", "last_name", "sex", "bdate"],
                    )
                    if not user_info_list:
                        logger.error(
                            f"VK API не вернул данные для нового пользователя {user_id}."
                        )
                        return user, created

                    user_info = user_info_list[0]
                    user.first_name = user_info.first_name
                    user.last_name = user_info.last_name

                    if user_info.sex == 1:
                        user.gender = VKUser.Gender.FEMALE
                    elif user_info.sex == 2:
                        user.gender = VKUser.Gender.MALE

                    if user_info.bdate and len(user_info.bdate.split(".")) == 3:
                        user.birthday = validate_and_parse_date(user_info.bdate)

                    user.save()
                    logger.info(
                        f"Профиль для пользователя {user_id} ({user.first_name}) успешно заполнен из VK."
                    )

                except Exception as e:
                    logger.error(
                        f"Ошибка при получении данных из VK для нового пользователя {user_id}: {e}",
                        exc_info=True,
                    )

            return user, created

        except Exception as e:
            logger.critical(
                f"Критическая ошибка в register_or_get_user для ID {user_id}: {e}",
                exc_info=True,
            )
            return None, False
