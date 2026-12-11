from datetime import timedelta
from decimal import Decimal
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from .models import User, Wallet, RechargeTransaction, WalletTransaction, ConsultationSession
from .services import complete_recharge, bill_session


class WalletBillingAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(username="customer", password="Pass12345", role="USER")
        self.provider = User.objects.create_user(username="doctor", password="Pass12345", role="PROVIDER")
        self.wallet = Wallet.objects.create(user=self.user, balance=Decimal("0.00"))

    def auth(self, user):
        self.client.force_authenticate(user=user)

    def create_accepted_session(self, balance="500.00", cost="50.00"):
        self.wallet.balance = Decimal(balance)
        self.wallet.save()
        session = ConsultationSession.objects.create(
            user=self.user, provider=self.provider, status="accepted_by_provider",
            per_minute_cost=Decimal(cost)
        )
        return session

    def test_insufficient_balance_prevents_start(self):
        session = self.create_accepted_session(balance="249.99", cost="50.00")
        self.auth(self.user)
        response = self.client.post(f"/api/sessions/{session.id}/start/")
        self.assertEqual(response.status_code, 400)
        session.refresh_from_db()
        self.assertEqual(session.status, "accepted_by_provider")

    def test_happy_path_two_minutes_and_end(self):
        session = self.create_accepted_session()
        self.auth(self.user)
        start = self.client.post(f"/api/sessions/{session.id}/start/")
        self.assertEqual(start.status_code, 200)
        session.refresh_from_db()
        session.started_at = timezone.now() - timedelta(minutes=2, seconds=2)
        session.save(update_fields=["started_at"])
        billed = self.client.post(f"/api/sessions/{session.id}/bill/")
        self.assertEqual(billed.status_code, 200)
        self.wallet.refresh_from_db()
        session.refresh_from_db()
        self.assertEqual(self.wallet.balance, Decimal("400.00"))
        self.assertEqual(session.billed_minutes, 2)
        ended = self.client.post(f"/api/sessions/{session.id}/end/")
        self.assertEqual(ended.status_code, 200)
        session.refresh_from_db()
        self.assertEqual(session.status, "completed")

    def test_balance_runs_out_auto_ends_without_negative_wallet(self):
        session = self.create_accepted_session(balance="250.00", cost="50.00")
        self.auth(self.user)
        self.client.post(f"/api/sessions/{session.id}/start/")
        session.refresh_from_db()
        session.started_at = timezone.now() - timedelta(minutes=6)
        session.save(update_fields=["started_at"])
        response = self.client.post(f"/api/sessions/{session.id}/bill/")
        self.assertEqual(response.status_code, 200)
        session.refresh_from_db()
        self.wallet.refresh_from_db()
        self.assertEqual(session.status, "completed")
        self.assertEqual(session.ended_by, "system")
        self.assertEqual(session.end_reason, "insufficient_balance")
        self.assertEqual(self.wallet.balance, Decimal("0.00"))
        self.assertGreaterEqual(self.wallet.balance, 0)

    def test_invalid_transition_end_before_start_returns_400(self):
        session = ConsultationSession.objects.create(
            user=self.user, provider=self.provider, status="accepted_by_provider",
            per_minute_cost=Decimal("50.00")
        )
        self.auth(self.user)
        response = self.client.post(f"/api/sessions/{session.id}/end/")
        self.assertEqual(response.status_code, 400)

    def test_duplicate_recharge_callback_credits_once(self):
        recharge = RechargeTransaction.objects.create(user=self.user, amount=Decimal("200.00"))
        complete_recharge(recharge.reference, True)
        complete_recharge(recharge.reference, True)
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.balance, Decimal("200.00"))
        self.assertEqual(WalletTransaction.objects.filter(reference=f"recharge:{recharge.reference}").count(), 1)

    def test_duplicate_billing_does_not_charge_same_minute_twice(self):
        session = self.create_accepted_session(balance="500.00", cost="50.00")
        self.auth(self.user)
        self.client.post(f"/api/sessions/{session.id}/start/")
        session.refresh_from_db()
        session.started_at = timezone.now() - timedelta(minutes=1, seconds=5)
        session.save(update_fields=["started_at"])
        self.client.post(f"/api/sessions/{session.id}/bill/")
        self.client.post(f"/api/sessions/{session.id}/bill/")
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.balance, Decimal("450.00"))
        self.assertEqual(session.wallet.transactions.filter(kind="session_billing").count() if hasattr(session, "wallet") else WalletTransaction.objects.filter(kind="session_billing").count(), 1)
