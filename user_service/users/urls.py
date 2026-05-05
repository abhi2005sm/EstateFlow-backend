# from django.urls import path
# from .views import OwnerListCreateView, TenantListCreateView, UserListCreateView, SuperAdminDashboardView

# urlpatterns = [
#     path('owners/', OwnerListCreateView.as_view(), name='owners'),
#     path('tenants/', TenantListCreateView.as_view(), name='tenants'),
#     path('users/', UserListCreateView.as_view(), name='users'),
#     path('super-admin/stats/', SuperAdminDashboardView.as_view(), name='super-admin-stats'),
# ]

from django.urls import path
from .views import OwnerListCreateView, TenantListCreateView, UserListCreateView, SuperAdminDashboardView, OwnerDashboardView, TenantDetailView

urlpatterns = [
    path('owners/', OwnerListCreateView.as_view(), name='owners'),
    path('tenants/', TenantListCreateView.as_view(), name='tenants'),
    path('users/', UserListCreateView.as_view(), name='users'),
    path('super-admin/stats/', SuperAdminDashboardView.as_view(), name='super-admin-stats'),
    path('owner/dashboard/', OwnerDashboardView.as_view(), name='owner-dashboard'),
    path('tenants/<uuid:pk>/', TenantDetailView.as_view(), name='tenant-detail'),
]