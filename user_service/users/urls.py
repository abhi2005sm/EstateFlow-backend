from django.urls import path
from .views import OwnerListCreateView, TenantListCreateView, UserListCreateView

urlpatterns = [
    path('owners/', OwnerListCreateView.as_view(), name='owners'),
    path('tenants/', TenantListCreateView.as_view(), name='tenants'),
    path('users/', UserListCreateView.as_view(), name='users'),
]