from django.contrib import admin
from .models import VKUser, Pair, DailyRecord, BlockList, Access


@admin.register(VKUser)
class VKUserAdmin(admin.ModelAdmin):
    list_display = ("vk_id", "first_name", "last_name", "gender", "created_at")
    search_fields = ("first_name", "last_name", "vk_id")
    list_filter = ("gender",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(Pair)
class PairAdmin(admin.ModelAdmin):
    list_display = ("inviter", "receiver", "status", "created_at", "current_rating")
    search_fields = (
        "inviter__first_name",
        "receiver__first_name",
        "inviter__vk_id",
        "receiver__vk_id",
    )
    list_filter = ("status",)
    readonly_fields = ("created_at",)
    raw_id_fields = ("inviter", "receiver")


@admin.register(DailyRecord)
class DailyRecordAdmin(admin.ModelAdmin):
    list_display = ("user", "record_type", "created_at")
    search_fields = ("user__first_name", "description")
    list_filter = ("record_type",)
    readonly_fields = ("created_at",)
    raw_id_fields = ("user",)


@admin.register(BlockList)
class BlockListAdmin(admin.ModelAdmin):
    list_display = ("blocker", "blocked", "created_at")
    search_fields = ("blocker__first_name", "blocked__first_name")
    readonly_fields = ("created_at",)
    raw_id_fields = ("blocker", "blocked")


@admin.register(Access)
class AccessAdmin(admin.ModelAdmin):
    list_display = ("user", "source", "expires_at", "is_active_display")
    search_fields = ("user__first_name", "user__vk_id")
    list_filter = ("source", "expires_at")
    raw_id_fields = ("user",)

    @admin.display(boolean=True, description="Активна?")
    def is_active_display(self, obj):
        return obj.is_active
