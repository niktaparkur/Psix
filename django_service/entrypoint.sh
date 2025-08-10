#!/bin/sh

set -e

echo "Applying database migrations..."
python manage.py migrate

echo "Changing ownership of staticfiles directory..."
chown -R django-user:django-user /app/staticfiles

echo "Collecting static files..."
python manage.py collectstatic --no-input --clear

echo "Setup complete. Starting main process..."

exec "$@"