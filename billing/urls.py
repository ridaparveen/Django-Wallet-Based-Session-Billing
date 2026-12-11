from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from .views import (
    RegisterView, MeView, WalletView, RechargeCreateView, RechargeCallbackView,
    WalletTransactionsView, SessionCreateView, AssignSessionView, AcceptSessionView,
    StartSessionView, BillSessionView, EndSessionView, SessionListView,
)

urlpatterns = [
    path("auth/register/", RegisterView.as_view()),
    path("auth/token/", TokenObtainPairView.as_view()),
    path("auth/token/refresh/", TokenRefreshView.as_view()),
    path("auth/me/", MeView.as_view()),
    path("wallet/", WalletView.as_view()),
    path("wallet/recharges/", RechargeCreateView.as_view()),
    path("wallet/recharges/callback/", RechargeCallbackView.as_view()),
    path("wallet/transactions/", WalletTransactionsView.as_view()),
    path("sessions/", SessionListView.as_view()),
    path("sessions/create/", SessionCreateView.as_view()),
    path("sessions/<int:pk>/assign/", AssignSessionView.as_view()),
    path("sessions/<int:pk>/accept/", AcceptSessionView.as_view()),
    path("sessions/<int:pk>/start/", StartSessionView.as_view()),
    path("sessions/<int:pk>/bill/", BillSessionView.as_view()),
    path("sessions/<int:pk>/end/", EndSessionView.as_view()),
]
