from vk_api.keyboard import VkKeyboard, VkKeyboardColor
from apps.bot.utils.string_utils import get_string


def get_main_menu_keyboard(has_pair: bool) -> str:
    keyboard = VkKeyboard(inline=True)
    if has_pair:
        keyboard.add_callback_button(
            get_string("keyboards.good_deed"),
            payload={"command": "start_fsm", "state": "adding_good_deed"},
        )
        keyboard.add_callback_button(
            get_string("keyboards.bad_deed"),
            color=VkKeyboardColor.NEGATIVE,
            payload={"command": "start_fsm", "state": "adding_bad_deed"},
        )
        keyboard.add_line()
        keyboard.add_callback_button(
            get_string("keyboards.daily_report"), payload={"command": "show_report"}
        )
    else:
        keyboard.add_callback_button(
            get_string("keyboards.settings_invite"),
            color=VkKeyboardColor.POSITIVE,
            payload={"command": "start_fsm", "state": "inviting_partner"},
        )
        keyboard.add_callback_button(
            get_string("keyboards.rules"),
            color=VkKeyboardColor.SECONDARY,
            payload={"command": "show_rules"},
        )

    keyboard.add_line()
    keyboard.add_callback_button(
        get_string("keyboards.settings"),
        color=VkKeyboardColor.PRIMARY,
        payload={"command": "open_menu", "menu_name": "settings"},
    )
    return keyboard.get_keyboard()


def get_settings_keyboard(has_pair: bool) -> str:
    keyboard = VkKeyboard(inline=True)
    keyboard.add_callback_button(
        get_string("keyboards.settings_gender"),
        payload={"command": "start_fsm", "state": "waiting_for_gender"},
    )
    keyboard.add_callback_button(
        get_string("keyboards.settings_birthday"),
        payload={"command": "start_fsm", "state": "waiting_for_birthday"},
    )
    keyboard.add_line()
    if has_pair:
        keyboard.add_callback_button(
            get_string("keyboards.settings_anniversary"),
            payload={"command": "start_fsm", "state": "waiting_for_anniversary"},
        )
        keyboard.add_line()
        keyboard.add_callback_button(
            get_string("keyboards.settings_unlink"),
            color=VkKeyboardColor.NEGATIVE,
            payload={"command": "confirm_unlink"},
        )

    keyboard.add_callback_button(
        get_string("keyboards.export_data"),
        payload={"command": "start_fsm", "state": "exporting_data"},
    )
    keyboard.add_line()
    keyboard.add_callback_button(
        get_string("keyboards.back_button"),
        color=VkKeyboardColor.SECONDARY,
        payload={"command": "open_menu", "menu_name": "main_menu"},
    )
    return keyboard.get_keyboard()


def get_gender_keyboard() -> str:
    keyboard = VkKeyboard(inline=True)
    keyboard.add_callback_button(
        get_string("keyboards.male"),
        payload={"command": "set_gender", "gender": "male"},
    )
    keyboard.add_callback_button(
        get_string("keyboards.female"),
        payload={"command": "set_gender", "gender": "female"},
    )
    keyboard.add_line()
    keyboard.add_callback_button(
        get_string("keyboards.back_button"),
        color=VkKeyboardColor.SECONDARY,
        payload={"command": "open_menu", "menu_name": "settings"},
    )
    return keyboard.get_keyboard()


def get_invite_confirmation_keyboard(pair_id: int) -> str:
    keyboard = VkKeyboard(inline=True)
    keyboard.add_callback_button(
        get_string("keyboards.accept_invite"),
        color=VkKeyboardColor.POSITIVE,
        payload={"command": "accept_invite", "pair_id": pair_id},
    )
    keyboard.add_callback_button(
        get_string("keyboards.decline_invite"),
        color=VkKeyboardColor.NEGATIVE,
        payload={"command": "decline_invite", "pair_id": pair_id},
    )
    keyboard.add_line()
    keyboard.add_callback_button(
        get_string("keyboards.decline_and_block"),
        color=VkKeyboardColor.SECONDARY,
        payload={"command": "decline_and_block_invite", "pair_id": pair_id},
    )
    return keyboard.get_keyboard()


def get_unlink_confirmation_keyboard(pair_id: int) -> str:
    keyboard = VkKeyboard(inline=True)
    keyboard.add_callback_button(
        get_string("keyboards.confirm_unlink_button"),
        color=VkKeyboardColor.NEGATIVE,
        payload={"command": "confirm_unlink_action", "pair_id": pair_id},
    )
    keyboard.add_callback_button(
        get_string("keyboards.cancel_unlink_button"),
        color=VkKeyboardColor.SECONDARY,
        payload={"command": "open_menu", "menu_name": "settings"},
    )
    return keyboard.get_keyboard()


def get_export_period_keyboard() -> str:
    keyboard = VkKeyboard(inline=True)
    keyboard.add_callback_button(
        "Месяц", payload={"command": "select_export_period", "period_days": 30}
    )
    keyboard.add_callback_button(
        "Полгода", payload={"command": "select_export_period", "period_days": 182}
    )
    keyboard.add_line()
    keyboard.add_callback_button(
        "Год", payload={"command": "select_export_period", "period_days": 365}
    )
    keyboard.add_callback_button(
        "Всё время", payload={"command": "select_export_period", "period_days": 0}
    )
    keyboard.add_line()
    keyboard.add_callback_button(
        get_string("keyboards.back_button"),
        color=VkKeyboardColor.SECONDARY,
        payload={"command": "open_menu", "menu_name": "settings"},
    )
    return keyboard.get_keyboard()


def get_cancel_fsm_keyboard(back_to_menu: str = "main_menu") -> str:
    keyboard = VkKeyboard(inline=True)
    keyboard.add_callback_button(
        get_string("keyboards.back_button"),
        color=VkKeyboardColor.SECONDARY,
        payload={"command": "open_menu", "menu_name": back_to_menu},
    )
    return keyboard.get_keyboard()


def get_back_to_main_menu_keyboard() -> str:
    keyboard = VkKeyboard(inline=False, one_time=True)
    keyboard.add_button("Меню", color=VkKeyboardColor.PRIMARY)
    return keyboard.get_keyboard()
