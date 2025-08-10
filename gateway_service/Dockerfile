# Используем легковесный образ Python
FROM python:3.11-slim

# Устанавливаем рабочую директорию
WORKDIR /app

# Копируем файл с зависимостями
COPY requirements.txt .

# Устанавливаем зависимости
# --no-cache-dir чтобы не хранить кэш pip и уменьшить размер образа
RUN pip install --no-cache-dir -r requirements.txt

# Копируем исходный код нашего шлюза
COPY main.py .

# Команда для запуска приложения при старте контейнера
# Uvicorn будет слушать на порту 8001 все интерфейсы
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001"]