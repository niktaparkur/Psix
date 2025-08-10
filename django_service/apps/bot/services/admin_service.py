from datetime import timedelta
from django.utils import timezone
from apps.bot.models import VKUser, Pair, DailyRecord
from apps.bot.models import Access


def get_all_user_ids() -> list[int]:
    return list(VKUser.objects.values_list("vk_id", flat=True))


def get_system_statistics() -> dict[str, int]:
    today = timezone.now().date()
    week_ago = today - timedelta(days=7)

    total_users = VKUser.objects.count()
    new_today = VKUser.objects.filter(created_at__date=today).count()
    new_week = VKUser.objects.filter(created_at__gte=week_ago).count()

    active_pairs = Pair.objects.filter(status=Pair.Status.ACTIVE).count()
    total_records = DailyRecord.objects.count()

    active_subscriptions = Access.objects.filter(expires_at__gte=today).count()

    return {
        "total_users": total_users,
        "new_today": new_today,
        "new_week": new_week,
        "active_pairs": active_pairs,
        "total_records": total_records,
        "active_subscriptions": active_subscriptions,
    }
