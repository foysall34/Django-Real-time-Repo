from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken
from datetime import timedelta
from .models import EmailOTP
from .serializers import (
    RegisterSerializer, VerifyOTPSerializer, LoginSerializer,
  
)
from .utils import generate_otp, otp_expiry_time, send_otp_email

User = get_user_model()

def _tokens_for_user(user):
    refresh = RefreshToken.for_user(user)
    return {
        "refresh": str(refresh),
        "access": str(refresh.access_token),
    }

def _cooldown_ok(otp_obj: EmailOTP) -> bool:
    cooldown = getattr(settings, "OTP_RESEND_COOLDOWN_SECONDS", 60)
    if not otp_obj.last_sent_at:
        return True
    return (timezone.now() - otp_obj.last_sent_at).total_seconds() >= cooldown


@api_view(["POST"])
@permission_classes([AllowAny])
def RegisterView(request):
    """
    POST: full_name, email, password, confirm_password
    Creates user (inactive verification), sends OTP.
    """
    ser = RegisterSerializer(data=request.data)
    if not ser.is_valid():
        return Response(ser.errors, status=status.HTTP_400_BAD_REQUEST)

    email = ser.validated_data["email"].lower().strip()
    full_name = ser.validated_data["full_name"].strip()
    password = ser.validated_data["password"]

    if User.objects.filter(email=email).exists():
        return Response({"detail": "Email already exists."}, status=status.HTTP_400_BAD_REQUEST)

    # username required in AbstractUser; generate simple unique username
    base_username = email.split("@")[0][:20]
    username = base_username
    i = 1
    while User.objects.filter(username=username).exists():
        i += 1
        username = f"{base_username}{i}"

    user = User.objects.create_user(
        username=username,
        email=email,
        password=password,
        first_name=full_name,  # or store full name separately if you prefer
        is_email_verified=False,
        is_active=True,  # keep active; just gate features by is_email_verified
    )

    code = generate_otp()
    otp_obj = EmailOTP.objects.create(
        user=user,
        code=code,
        purpose="REGISTER",
        expires_at=otp_expiry_time(),
        last_sent_at=timezone.now(),
        send_count=1,
    )
    send_otp_email(email=user.email, code=code, purpose="REGISTER")

    return Response(
        {"detail": "Registered. OTP sent to email.", "email": user.email},
        status=status.HTTP_201_CREATED
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def VerifyOTPView(request):
    """
    POST: email, otp, purpose (REGISTER/RESET)
    For REGISTER: marks user verified.
    For RESET: verifies OTP only (ResetPassword endpoint will change password).
    """
    ser = VerifyOTPSerializer(data=request.data)
    if not ser.is_valid():
        return Response(ser.errors, status=status.HTTP_400_BAD_REQUEST)

    email = ser.validated_data["email"].lower().strip()
    otp = ser.validated_data["otp"].strip()
    purpose = ser.validated_data["purpose"]

    try:
        user = User.objects.get(email=email)
    except User.DoesNotExist:
        return Response({"detail": "User not found."}, status=status.HTTP_404_NOT_FOUND)

    otp_obj = EmailOTP.objects.filter(
        user=user, purpose=purpose, code=otp, is_used=False
    ).order_by("-created_at").first()

    if not otp_obj:
        return Response({"detail": "Invalid OTP."}, status=status.HTTP_400_BAD_REQUEST)
    if otp_obj.is_expired():
        return Response({"detail": "OTP expired."}, status=status.HTTP_400_BAD_REQUEST)

    otp_obj.is_used = True
    otp_obj.save(update_fields=["is_used"])

    if purpose == "REGISTER":
        user.is_email_verified = True
        user.save(update_fields=["is_email_verified"])
        return Response({"detail": "Email verified successfully."}, status=status.HTTP_200_OK)

    return Response({"detail": "OTP verified."}, status=status.HTTP_200_OK)


@api_view(["POST"])
@permission_classes([AllowAny])
def ResendOTPView(request):
    """
    POST: email, purpose
    Resends OTP with cooldown.
    """
    ser = ResendOTPSerializer(data=request.data)
    if not ser.is_valid():
        return Response(ser.errors, status=status.HTTP_400_BAD_REQUEST)

    email = ser.validated_data["email"].lower().strip()
    purpose = ser.validated_data["purpose"]

    try:
        user = User.objects.get(email=email)
    except User.DoesNotExist:
        return Response({"detail": "User not found."}, status=status.HTTP_404_NOT_FOUND)

    # Latest unused OTP for cooldown check
    last_otp = EmailOTP.objects.filter(user=user, purpose=purpose, is_used=False).order_by("-created_at").first()

    if last_otp and not _cooldown_ok(last_otp):
        return Response({"detail": "Please wait before resending OTP."}, status=status.HTTP_429_TOO_MANY_REQUESTS)

    code = generate_otp()
    EmailOTP.objects.create(
        user=user,
        code=code,
        purpose=purpose,
        expires_at=otp_expiry_time(),
        last_sent_at=timezone.now(),
        send_count=1,
    )
    send_otp_email(email=user.email, code=code, purpose=purpose)
    return Response({"detail": "OTP resent."}, status=status.HTTP_200_OK)


@api_view(["POST"])
@permission_classes([AllowAny])
def LoginView(request):
    """
    POST: email, password
    Returns JWT tokens. Optionally block login if email not verified.
    """
    ser = LoginSerializer(data=request.data)
    if not ser.is_valid():
        return Response(ser.errors, status=status.HTTP_400_BAD_REQUEST)

    email = ser.validated_data["email"].lower().strip()
    password = ser.validated_data["password"]

    user = authenticate(request, email=email, password=password)
    if not user:
        return Response({"detail": "Invalid credentials."}, status=status.HTTP_401_UNAUTHORIZED)

    # If you want to enforce verification:
    if not user.is_email_verified:
        return Response({"detail": "Email not verified."}, status=status.HTTP_403_FORBIDDEN)

    return Response({ "id": user.id, "tokens": _tokens_for_user(user), "email": user.email , "message": "Login successful" , "plan_type" : user.plan_type}, status=status.HTTP_200_OK)
