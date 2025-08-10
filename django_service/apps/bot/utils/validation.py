from datetime import datetime, date
from typing import Optional


def parse_vk_link(link: str) -> Optional[str]:
    link = link.strip()
    if not link:
        return None

    if "vk.com/" in link:
        screen_name = link.split("/")[-1]
        return screen_name.split("?")[0] or None

    if " " not in link and "/" not in link:
        return link

    return None


def validate_and_parse_date(date_str: str) -> Optional[date]:
    try:
        parsed_date = datetime.strptime(date_str.strip(), "%d.%m.%Y").date()
        current_year = date.today().year

        if not (current_year - 100 < parsed_date.year <= current_year):
            return None

        return parsed_date
    except (ValueError, TypeError):
        return None
