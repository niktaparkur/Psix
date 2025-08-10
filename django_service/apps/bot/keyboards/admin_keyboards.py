from vk_api.keyboard import VkKeyboard, VkKeyboardColor
from apps.bot.utils.string_utils import get_string


def get_admin_panel_keyboard() -> str:
    keyboard = VkKeyboard(inline=True)
    keyboard.add_callback_button(
        get_string("keyboards.admin_get_stats"), payload={"command": "get_stats"}
    )
    keyboard.add_line()
    keyboard.add_callback_button(
        get_string("keyboards.admin_broadcast"),
        payload={"command": "start_fsm", "state": "waiting_for_broadcast_message"},
    )
    keyboard.add_callback_button(
        get_string("keyboards.admin_grant_access"),
        payload={"command": "start_fsm", "state": "granting_access_to_user"},
    )
    keyboard.add_line()
    keyboard.add_callback_button(
        "⬅️ Выйти из админки",
        color=VkKeyboardColor.SECONDARY,
        payload={"command": "open_menu", "menu_name": "main_menu"},
    )
    return keyboard.get_keyboard()
