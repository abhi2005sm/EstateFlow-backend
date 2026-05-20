from django.contrib import admin
from django.urls import path, re_path
from gateway.views import proxy_view

urlpatterns = [
    path('admin/', admin.site.urls),
    # This regex catches absolutely every URL and forwards it to your proxy_view
    re_path(r'^(?P<path>.*)$', proxy_view), 
]