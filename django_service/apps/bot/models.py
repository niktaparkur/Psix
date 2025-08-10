from django.db import models
from django.utils import timezone


class VKUser(models.Model):
    class Gender(models.TextChoices):
        MALE = "male", "Мужской"
        FEMALE = "female", "Женский"
        NOT_SPECIFIED = "not_spec", "Не указан"

    vk_id = models.BigIntegerField(
        primary_key=True, unique=True, verbose_name="ID пользователя ВКонтакте"
    )
    first_name = models.CharField(max_length=100, verbose_name="Имя")
    last_name = models.CharField(max_length=100, blank=True, verbose_name="Фамилия")
    gender = models.CharField(
        max_length=10,
        choices=Gender.choices,
        default=Gender.NOT_SPECIFIED,
        verbose_name="Пол",
    )
    birthday = models.DateField(null=True, blank=True, verbose_name="Дата рождения")
    created_at = models.DateTimeField(
        auto_now_add=True, verbose_name="Дата регистрации"
    )
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    # Технические поля для работы бота
    last_active_menu_id = models.IntegerField(
        null=True, blank=True, db_index=True, verbose_name="ID последнего меню"
    )
    state = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        db_index=True,
        verbose_name="Состояние FSM",
    )

    def __str__(self):
        return f"{self.first_name} {self.last_name} (id: {self.vk_id})"

    class Meta:
        verbose_name = "Пользователь ВК"
        verbose_name_plural = "Пользователи ВК"


class Pair(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Ожидает подтверждения"
        ACTIVE = "active", "Активна"

    inviter = models.ForeignKey(
        VKUser,
        on_delete=models.CASCADE,
        related_name="sent_invites",
        verbose_name="Пригласивший",
    )
    receiver = models.ForeignKey(
        VKUser,
        on_delete=models.CASCADE,
        related_name="received_invites",
        verbose_name="Приглашенный",
    )
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name="Статус",
    )
    anniversary_date = models.DateField(
        null=True, blank=True, verbose_name="Дата годовщины"
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")

    # Поля для системы рейтинга
    current_rating = models.FloatField(default=5.0, verbose_name="Текущий рейтинг")
    low_rating_streak = models.IntegerField(
        default=0, verbose_name="Дней с низким рейтингом"
    )

    def __str__(self):
        return f"{self.inviter} -> {self.receiver} ({self.get_status_display()})"

    class Meta:
        verbose_name = "Пара"
        verbose_name_plural = "Пары"
        unique_together = ("inviter", "receiver")


class DailyRecord(models.Model):
    class RecordType(models.TextChoices):
        GOOD_DEED = "good", "Доброе дело"
        BAD_DEED = "bad", "Замечание"

    user = models.ForeignKey(
        VKUser,
        on_delete=models.CASCADE,
        related_name="records",
        verbose_name="Пользователь",
    )
    record_type = models.CharField(
        max_length=4, choices=RecordType.choices, verbose_name="Тип записи"
    )
    description = models.TextField(verbose_name="Описание")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")

    def __str__(self):
        return f"{self.get_record_type_display()} от {self.user}"

    class Meta:
        verbose_name = "Ежедневная запись"
        verbose_name_plural = "Ежедневные записи"
        ordering = ["-created_at"]


class BlockList(models.Model):
    blocker = models.ForeignKey(
        VKUser,
        on_delete=models.CASCADE,
        related_name="blocking_users",
        verbose_name="Кто блокирует",
    )
    blocked = models.ForeignKey(
        VKUser,
        on_delete=models.CASCADE,
        related_name="blocked_by_users",
        verbose_name="Кого блокируют",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата блокировки")

    def __str__(self):
        return f"{self.blocker} заблокировал {self.blocked}"

    class Meta:
        verbose_name = "Запись в черном списке"
        verbose_name_plural = "Черный список"
        unique_together = ("blocker", "blocked")


class Access(models.Model):
    class Source(models.TextChoices):
        VK_DONUT = "vk_donut", "VK Donut"
        GRANT = "grant", "Админ"

    user = models.OneToOneField(
        VKUser,
        on_delete=models.CASCADE,
        related_name="access",
        primary_key=True,
        verbose_name="Пользователь",
    )
    source = models.CharField(
        max_length=10, choices=Source.choices, verbose_name="Источник подписки"
    )
    expires_at = models.DateField(null=True, blank=True, verbose_name="Истекает")
    last_export_at = models.DateTimeField(
        null=True, blank=True, verbose_name="Последний экспорт"
    )

    @property
    def is_active(self) -> bool:
        """Проверяет, активна ли подписка."""
        if self.expires_at:
            return self.expires_at >= timezone.now().date()
        return False

    def __str__(self):
        source_display = self.get_source_display() if self.source else "Неизвестно"
        if self.is_active:
            return f"Доступ для {self.user} до {self.expires_at} ({source_display})"
        return f"Нет доступа для {self.user}"

    class Meta:
        verbose_name = "Доступ"
        verbose_name_plural = "Доступы"
