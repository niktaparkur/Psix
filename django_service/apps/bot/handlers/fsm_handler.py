import logging
from datetime import date
from typing import Dict, Any, Optional

from django.conf import settings
from apps.bot.models import VKUser, Pair
from apps.bot.utils.vk_client import VKClient
from apps.bot.utils.vk_messenger import VKMessenger
from apps.bot.utils.string_utils import get_string
from apps.bot.utils.validation import validate_and_parse_date, parse_vk_link
from apps.bot.utils.formatters import format_settings_menu_text
from apps.bot.keyboards import user_keyboards, admin_keyboards
from apps.bot.services import (
    user_service,
    pair_service,
    record_service,
    reporting_service,
    export_service,
    payment_service,
    admin_service,
    block_service,
    access_service,
)
from apps.bot.tasks.export_tasks import generate_and_send_export_task
from apps.bot.tasks.broadcast_tasks import broadcast_message_task
from apps.bot.models import Access

logger = logging.getLogger(__name__)
interaction_logger = logging.getLogger("interaction")


# --- Вспомогательные функции ---


def _get_user(user_id: int) -> Optional[VKUser]:
    try:
        return VKUser.objects.get(vk_id=user_id)
    except VKUser.DoesNotExist:
        logger.warning(
            f"Попытка выполнить действие для несуществующего пользователя {user_id}"
        )
        return None


def _set_user_state(user: VKUser, state: Optional[str]):
    user.state = state
    user.save(update_fields=["state"])


# --- Обработчики FSM-состояний (ввод текста) ---


def _handle_birthday_input(user: VKUser, text: str, messenger: VKMessenger):
    _set_user_state(user, None)
    parsed_date = validate_and_parse_date(text)
    if parsed_date:
        user.birthday = parsed_date
        user.save(update_fields=["birthday"])
        feedback_text = get_string(
            "feedback.birthday_set", date=parsed_date.strftime("%d.%m.%Y")
        )
    else:
        feedback_text = get_string("errors.invalid_date_year")

    pair = pair_service.find_active_pair(user)
    settings_text = format_settings_menu_text(user, pair)
    keyboard = user_keyboards.get_settings_keyboard(has_pair=bool(pair))
    messenger.send_menu(user, f"{feedback_text}\n\n{settings_text}", keyboard)


def _handle_anniversary_input(user: VKUser, text: str, messenger: VKMessenger):
    _set_user_state(user, None)
    pair = pair_service.find_active_pair(user)
    parsed_date = validate_and_parse_date(text)
    if parsed_date and pair:
        pair.anniversary_date = parsed_date
        pair.save(update_fields=["anniversary_date"])
        feedback_text = get_string(
            "feedback.anniversary_set", date=parsed_date.strftime("%d.%m.%Y")
        )
    else:
        feedback_text = get_string("errors.invalid_date_year")

    settings_text = format_settings_menu_text(user, pair)
    keyboard = user_keyboards.get_settings_keyboard(has_pair=bool(pair))
    messenger.send_menu(user, f"{feedback_text}\n\n{settings_text}", keyboard)


def _handle_invite_input(user: VKUser, text: str, messenger: VKMessenger, vk: VKClient):
    _set_user_state(user, None)
    screen_name = parse_vk_link(text)
    keyboard = user_keyboards.get_settings_keyboard(has_pair=False)

    if not screen_name:
        messenger.send_menu(user, get_string("errors.invalid_link_format"), keyboard)
        return

    resolved_obj = vk.resolve_screen_name(screen_name)
    if not resolved_obj or resolved_obj.type != "user":
        messenger.send_menu(user, get_string("errors.user_not_found"), keyboard)
        return

    success, reason, target_user = pair_service.find_and_invite_partner(
        user, resolved_obj.object_id
    )
    if success and target_user:
        feedback_text = get_string(
            f"feedback.{reason}",
            first_name=target_user.first_name,
            last_name=target_user.last_name,
        )
        new_pair = Pair.objects.get(
            inviter=user, receiver=target_user, status=Pair.Status.PENDING
        )
        invite_text = get_string(
            "notifications.invite_received",
            inviter_name=f"{user.first_name} {user.last_name}",
        )
        invite_keyboard = user_keyboards.get_invite_confirmation_keyboard(new_pair.id)
        messenger.send_message(target_user, invite_text, invite_keyboard)
    else:
        feedback_text = get_string(f"errors.{reason}")

    messenger.send_menu(user, feedback_text, keyboard)


def _handle_record_input(user: VKUser, text: str, messenger: VKMessenger):
    record_type = "good" if user.state == "adding_good_deed" else "bad"
    _set_user_state(user, None)

    success, message_key = record_service.RecordService.add_record(
        user, record_type, text
    )
    feedback_text = get_string(message_key)
    pair = pair_service.find_active_pair(user)
    messenger.send_menu(
        user, feedback_text, user_keyboards.get_main_menu_keyboard(bool(pair))
    )

    if success and pair:
        partner = pair.inviter if pair.receiver == user else pair.receiver
        notif_key = (
            "notifications.partner_new_good_deed"
            if record_type == "good"
            else "notifications.partner_new_bad_deed"
        )
        notif_text = get_string(
            notif_key, partner_name=user.first_name, description=text
        )
        messenger.send_message(
            partner, notif_text, user_keyboards.get_back_to_main_menu_keyboard()
        )


# --- Обработчики команд (нажатия на кнопки) ---


def _handle_accept_invite(
    user: VKUser, payload: Dict[str, Any], messenger: VKMessenger
):
    pair_id = payload.get("pair_id")
    if not isinstance(pair_id, int):
        return

    status, reason, pair_obj, cancelled_invites, history_restored = (
        pair_service.accept_invite(user, pair_id)
    )
    if status == "ok" and pair_obj:
        inviter, receiver = pair_obj.inviter, pair_obj.receiver
        messenger.edit_message(
            receiver,
            get_string(
                "notifications.invite_accepted_for_receiver",
                inviter_name=f"{inviter.first_name} {inviter.last_name}",
            ),
            user_keyboards.get_main_menu_keyboard(True),
        )
        if history_restored:
            history_msg = get_string("notifications.history_restored")
            messenger.send_message(receiver, history_msg)
            messenger.send_message(inviter, history_msg)
        messenger.send_message(
            inviter,
            get_string(
                "notifications.invite_accepted_for_inviter",
                receiver_name=f"{receiver.first_name} {receiver.last_name}",
            ),
            user_keyboards.get_main_menu_keyboard(True),
        )

        for cancelled in cancelled_invites:
            messenger.send_message(
                cancelled["notify_user"],
                get_string(
                    "notifications.invite_cancelled_due_to_pairing",
                    user_name=cancelled["partner_name"],
                ),
                user_keyboards.get_back_to_main_menu_keyboard(),
            )
        interaction_logger.info(f"Пара создана: {inviter.vk_id} и {receiver.vk_id}.")
    else:
        logger.warning(
            f"Ошибка при принятии приглашения {pair_id} пользователем {user.vk_id}: {reason}"
        )
        # Можно отправить пользователю сообщение об ошибке, если это необходимо


# --- Маршрутизаторы ---

FSM_HANDLERS = {
    "waiting_for_birthday": _handle_birthday_input,
    "waiting_for_anniversary": _handle_anniversary_input,
    "adding_good_deed": _handle_record_input,
    "adding_bad_deed": _handle_record_input,
}


def _route_fsm_text_input(
    user: VKUser, text: str, messenger: VKMessenger, vk: VKClient
):
    """Маршрутизирует текстовый ввод в зависимости от состояния FSM."""
    state = user.state
    handler = FSM_HANDLERS.get(state)
    if handler:
        handler(user, text, messenger)
    elif state == "inviting_partner":  # Этот хендлер требует `vk`
        _handle_invite_input(user, text, messenger, vk)
    elif state == "waiting_for_broadcast_message":
        broadcast_message_task.delay(text)
        _set_user_state(user, None)
        messenger.send_menu(
            user,
            get_string("feedback.broadcast_started"),
            admin_keyboards.get_admin_panel_keyboard(),
        )
    elif state == "granting_access_to_user":
        try:
            user_id_str, days_str = text.split()
            user_id, days = int(user_id_str), int(days_str)
            expiry_date = payment_service.PaymentService.grant_access(
                user_id, source=Access.Source.GRANT, days=days
            )
            feedback_text = (
                get_string(
                    "feedback.access_granted_by_admin", user_id=user_id, days=days
                )
                if expiry_date
                else get_string("feedback.user_not_found_for_grant", user_id=user_id)
            )
        except (ValueError, TypeError):
            feedback_text = "Неверный формат. Пример: 12345 30"
        _set_user_state(user, None)
        messenger.send_menu(
            user, feedback_text, admin_keyboards.get_admin_panel_keyboard()
        )
    else:
        _set_user_state(user, None)
        pair = pair_service.find_active_pair(user)
        messenger.send_menu(
            user, "Ввод отменен.", user_keyboards.get_main_menu_keyboard(bool(pair))
        )


def _route_command(
    command: str, user: VKUser, payload: Dict[str, Any], messenger: VKMessenger
):
    """Маршрутизирует команду от кнопки."""
    pair = pair_service.find_active_pair(user)
    has_pair = bool(pair)

    if command == "open_menu":
        menu_name = payload.get("menu_name", "main_menu")
        if menu_name == "main_menu":
            text = get_string("welcome.existing_user")
            keyboard = user_keyboards.get_main_menu_keyboard(has_pair)
        elif menu_name == "settings":
            text = format_settings_menu_text(user, pair)
            keyboard = user_keyboards.get_settings_keyboard(has_pair)
        elif menu_name == "admin_panel" and user.vk_id == settings.ADMIN_ID:
            text = get_string("menus.admin_panel")
            keyboard = admin_keyboards.get_admin_panel_keyboard()
        else:
            text, keyboard = get_string(
                "welcome.existing_user"
            ), user_keyboards.get_main_menu_keyboard(has_pair)
        messenger.edit_message(user, text, keyboard)

    elif command == "start_fsm":
        state = payload.get("state")
        if state == "exporting_data":
            can_export, reason = export_service.check_and_update_export_limit(user)
            if can_export:
                text, keyboard = (
                    get_string("menus.export_data_prompt"),
                    user_keyboards.get_export_period_keyboard(),
                )
            else:
                text, keyboard = reason, user_keyboards.get_settings_keyboard(has_pair)
            _set_user_state(user, "exporting_data" if can_export else None)
            messenger.edit_message(user, text, keyboard)
        else:
            prompt_map = {
                "waiting_for_gender": "gender_select",
                "waiting_for_birthday": "birthday_prompt",
                "waiting_for_anniversary": "anniversary_prompt",
                "inviting_partner": "invite_prompt",
                "adding_good_deed": "add_good_deed_prompt",
                "adding_bad_deed": "add_bad_deed_prompt",
                "waiting_for_broadcast_message": "broadcast_prompt",
                "granting_access_to_user": "grant_access_prompt",
            }
            prompt_key = prompt_map.get(state)
            if prompt_key:
                _set_user_state(user, state)
                text = get_string(f"menus.{prompt_key}")
                keyboard = (
                    user_keyboards.get_gender_keyboard()
                    if state == "waiting_for_gender"
                    else user_keyboards.get_cancel_fsm_keyboard("settings")
                )
                messenger.edit_message(user, text, keyboard)

    elif command == "show_report":
        report_text = reporting_service.ReportingService.get_daily_report(user)
        messenger.edit_message(
            user, report_text, user_keyboards.get_main_menu_keyboard(True)
        )

    elif command == "show_rules":
        messenger.edit_message(
            user,
            get_string("menus.rules"),
            user_keyboards.get_main_menu_keyboard(False),
        )

    elif command == "get_stats" and user.vk_id == settings.ADMIN_ID:
        stats = admin_service.get_system_statistics()
        text = f"📊 Статистика Бота:\n\n— Всего пользователей: {stats['total_users']}\n— Новых за сегодня: {stats['new_today']}\n— Новых за неделю: {stats['new_week']}\n\n— Активных пар: {stats['active_pairs']}\n— Всего записей: {stats['total_records']}\n— Активных подписок: {stats['active_subscriptions']}"
        messenger.edit_message(user, text, admin_keyboards.get_admin_panel_keyboard())

    elif command == "set_gender":
        gender = payload.get("gender")
        if gender in [VKUser.Gender.MALE, VKUser.Gender.FEMALE]:
            user.gender = gender
            user.save(update_fields=["gender"])
            _set_user_state(user, None)
            gender_str = (
                get_string("keyboards.male")
                if gender == "male"
                else get_string("keyboards.female")
            )
            text = get_string("feedback.gender_set", gender=gender_str)
            settings_text = format_settings_menu_text(user, pair)
            messenger.edit_message(
                user,
                f"{text}\n\n{settings_text}",
                user_keyboards.get_settings_keyboard(has_pair),
            )

    elif command == "confirm_unlink" and pair:
        partner = pair.inviter if pair.receiver == user else pair.receiver
        text = get_string(
            "confirmations.unlink_partner",
            partner_name=f"{partner.first_name} {partner.last_name}",
        )
        keyboard = user_keyboards.get_unlink_confirmation_keyboard(pair.id)
        messenger.edit_message(user, text, keyboard)

    elif command == "confirm_unlink_action":
        pair_id = payload.get("pair_id")
        if not isinstance(pair_id, int):
            return
        status, reason, partner = pair_service.unlink_pair(user, pair_id)
        if status == "ok" and partner:
            messenger.send_message(
                user,
                get_string(
                    "notifications.unlink_successful_for_initiator",
                    partner_name=f"{partner.first_name} {partner.last_name}",
                ),
                user_keyboards.get_main_menu_keyboard(False),
            )
            messenger.send_message(
                partner,
                get_string(
                    "notifications.unlink_notification_for_partner",
                    initiator_name=f"{user.first_name} {user.last_name}",
                ),
                user_keyboards.get_back_to_main_menu_keyboard(),
            )

    elif command == "accept_invite":
        _handle_accept_invite(user, payload, messenger)

    elif command == "decline_invite":
        pair_id = payload.get("pair_id")
        if not isinstance(pair_id, int):
            return
        status, reason, inviter = pair_service.decline_invite(user, pair_id)
        if status == "ok" and inviter:
            messenger.edit_message(
                user,
                get_string(
                    "notifications.invite_declined_for_receiver",
                    inviter_name=f"{inviter.first_name} {inviter.last_name}",
                ),
                user_keyboards.get_main_menu_keyboard(False),
            )
            messenger.send_message(
                inviter,
                get_string(
                    "notifications.invite_declined_for_inviter",
                    receiver_name=f"{user.first_name} {user.last_name}",
                ),
                user_keyboards.get_back_to_main_menu_keyboard(),
            )

    elif command == "decline_and_block_invite":
        pair_id = payload.get("pair_id")
        if not isinstance(pair_id, int):
            return
        status, reason, inviter = pair_service.decline_and_block_invite(user, pair_id)
        if status == "ok" and inviter:
            messenger.edit_message(
                user,
                get_string(
                    "feedback.invite_declined_and_blocked",
                    inviter_name=f"{inviter.first_name} {inviter.last_name}",
                ),
                user_keyboards.get_main_menu_keyboard(False),
            )
            messenger.send_message(
                inviter,
                get_string(
                    "notifications.invite_declined_for_inviter",
                    receiver_name=f"{user.first_name} {user.last_name}",
                ),
                user_keyboards.get_back_to_main_menu_keyboard(),
            )

    elif command == "select_export_period":
        period_days = payload.get("period_days")
        if isinstance(period_days, int):
            generate_and_send_export_task.delay(user.vk_id, period_days)
            messenger.edit_message(
                user,
                get_string("menus.export_in_progress"),
                user_keyboards.get_main_menu_keyboard(True),
            )


# --- Основные обработчики событий ---


def _handle_message_new(payload: Dict[str, Any], messenger: VKMessenger, vk: VKClient):
    """Обрабатывает входящее сообщение."""
    msg = payload.get("object", {}).get("message", {})
    user_id = msg.get("from_id")
    text = msg.get("text", "").strip().lower()
    if not user_id or user_id < 0:
        return

    user, created = user_service.UserService.register_or_get_user(user_id, vk)
    if not user:
        return
    if created:
        interaction_logger.info(
            f"Новый пользователь зарегистрирован: {user.vk_id} ({user.first_name})"
        )

    if text == "/admin" and user.vk_id == settings.ADMIN_ID:
        _set_user_state(user, None)
        messenger.send_menu(
            user,
            get_string("menus.admin_panel"),
            admin_keyboards.get_admin_panel_keyboard(),
        )
        return

    if text in ["начать", "/start", "меню", "главное меню"]:
        _set_user_state(user, None)
        pair = pair_service.find_active_pair(user)
        messenger.send_menu(
            user,
            get_string("welcome.existing_user"),
            user_keyboards.get_main_menu_keyboard(bool(pair)),
        )
        return

    if user.state:
        _route_fsm_text_input(user, msg.get("text", "").strip(), messenger, vk)
        return

    pair = pair_service.find_active_pair(user)
    messenger.send_menu(
        user, "Выберите действие:", user_keyboards.get_main_menu_keyboard(bool(pair))
    )


def _handle_message_event(payload: Dict[str, Any], messenger: VKMessenger):
    """Обрабатывает нажатие на callback-кнопку."""
    event = payload.get("object", {})
    user_id = event.get("user_id")
    if not user_id:
        return

    user = _get_user(user_id)
    if not user:
        return

    callback_payload = event.get("payload", {})
    command = callback_payload.get("command")
    if not command:
        return

    _route_command(command, user, callback_payload, messenger)


def _handle_monetization_event(
    event_type: str, payload: Dict[str, Any], messenger: VKMessenger
):
    """Обрабатывает события VK Donut."""
    user_id = payload.get("object", {}).get("user_id")
    if not user_id:
        return

    user = _get_user(user_id)
    if not user:
        return

    if event_type in ["donut_subscription_create", "donut_subscription_prolonged"]:
        expiry_date = payment_service.PaymentService.grant_access(
            user_id, source=Access.Source.VK_DONUT, days=30
        )
        if expiry_date:
            pair = pair_service.find_active_pair(user)
            messenger.send_message(
                user,
                get_string(
                    "notifications.access_granted",
                    expiry_date=expiry_date.strftime("%d.%m.%Y"),
                ),
                user_keyboards.get_main_menu_keyboard(bool(pair)),
            )
    elif event_type in ["donut_subscription_expired", "donut_subscription_cancelled"]:
        payment_service.PaymentService.revoke_access(user_id)
        pair = pair_service.find_active_pair(user)
        messenger.send_message(
            user,
            get_string("notifications.access_revoked"),
            user_keyboards.get_main_menu_keyboard(bool(pair)),
        )


# --- Точка входа, вызываемая из Celery ---


def process_event(payload: dict, event_type_override: Optional[str] = None):
    """
    Главная синхронная функция, обрабатывающая все события, поступающие от gateway.
    """
    event_type = event_type_override or payload.get("type")
    if not isinstance(event_type, str):
        logger.warning(f"Не удалось определить тип события в payload: {payload}")
        return

    # Инициализируем клиенты здесь, чтобы они были актуальны для каждого события
    vk = VKClient(token=settings.VK_GROUP_TOKEN)
    messenger = VKMessenger(vk)

    if event_type == "message_new":
        _handle_message_new(payload, messenger, vk)
    elif event_type == "message_event":
        _handle_message_event(payload, messenger)
    else:
        _handle_monetization_event(event_type, payload, messenger)
