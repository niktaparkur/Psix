import io
from datetime import timedelta
from typing import Optional

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment

from apps.bot.models import VKUser, DailyRecord
from apps.bot.services.access_service import AccessService
from apps.bot.utils.string_utils import get_string


def check_and_update_export_limit(user: VKUser) -> tuple[bool, str]:
    if not AccessService.is_user_active(user):
        return False, get_string("errors.subscription_required_for_export")

    access = AccessService.get_access_object(user)
    if not access:
        return False, get_string("errors.subscription_required_for_export")

    now = timezone.now()
    if access.last_export_at and (now - access.last_export_at < timedelta(days=7)):
        local_time = timezone.localtime(access.last_export_at + timedelta(days=7))
        available_at = local_time.strftime("%d.%m.%Y в %H:%M")
        return False, get_string("errors.export_rate_limit", available_at=available_at)

    access.last_export_at = now
    access.save(update_fields=["last_export_at"])
    return True, ""


def generate_excel_report_for_user(
    user: VKUser, partner: Optional[VKUser], days: int
) -> io.BytesIO:
    wb = Workbook()
    ws = wb.active
    ws.title = "История отношений"

    headers = ["Дата", "Время (МСК)", "Тип", "Автор", "Описание"]
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal="center")

    user_ids = [user.vk_id]
    if partner:
        user_ids.append(partner.vk_id)

    records = DailyRecord.objects.filter(user_id__in=user_ids).order_by("created_at")
    if days > 0:
        start_date = timezone.now() - timedelta(days=days)
        records = records.filter(created_at__gte=start_date)

    for record in records:
        local_created_at = timezone.localtime(record.created_at)
        record_type_display = record.get_record_type_display()
        author_name = f"{record.user.first_name} {record.user.last_name}"

        ws.append(
            [
                local_created_at.strftime("%Y-%m-%d"),
                local_created_at.strftime("%H:%M:%S"),
                record_type_display,
                author_name,
                record.description,
            ]
        )

    ws.column_dimensions["A"].width = 12
    ws.column_dimensions["B"].width = 12
    ws.column_dimensions["C"].width = 22
    ws.column_dimensions["D"].width = 30
    ws.column_dimensions["E"].width = 70

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer
