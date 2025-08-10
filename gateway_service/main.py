import os
import logging
from fastapi import FastAPI, Request, Response, status, HTTPException
from celery import Celery
from dotenv import load_dotenv


load_dotenv()

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


app = FastAPI(title="VK Bot Gateway")

REDIS_URL = (
    f"redis://{os.getenv('REDIS_HOST', 'redis')}:{os.getenv('REDIS_PORT', '6379')}/0"
)
celery_app = Celery("gateway_tasks", broker=REDIS_URL)


VK_SECRET_KEY = os.getenv("VK_SECRET_KEY")
VK_CONFIRMATION_STRING = os.getenv("VK_CONFIRMATION_STRING")

if not VK_SECRET_KEY or not VK_CONFIRMATION_STRING:
    logger.error(
        "Переменные окружения VK_SECRET_KEY и VK_CONFIRMATION_STRING должны быть установлены."
    )


@app.get("/")
def read_root():
    return {"status": "Gateway service is running"}


@app.post("/webhooks/vk/")
async def vk_webhook(request: Request):
    try:
        data = await request.json()
    except Exception:
        logger.warning("Не удалось декодировать JSON из запроса от VK.")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON"
        )

    event_type = data.get("type")
    if not event_type:
        logger.warning("В запросе от VK отсутствует 'type'.")
        return Response(
            content="error: missing type", status_code=status.HTTP_400_BAD_REQUEST
        )

    if event_type != "confirmation":
        if data.get("secret") != VK_SECRET_KEY:
            logger.warning("Получен запрос с неверным secret key от VK.")
            return Response(
                content="error: invalid secret key",
                status_code=status.HTTP_403_FORBIDDEN,
            )

    if event_type == "confirmation":
        logger.info("Успешно обработан запрос на подтверждение адреса сервера.")
        return Response(content=VK_CONFIRMATION_STRING, media_type="text/plain")

    elif event_type in ["message_new", "message_event"]:
        celery_app.send_task("process_bot_event", args=[data])
        logger.info(f"Событие '{event_type}' отправлено в очередь `bot_events_queue`.")

    elif event_type in [
        "donut_subscription_create",
        "donut_subscription_prolonged",
        "donut_subscription_expired",
        "donut_subscription_cancelled",
    ]:
        celery_app.send_task("process_monetization_event", args=[event_type, data])
        logger.info(
            f"Событие '{event_type}' отправлено в очередь `monetization_events_queue`."
        )

    else:
        logger.info(f"Получено необрабатываемое событие от VK: {event_type}")

    return Response(content="ok", media_type="text/plain")
