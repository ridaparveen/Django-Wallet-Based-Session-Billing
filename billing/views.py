from decimal import Decimal, InvalidOperation
from django.shortcuts import get_object_or_404
from django.db import transaction
from rest_framework import status, generics
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.exceptions import ValidationError
from .models import User, Wallet, RechargeTransaction, ConsultationSession, WalletTransaction
from .serializers import RegisterSerializer, WalletSerializer, RechargeSerializer, SessionSerializer, WalletTransactionSerializer
from .permissions import IsUserRole, IsProviderRole
from .services import complete_recharge, bill_session, finish_session


class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]


class MeView(APIView):
    def get(self, request):
        return Response({"id": request.user.id, "username": request.user.username, "role": request.user.role})


class WalletView(APIView):
    permission_classes = [IsAuthenticated, IsUserRole]
    def get(self, request):
        wallet, _ = Wallet.objects.get_or_create(user=request.user)
        return Response(WalletSerializer(wallet).data)


class RechargeCreateView(generics.CreateAPIView):
    serializer_class = RechargeSerializer
    permission_classes = [IsAuthenticated, IsUserRole]
    def perform_create(self, serializer):
        amount = serializer.validated_data["amount"]
        if amount <= 0:
            raise ValidationError("Recharge amount must be greater than zero.")
        serializer.save(user=self.request.user)


class RechargeCallbackView(APIView):
    permission_classes = [AllowAny]  # mock provider webhook; protect with a secret in production
    def post(self, request):
        reference = request.data.get("reference")
        success = request.data.get("success", True)
        if not reference:
            return Response({"detail": "reference is required"}, status=400)
        recharge = get_object_or_404(RechargeTransaction, reference=reference)
        recharge = complete_recharge(reference, str(success).lower() not in ("false", "0", "no"))
        return Response(RechargeSerializer(recharge).data)


class WalletTransactionsView(generics.ListAPIView):
    serializer_class = WalletTransactionSerializer
    permission_classes = [IsAuthenticated, IsUserRole]
    def get_queryset(self):
        return WalletTransaction.objects.filter(wallet__user=self.request.user).order_by("-created_at")


class SessionCreateView(generics.CreateAPIView):
    serializer_class = SessionSerializer
    permission_classes = [IsAuthenticated, IsUserRole]
    def perform_create(self, serializer):
        cost = serializer.validated_data["per_minute_cost"]
        if cost <= 0:
            raise ValidationError("Per-minute cost must be greater than zero.")
        serializer.save(user=self.request.user, status=ConsultationSession.Status.UNASSIGNED)


class AssignSessionView(APIView):
    permission_classes = [IsAuthenticated, IsUserRole]
    def post(self, request, pk):
        provider_id = request.data.get("provider_id")
        provider = get_object_or_404(User, pk=provider_id, role=User.Role.PROVIDER)
        session = get_object_or_404(ConsultationSession, pk=pk, user=request.user)
        if session.status != ConsultationSession.Status.UNASSIGNED:
            raise ValidationError("Only an unassigned session can be assigned.")
        session.provider = provider
        session.status = ConsultationSession.Status.ASSIGNED
        session.save(update_fields=["provider", "status"])
        return Response(SessionSerializer(session).data)


class AcceptSessionView(APIView):
    permission_classes = [IsAuthenticated, IsProviderRole]
    def post(self, request, pk):
        session = get_object_or_404(ConsultationSession, pk=pk, provider=request.user)
        if session.status != ConsultationSession.Status.ASSIGNED:
            raise ValidationError("Only an assigned session can be accepted.")
        session.status = ConsultationSession.Status.ACCEPTED
        session.save(update_fields=["status"])
        return Response(SessionSerializer(session).data)


class StartSessionView(APIView):
    permission_classes = [IsAuthenticated, IsUserRole]
    @transaction.atomic
    def post(self, request, pk):
        session = get_object_or_404(ConsultationSession.objects.select_for_update(), pk=pk, user=request.user)
        if session.status != ConsultationSession.Status.ACCEPTED:
            raise ValidationError("Session must be accepted by the provider before it can start.")
        if ConsultationSession.objects.filter(
            user=request.user, status=ConsultationSession.Status.IN_PROGRESS
        ).exists():
            raise ValidationError("You already have an active session.")
        wallet = Wallet.objects.select_for_update().get(user=request.user)
        minimum = session.per_minute_cost * Decimal("5")
        if wallet.balance < minimum:
            raise ValidationError(f"Minimum wallet balance to start is {minimum}.")
        session.started_at = __import__("django.utils.timezone", fromlist=["now"]).now()
        session.status = ConsultationSession.Status.IN_PROGRESS
        session.save(update_fields=["started_at", "status"])
        return Response(SessionSerializer(session).data)


class BillSessionView(APIView):
    permission_classes = [IsAuthenticated]
    def post(self, request, pk):
        session = get_object_or_404(ConsultationSession, pk=pk)
        if request.user != session.user and request.user != session.provider:
            return Response({"detail": "Not allowed."}, status=403)
        session = bill_session(session.id)
        return Response(SessionSerializer(session).data)


class EndSessionView(APIView):
    permission_classes = [IsAuthenticated]
    def post(self, request, pk):
        session = get_object_or_404(ConsultationSession, pk=pk)
        if request.user == session.user:
            actor = "user"
        elif request.user == session.provider:
            actor = "provider"
        else:
            return Response({"detail": "Not allowed."}, status=403)
        session = finish_session(session, actor)
        return Response(SessionSerializer(session).data)


class SessionListView(generics.ListAPIView):
    serializer_class = SessionSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        if self.request.user.role == User.Role.PROVIDER:
            return ConsultationSession.objects.filter(provider=self.request.user).order_by("-created_at")
        return ConsultationSession.objects.filter(user=self.request.user).order_by("-created_at")
