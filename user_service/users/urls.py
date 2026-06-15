from django.urls import path
from .views import (
    OwnerListCreateView,
    BuildingListCreateView,
    BuildingDetailView,
    TenantListCreateView,
    SuperAdminDashboardView,
    OwnerDashboardView,
    SuperAdminOwnerListView,      
    SuperAdminOwnerDetailView,
    TenantsByBuildingView, 
    TenantByUnitView,
    TenantPaymentCreateView, 
    OwnerPendingPaymentsView, 
    OwnerApprovePaymentView,
    PaymentHistoryView,
    TenantProfileView,
    OwnerProfileView,
    TenantDetailView,       # <--- The corrected name!
    TenantPaymentHistoryView,
    TenantMaintenanceView,
    OwnerMaintenanceListView,
    OwnerMaintenanceDetailView,
    UnitDetailView,
    UnitListCreateView,
    TenantListCreateView,
    SecurityStaffListCreateView,
    VisitorLogListCreateView,
    VisitorLogActionView
)

urlpatterns = [
    # Owner Management
    path('owners/', OwnerListCreateView.as_view(), name='owner-list-create'),
    path('owners/me/', OwnerProfileView.as_view(), name='owner-profile'),
    
    # Building Management 
    path('buildings/', BuildingListCreateView.as_view(), name='building-list-create'),
    path('buildings/<int:building_id>/', BuildingDetailView.as_view(), name='building-detail'),
    
    # Unit Management
    path('buildings/<int:building_id>/units/', UnitListCreateView.as_view(), name='unit-list-create'),
    path('units/<str:unit_code>/', UnitDetailView.as_view(), name='unit-detail'),
    
    # Tenant Management 
    path('tenants/', TenantListCreateView.as_view(), name='tenant-list-create'),
    path('tenants/<int:tenant_id>/', TenantDetailView.as_view(), name='tenant-detail'),
    path('tenants/<int:tenant_id>/payments/', TenantPaymentHistoryView.as_view(), name='tenant-specific-payments'),
    path('buildings/<int:building_id>/tenants/', TenantsByBuildingView.as_view(), name='tenants-by-building'),
    path('units/<str:unit_code>/tenant/', TenantByUnitView.as_view(), name='tenant-by-unit'),
    path('tenants/me/', TenantProfileView.as_view(), name='tenant-profile'),
    path('tenants/', TenantListCreateView.as_view(), name='tenant-list-create'),
    
    # Dashboards
    path('super-admin/dashboard/', SuperAdminDashboardView.as_view(), name='super-admin-dashboard'),
    path('owner/dashboard/', OwnerDashboardView.as_view(), name='owner-dashboard'),
    
    # Super Admin Endpoints
    path('super-admin/owners/', SuperAdminOwnerListView.as_view(), name='super-admin-owners'),
    path('super-admin/owners/<int:owner_id>/', SuperAdminOwnerDetailView.as_view(), name='super-admin-owner-detail'),
    
    # Payment Flow Routes
    path('payments/', PaymentHistoryView.as_view(), name='payment-history'), # <--- The corrected view!
    path('payments/submit/', TenantPaymentCreateView.as_view(), name='tenant-submit-payment'),
    path('payments/pending/', OwnerPendingPaymentsView.as_view(), name='owner-pending-payments'),
    path('payments/<int:payment_id>/approve/', OwnerApprovePaymentView.as_view(), name='owner-approve-payment'),
  
    # Maintenance URLs
    path('tenants/maintenance/', TenantMaintenanceView.as_view(), name='tenant-maintenance'),
    path('owners/maintenance/', OwnerMaintenanceListView.as_view(), name='owner-maintenance-list'),
    path('owners/maintenance/<int:request_id>/', OwnerMaintenanceDetailView.as_view(), name='owner-maintenance-detail'),

    # Security & Visitor Log Flow Routes
    path('security/staff/', SecurityStaffListCreateView.as_view(), name='security-staff'),
    path('security/visitors/', VisitorLogListCreateView.as_view(), name='security-visitors'),
    path('security/visitors/<int:request_id>/action/', VisitorLogActionView.as_view(), name='security-visitor-action'),
]
