from datetime import timedelta
from django.utils import timezone
from apps.bot.models import VKUser, DailyRecord

RECORDS_PER_DAY_LIMIT = 15


def _check_daily_limit(user: VKUser) -> bool:
    time_threshold = timezone.now() - timedelta(days=1)
    records_count = DailyRecord.objects.filter(
        user=user, created_at__gte=time_threshold
    ).count()
    return records_count < RECORDS_PER_DAY_LIMIT


class RecordService:
    @staticmethod
    def add_record(
        user: VKUser, record_type: str, description: str
    ) -> tuple[bool, str]:
        if not _check_daily_limit(user):
            return False, "errors.daily_limit_exceeded"

        if len(description) > 1000:
            description = description[:1000]

        DailyRecord.objects.create(
            user=user, record_type=record_type, description=description
        )
        return True, "feedback.record_added"
