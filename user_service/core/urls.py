from django.contrib import admin
from django.urls import path, include
from users.views import health_check

urlpatterns = [
    path('health/', health_check, name='health_check'),
    path('admin/', admin.site.urls),
    # This tells the User Service to forward all /users/ requests to the file we just made
    path('users/', include('users.urls')), 
]