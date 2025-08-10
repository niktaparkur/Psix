from typing import Optional
from apps.bot.models import VKUser, Pair
from apps.bot.utils.string_utils import get_string


def format_settings_menu_text(user: VKUser, pair: Optional[Pair]) -> str:
    gender_map = {
        VKUser.Gender.MALE: get_string("keyboards.male"),
        VKUser.Gender.FEMALE: get_string("keyboards.female"),
        VKUser.Gender.NOT_SPECIFIED: "Не указан",
    }

    if pair:
        partner = pair.inviter if pair.receiver == user else pair.receiver
        partner_link = f"[id{partner.vk_id}|{partner.first_name} {partner.last_name}]"
        anniversary_str = (
            pair.anniversary_date.strftime("%d.%m.%Y")
            if pair.anniversary_date
            else "Не указана"
        )
        partner_status_line = get_string(
            "menus.settings_partner_info",
            partner_link=partner_link,
            anniversary_date=anniversary_str,
        )
    else:
        partner_status_line = get_string("menus.settings_no_partner_info")

    return get_string(
        "menus.settings",
        first_name=user.first_name,
        last_name=user.last_name,
        gender=gender_map.get(user.gender, "Не указан"),
        birthday=user.birthday.strftime("%d.%m.%Y") if user.birthday else "Не указана",
        partner_status=partner_status_line,
    )
