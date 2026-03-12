from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone




class User(AbstractUser):
    PLAN_FREE = "FREE"
    PLAN_PREMIUM = "PREMIUM"

    PLAN_CHOICES = (
        (PLAN_FREE, "Free"),
        (PLAN_PREMIUM, "Premium"),
    )
    email = models.EmailField(unique=True)
    username = models.CharField(max_length=150, unique=True)  # keep for Django admin compatibility
    is_email_verified = models.BooleanField(default=False)
    plan_type = models.CharField(max_length=20,choices=PLAN_CHOICES,default=PLAN_FREE)
    plan_expire_at = models.DateTimeField(null=True, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"] 




    def is_premium(self):
      
        if self.plan_type != self.PLAN_PREMIUM:
            return False
        if self.plan_expire_at and self.plan_expire_at < timezone.now():
            return False
        return True

    def __str__(self):
        return self.email













class EmailOTP(models.Model):
    PURPOSE_CHOICES = (
        ("REGISTER", "REGISTER"),
        ("RESET", "RESET"),
    )

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="otps")
    code = models.CharField(max_length=6)
    purpose = models.CharField(max_length=20, choices=PURPOSE_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    is_used = models.BooleanField(default=False)
    last_sent_at = models.DateTimeField(null=True, blank=True)
    send_count = models.PositiveIntegerField(default=0)

    def is_expired(self) -> bool:
        return timezone.now() >= self.expires_at

    def __str__(self):
        return f"{self.user.email} - {self.purpose} - {self.code}"