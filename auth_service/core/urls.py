from django.urls import path, include
from authentication.views import health_check

urlpatterns = [
    path('health/', health_check, name='health_check'),
    path('auth/', include('authentication.urls')),
]