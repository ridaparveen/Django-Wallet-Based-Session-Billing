from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from .models import Wallet, WalletTransaction, RechargeTransaction, ConsultationSession


@transaction.atomic
def complete_recharge(reference, success=True):
    recharge = RechargeTransaction.objects.select_for_update().select_related("user").get(reference=reference)
    if recharge.status != RechargeTransaction.Status.PENDING:
        return recharge  # idempotent: repeated callback cannot credit twice
    if success:
        wallet = Wallet.objects.select_for_update().get(user=recharge.user)
        wallet.balance += recharge.amount
        wallet.save(update_fields=["balance"])
        WalletTransaction.objects.create(
            wallet=wallet, kind=WalletTransaction.Kind.RECHARGE, amount=recharge.amount,
            reference=f"recharge:{recharge.reference}", description="Mock wallet recharge"
        )
        recharge.status = RechargeTransaction.Status.SUCCESS
    else:
        recharge.status = RechargeTransaction.Status.FAILED
    recharge.completed_at = timezone.now()
    recharge.save(update_fields=["status", "completed_at"])
    return recharge


@transaction.atomic
def bill_session(session_id):
    session = ConsultationSession.objects.select_for_update().select_related("user").get(pk=session_id)
    if session.status != ConsultationSession.Status.IN_PROGRESS:
        raise ValidationError("Only an in-progress session can be billed.")

    wallet = Wallet.objects.select_for_update().get(user=session.user)
    elapsed_minutes = session.billable_minutes_elapsed
    due_minutes = max(0, elapsed_minutes - session.billed_minutes)

    for _ in range(due_minutes):
        if wallet.balance < session.per_minute_cost:
            # The current minute is not charged. Previously paid minutes remain recorded.
            session.status = ConsultationSession.Status.COMPLETED
            session.ended_at = timezone.now()
            session.ended_by = "system"
            session.end_reason = "insufficient_balance"
            session.actual_duration_seconds = max(
                0, int((session.ended_at - session.started_at).total_seconds())
            )
            session.save()
            return session

        minute_number = session.billed_minutes + 1
        reference = f"session:{session.id}:minute:{minute_number}"
        # Unique transaction reference is the final protection against duplicate billing.
        wallet.balance -= session.per_minute_cost
        wallet.save(update_fields=["balance"])
        WalletTransaction.objects.get_or_create(
            reference=reference,
            defaults={
                "wallet": wallet,
                "kind": WalletTransaction.Kind.SESSION_BILLING,
                "amount": -session.per_minute_cost,
                "description": f"Session {session.id}, minute {minute_number}",
            },
        )
        session.billed_minutes += 1
        session.total_charged += session.per_minute_cost

    session.save(update_fields=["billed_minutes", "total_charged"])
    return session


@transaction.atomic
def finish_session(session, actor):
    session = ConsultationSession.objects.select_for_update().get(pk=session.pk)
    if session.status != ConsultationSession.Status.IN_PROGRESS:
        raise ValidationError("Only an in-progress session can be ended.")
    # Bill any complete minute accrued before closing.
    session = bill_session(session.id)
    if session.status == ConsultationSession.Status.COMPLETED:
        return session
    session.ended_at = timezone.now()
    session.status = ConsultationSession.Status.COMPLETED
    session.ended_by = actor
    session.end_reason = "ended_by_user" if actor == "user" else "ended_by_provider"
    session.actual_duration_seconds = max(0, int((session.ended_at - session.started_at).total_seconds()))
    session.save()
    return session
