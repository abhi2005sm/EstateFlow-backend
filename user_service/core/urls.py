from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    # This routes requests to your users app
    path('', include('users.urls')), 
]