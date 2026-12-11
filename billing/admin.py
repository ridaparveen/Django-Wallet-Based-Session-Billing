from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, Wallet, RechargeTransaction, WalletTransaction, ConsultationSession

admin.site.register(User, UserAdmin)
admin.site.register(Wallet)
admin.site.register(RechargeTransaction)
admin.site.register(WalletTransaction)
admin.site.register(ConsultationSession)
