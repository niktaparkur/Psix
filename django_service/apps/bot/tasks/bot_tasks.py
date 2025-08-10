import logging
from celery import shared_task
from apps.bot.handlers import fsm_handler

logger = logging.getLogger(__name__)


@shared_task(name="process_bot_event")
def process_bot_event_task(payload: dict):
    try:
        fsm_handler.process_event(payload)
    except Exception as e:
        logger.critical(
            f"Критическая ошибка при обработке события БОТА: {e}\nPayload: {payload}",
            exc_info=True,
        )


@shared_task(name="process_monetization_event")
def process_monetization_event_task(event_type: str, payload: dict):
    try:
        fsm_handler.process_event(payload, event_type_override=event_type)
    except Exception as e:
        logger.critical(
            f"Критическая ошибка при обработке события МОНЕТИЗАЦИИ: {e}\nPayload: {payload}",
            exc_info=True,
        )
