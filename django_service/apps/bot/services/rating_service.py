import logging
from datetime import timedelta, datetime
from collections import defaultdict
from django.utils import timezone
from apps.bot.models import Pair, DailyRecord

logger = logging.getLogger(__name__)

RATING_SMOOTHING_FACTOR = 0.9  # Вес старого рейтинга
DAILY_SCORE_WEIGHT = 0.1  # Вес оценки за день
LOW_RATING_THRESHOLD = 2.0  # Порог для "низкого" рейтинга
LOW_RATING_STREAK_FOR_ADVICE = (
    5  # Количество дней с низким рейтингом для отправки совета
)


class RatingService:
    @staticmethod
    def _calculate_daily_scores(
        pairs: list[Pair], yesterday_start: datetime
    ) -> dict[int, float]:
        pair_map = {p.id: p for p in pairs}
        partner_ids = {p.inviter.vk_id for p in pairs} | {
            p.receiver.vk_id for p in pairs
        }

        recent_records = DailyRecord.objects.filter(
            user__vk_id__in=partner_ids, created_at__gte=yesterday_start
        ).values("user_id", "record_type")

        user_deeds = defaultdict(lambda: {"good": 0, "bad": 0})
        for record in recent_records:
            user_deeds[record["user_id"]][record["record_type"]] += 1

        daily_scores = {}
        for pair_id, pair in pair_map.items():
            inviter_deeds = user_deeds[pair.inviter.vk_id]
            receiver_deeds = user_deeds[pair.receiver.vk_id]

            total_good = inviter_deeds["good"] + receiver_deeds["good"]
            total_bad = inviter_deeds["bad"] + receiver_deeds["bad"]

            total_deeds = total_good + total_bad
            if total_deeds == 0:
                daily_scores[pair_id] = 5.0
            else:
                daily_scores[pair_id] = (total_good / total_deeds) * 5.0

        return daily_scores

    @staticmethod
    def update_all_pairs_ratings() -> list[Pair]:
        yesterday_start = timezone.now() - timedelta(days=1)
        active_pairs = list(
            Pair.objects.filter(status=Pair.Status.ACTIVE).select_related(
                "inviter", "receiver"
            )
        )

        if not active_pairs:
            logger.info("Нет активных пар для пересчета рейтинга.")
            return []

        daily_scores = RatingService._calculate_daily_scores(
            active_pairs, yesterday_start
        )

        pairs_to_update = []
        pairs_to_advise = []

        for pair in active_pairs:
            daily_score = daily_scores.get(pair.id, 5.0)

            pair.current_rating = (pair.current_rating * RATING_SMOOTHING_FACTOR) + (
                daily_score * DAILY_SCORE_WEIGHT
            )

            if pair.current_rating < LOW_RATING_THRESHOLD:
                pair.low_rating_streak += 1
            else:
                pair.low_rating_streak = 0

            pairs_to_update.append(pair)

            if pair.low_rating_streak >= LOW_RATING_STREAK_FOR_ADVICE:
                pairs_to_advise.append(pair)
                pair.low_rating_streak = 0

        if pairs_to_update:
            Pair.objects.bulk_update(
                pairs_to_update, ["current_rating", "low_rating_streak"]
            )
            logger.info(f"Успешно обновлены рейтинги для {len(pairs_to_update)} пар.")

        return pairs_to_advise
