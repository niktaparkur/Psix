from datetime import date
from django.utils import timezone
from scipy.stats import percentileofscore
from apps.bot.models import VKUser, DailyRecord, Pair
from apps.bot.services import pair_service
from apps.bot.utils.string_utils import get_string


def _format_records_for_report(records: list[DailyRecord], header_key: str) -> str:
    if not records:
        return ""

    report_lines = [f"\n{get_string(header_key)}"]
    for record in records:
        report_lines.append(f"— {record.description.strip()}")

    return "\n".join(report_lines)


class ReportingService:
    @staticmethod
    def get_daily_report(user: VKUser) -> str:
        today = timezone.now().date()
        pair = pair_service.find_active_pair(user)
        if not pair:
            return get_string("reports.no_partner_for_report")

        partner = pair.inviter if pair.receiver == user else pair.receiver

        all_today_records = list(
            DailyRecord.objects.filter(
                user__in=[user, partner], created_at__date=today
            ).order_by("created_at")
        )

        if not all_today_records:
            return get_string(
                "reports.daily_header_no_records", date=today.strftime("%d.%m.%Y")
            )

        good_deeds = sum(
            1
            for r in all_today_records
            if r.record_type == DailyRecord.RecordType.GOOD_DEED
        )
        daily_score = (good_deeds / len(all_today_records)) * 5.0

        report_text = get_string(
            "reports.daily_header",
            date=today.strftime("%d.%m.%Y"),
            daily_score=f"{daily_score:.1f}",
        )

        user_records = [r for r in all_today_records if r.user == user]
        partner_records = [r for r in all_today_records if r.user == partner]

        report_text += f"\n\n{get_string('reports.your_records_header')}"
        user_good_deeds = _format_records_for_report(
            [r for r in user_records if r.record_type == "good"],
            "reports.good_deeds_subheader",
        )
        user_bad_deeds = _format_records_for_report(
            [r for r in user_records if r.record_type == "bad"],
            "reports.bad_deeds_subheader",
        )
        report_text += user_good_deeds + user_bad_deeds
        if not (user_good_deeds or user_bad_deeds):
            report_text += f"\n{get_string('reports.no_records_today_user')}"

        report_text += f"\n\n{get_string('reports.partner_records_header', partner_name=partner.first_name)}"
        partner_good_deeds = _format_records_for_report(
            [r for r in partner_records if r.record_type == "good"],
            "reports.good_deeds_subheader",
        )
        partner_bad_deeds = _format_records_for_report(
            [r for r in partner_records if r.record_type == "bad"],
            "reports.bad_deeds_subheader",
        )
        report_text += partner_good_deeds + partner_bad_deeds
        if not (partner_good_deeds or partner_bad_deeds):
            report_text += f"\n{get_string('reports.no_records_today_partner')}"

        return report_text

    @staticmethod
    def get_all_active_pairs_with_ratings() -> tuple[list[Pair], list[float]]:
        pairs = list(
            Pair.objects.filter(status=Pair.Status.ACTIVE).select_related(
                "inviter", "receiver"
            )
        )
        ratings = [p.current_rating for p in pairs]
        return pairs, ratings

    @staticmethod
    def calculate_percentile_rank(pair_rating: float, all_ratings: list[float]) -> int:
        if not all_ratings:
            return 100
        percentile = percentileofscore(all_ratings, pair_rating, kind="weak")
        return int(percentile)
