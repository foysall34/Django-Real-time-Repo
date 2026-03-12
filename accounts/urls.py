from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from .views import (
    RegisterView,
    VerifyOTPView,
    LoginView,

)

urlpatterns = [
    # Auth / Registration
    path("register/", RegisterView, name="register"),
    path("verify-otp/", VerifyOTPView, name="verify-otp"),
    path("login/", LoginView, name="login"),
    # JWT
    path("token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),




]


