import logging
from functools import lru_cache
from pathlib import Path
import yaml
from django.conf import settings

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_strings():
    file_path = Path(settings.BASE_DIR) / "apps" / "bot" / "strings.yml"
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)
    except FileNotFoundError:
        logger.error(f"Файл со строками {file_path} не найден!")
        return {}
    except yaml.YAMLError as e:
        logger.error(f"Ошибка декодирования YAML-файла {file_path}: {e}")
        return {}


def get_string(key_path: str, **kwargs) -> str:
    keys = key_path.split(".")
    data = get_strings()

    temp_data = data
    for key in keys:
        if isinstance(temp_data, dict):
            temp_data = temp_data.get(key)
        else:
            logger.warning(f"Строка по ключу '{key_path}' не найдена.")
            return key_path

    if temp_data is None:
        logger.warning(f"Строка по ключу '{key_path}' не найдена.")
        return key_path

    if isinstance(temp_data, str):
        try:
            return temp_data.format(**kwargs) if kwargs else temp_data
        except KeyError as e:
            logger.error(
                f"Ошибка форматирования строки '{key_path}': отсутствует ключ {e}"
            )
            return temp_data
    else:
        return str(temp_data)
