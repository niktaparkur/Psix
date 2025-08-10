from django.db import models
from apps.bot.models import VKUser, BlockList


def block_user(blocker: VKUser, blocked: VKUser) -> None:
    BlockList.objects.get_or_create(blocker=blocker, blocked=blocked)


def is_blocked(user1: VKUser, user2: VKUser) -> bool:
    return BlockList.objects.filter(
        (
            models.Q(blocker=user1, blocked=user2)
            | models.Q(blocker=user2, blocked=user1)
        )
    ).exists()
