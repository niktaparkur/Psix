from django.contrib import admin
from django.urls import path

urlpatterns = [
    # Единственный эндпоинт, который обслуживает Django - это админка
    path("admin/", admin.site.urls),
]
