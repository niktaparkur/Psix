# --- Этап 1: Сборка зависимостей ---
FROM python:3.11-slim as builder

# Устанавливаем системные зависимости, необходимые для сборки python-пакетов
RUN apt-get update \
    && apt-get install -y --no-install-recommends pkg-config gcc default-libmysqlclient-dev \
    && rm -rf /var/lib/apt/lists/*

# Создаем виртуальное окружение
ENV VIRTUAL_ENV=/opt/venv
RUN python -m venv $VIRTUAL_ENV
ENV PATH="$VIRTUAL_ENV/bin:$PATH"

# Устанавливаем python-зависимости
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt


# --- Этап 2: Финальный образ ---
FROM python:3.11-slim

# Создаем пользователя без root-прав для безопасности
RUN groupadd -r django-user && useradd -r -g django-user django-user

# Устанавливаем только рантайм-зависимости
RUN apt-get update \
    && apt-get install -y --no-install-recommends default-libmysqlclient-dev \
    && rm -rf /var/lib/apt/lists/*

# Копируем виртуальное окружение из builder-а
COPY --from=builder /opt/venv /opt/venv

# Устанавливаем рабочую директорию и копируем код приложения
WORKDIR /app
COPY . .

# Копируем и делаем исполняемым entrypoint-скрипт
COPY ./entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh

# Меняем владельца всех файлов на нашего пользователя
RUN chown -R django-user:django-user /app

# Устанавливаем путь к venv и переключаемся на пользователя
ENV PATH="/opt/venv/bin:$PATH"
USER django-user

# Команда для запуска (CMD) будет предоставлена через docker-compose.yml