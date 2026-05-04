from django.urls import re_path
from .views import proxy_view

urlpatterns = [
    # Catch everything and pass it as a 'path' variable to the proxy_view
    re_path(r'^(?P<path>.*)$', proxy_view),
]