from rest_framework import serializers
from .models import User, Wallet, RechargeTransaction, ConsultationSession, WalletTransaction


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    class Meta:
        model = User
        fields = ("id", "username", "email", "password", "role")
    def create(self, validated_data):
        user = User.objects.create_user(**validated_data)
        Wallet.objects.create(user=user)
        return user


class WalletSerializer(serializers.ModelSerializer):
    class Meta:
        model = Wallet
        fields = ("balance",)


class RechargeSerializer(serializers.ModelSerializer):
    class Meta:
        model = RechargeTransaction
        fields = ("id", "amount", "reference", "status", "created_at")
        read_only_fields = ("id", "reference", "status", "created_at")


class SessionSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.username", read_only=True)
    provider_name = serializers.CharField(source="provider.username", read_only=True)
    class Meta:
        model = ConsultationSession
        fields = (
            "id", "user", "user_name", "provider", "provider_name", "status",
            "per_minute_cost", "billed_minutes", "total_charged", "started_at",
            "ended_at", "ended_by", "end_reason", "actual_duration_seconds", "created_at"
        )
        read_only_fields = (
            "user", "status", "billed_minutes", "total_charged", "started_at",
            "ended_at", "ended_by", "end_reason", "actual_duration_seconds", "created_at"
        )


class WalletTransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = WalletTransaction
        fields = ("id", "kind", "amount", "reference", "description", "created_at")
