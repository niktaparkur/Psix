from typing import Optional, Tuple, List
from django.db import transaction
from django.db.models import Q
from apps.bot.models import VKUser, Pair, DailyRecord
from . import block_service


def find_active_pair(user: VKUser) -> Optional[Pair]:
    return (
        Pair.objects.filter(
            Q(inviter=user) | Q(receiver=user), status=Pair.Status.ACTIVE
        )
        .select_related("inviter", "receiver")
        .first()
    )


def find_and_invite_partner(
    inviter: VKUser, target_vk_id: int
) -> Tuple[bool, str, Optional[VKUser]]:
    if inviter.vk_id == target_vk_id:
        return False, "self_invite", None
    if inviter.gender == VKUser.Gender.NOT_SPECIFIED:
        return False, "gender_not_specified", None
    if find_active_pair(inviter):
        return False, "already_in_pair", None

    try:
        target_user = VKUser.objects.get(vk_id=target_vk_id)
    except VKUser.DoesNotExist:
        return False, "user_not_found", None

    if target_user.gender == VKUser.Gender.NOT_SPECIFIED:
        return False, "target_gender_not_specified", None
    if target_user.gender == inviter.gender:
        return False, "same_gender", None
    if block_service.is_blocked(inviter, target_user):
        return False, "user_is_blocked", None
    if find_active_pair(target_user):
        return False, "target_already_in_pair", None

    pair, created = Pair.objects.get_or_create(
        inviter=inviter, receiver=target_user, defaults={"status": Pair.Status.PENDING}
    )

    if not created and pair.status == Pair.Status.PENDING:
        return True, "invite_already_sent", target_user

    return True, "invite_sent", target_user


@transaction.atomic
def accept_invite(
    user: VKUser, pair_id: int
) -> Tuple[str, str, Optional[Pair], List[dict], bool]:
    try:
        pair_to_accept = (
            Pair.objects.select_for_update()
            .select_related("inviter", "receiver")
            .get(id=pair_id, receiver=user, status=Pair.Status.PENDING)
        )
    except Pair.DoesNotExist:
        return "error", "pair_not_found", None, [], False

    inviter = pair_to_accept.inviter

    if find_active_pair(inviter) or find_active_pair(user):
        pair_to_accept.delete()
        return "error", "inviter_already_in_pair", None, [], False

    other_pending_invites = Pair.objects.filter(
        (Q(inviter=inviter) | Q(receiver=inviter) | Q(inviter=user) | Q(receiver=user))
        & Q(status=Pair.Status.PENDING)
    ).exclude(id=pair_to_accept.id)

    cancelled_invites_info = []
    for invite in other_pending_invites:
        if invite.inviter in [inviter, user]:
            cancelled_invites_info.append(
                {
                    "notify_user": invite.receiver,
                    "partner_name": f"{invite.inviter.first_name} {invite.inviter.last_name}",
                }
            )
        else:
            cancelled_invites_info.append(
                {
                    "notify_user": invite.inviter,
                    "partner_name": f"{invite.receiver.first_name} {invite.receiver.last_name}",
                }
            )

    other_pending_invites.delete()

    pair_to_accept.status = Pair.Status.ACTIVE
    pair_to_accept.save()

    history_restored = (
        DailyRecord.objects.filter(user=inviter).exists()
        and DailyRecord.objects.filter(user=user).exists()
    )

    return "ok", "accepted", pair_to_accept, cancelled_invites_info, history_restored


def decline_invite(user: VKUser, pair_id: int) -> Tuple[str, str, Optional[VKUser]]:
    try:
        pair = Pair.objects.get(id=pair_id, receiver=user, status=Pair.Status.PENDING)
        inviter = pair.inviter
        pair.delete()
        return "ok", "declined", inviter
    except Pair.DoesNotExist:
        return "error", "pair_not_found", None


def decline_and_block_invite(
    user: VKUser, pair_id: int
) -> Tuple[str, str, Optional[VKUser]]:
    try:
        pair = Pair.objects.get(id=pair_id, receiver=user, status=Pair.Status.PENDING)
        inviter = pair.inviter
        block_service.block_user(blocker=user, blocked=inviter)
        pair.delete()
        return "ok", "declined_and_blocked", inviter
    except Pair.DoesNotExist:
        return "error", "pair_not_found", None


def unlink_pair(user: VKUser, pair_id: int) -> Tuple[str, str, Optional[VKUser]]:
    try:
        pair = Pair.objects.get(id=pair_id, status=Pair.Status.ACTIVE)
        if user not in [pair.inviter, pair.receiver]:
            return "error", "not_your_pair", None

        partner = pair.inviter if pair.receiver == user else pair.receiver
        pair.delete()
        return "ok", "unlinked", partner
    except Pair.DoesNotExist:
        return "error", "pair_not_found", None
