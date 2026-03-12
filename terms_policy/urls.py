from django.urls import path
from .views import (
    terms_list_create, terms_detail, terms_current,
    privacy_list_create, privacy_detail, privacy_current
)

urlpatterns = [
    # Terms of Service endpoints
    path('terms/', terms_list_create, name='terms-list-create'),
    path('terms/<int:pk>/', terms_detail, name='terms-detail'),
    path('terms/current/', terms_current, name='terms-current'),
    
    # Privacy Policy endpoints
    path('privacy/', privacy_list_create, name='privacy-list-create'),
    path('privacy/<int:pk>/', privacy_detail, name='privacy-detail'),
    path('privacy/current/', privacy_current, name='privacy-current'),
]
