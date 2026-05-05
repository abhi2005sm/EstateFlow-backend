# from rest_framework import generics, status
# from rest_framework.views import APIView
# from rest_framework.response import Response
# from rest_framework.permissions import IsAuthenticated
# from django.db.models import Sum, Q
# from django.utils import timezone
# from decimal import Decimal

# from .models import Owner, Tenant, UserProfile
# from .serializers import OwnerSerializer, TenantSerializer, UserProfileSerializer
# from .permissions import IsSuperAdmin 

# # --- ORIGINAL VIEWS (Untouched functionality) ---

# class OwnerListCreateView(generics.ListCreateAPIView):
#     queryset = Owner.objects.all()
#     serializer_class = OwnerSerializer

# class TenantListCreateView(generics.ListCreateAPIView):
#     serializer_class = TenantSerializer
#     permission_classes = [IsAuthenticated]

#     def get_queryset(self):
#         return Tenant.objects.filter(owner_id=self.request.user.id).annotate(
#             rent_paid=Sum('userprofiles__rent_amount', filter=Q(userprofiles__rent_status='Paid')),
#             rent_due=Sum('userprofiles__due_amount')
#         )

#     def perform_create(self, serializer):
#         serializer.save(owner_id=self.request.user.id)

# class UserListCreateView(generics.ListCreateAPIView):
#     queryset = UserProfile.objects.all()
#     serializer_class = UserProfileSerializer
#     permission_classes = [IsAuthenticated]


# # --- SUPER ADMIN DASHBOARD VIEW ---

# class SuperAdminDashboardView(APIView):
#     permission_classes = [IsAuthenticated] # You can switch this to [IsSuperAdmin]

#     def get(self, request):
#         now = timezone.now()
        
#         total_buildings = Tenant.objects.count()
#         total_tenants = UserProfile.objects.count()
        
#         active_owners = Owner.objects.filter(
#             is_active_subscriber=True
#         ).exclude(subscription_end_date__lt=now).count()
        
#         expired_owners = Owner.objects.filter(
#             subscription_end_date__lt=now
#         ).count()

#         recent_owners = Owner.objects.all().order_by('-subscription_start_date')[:5]
#         owners_data = [
#             {
#                 "email": o.email,
#                 "buildings": o.tenants.count(),
#                 "status": "Expired" if o.has_expired else "Active"
#             } for o in recent_owners
#         ]

#         return Response({
#             "total_buildings": total_buildings,
#             "total_tenants": total_tenants,
#             "active_owners": active_owners,
#             "expired_owners": expired_owners,
#             "recent_owners": owners_data
#         })


# # --- NEW OWNER PORTAL DASHBOARD VIEW ---

# class OwnerDashboardView(APIView):
#     permission_classes = [IsAuthenticated]

#     def get(self, request):
#         owner_id = request.user.id
        
#         buildings = Tenant.objects.filter(owner_id=owner_id)
#         renters = UserProfile.objects.filter(tenant__owner_id=owner_id)

#         # Property Overview
#         total_buildings = buildings.count()
#         residential = buildings.filter(tenant_type='Residential').count()
#         commercial = buildings.filter(tenant_type='Commercial').count()
        
#         total_units_dict = buildings.aggregate(total=Sum('total_units'))
#         total_units = total_units_dict['total'] or 0
        
#         occupied_units = renters.count()
#         vacant_units = total_units - occupied_units

#         # Rent Summary
#         paid_renters = renters.filter(rent_status='Paid')
#         unpaid_renters = renters.filter(rent_status='Unpaid')

#         total_collected_dict = paid_renters.aggregate(total=Sum('rent_amount'))
#         total_collected = total_collected_dict['total'] or Decimal('0.00')

#         total_due_dict = renters.aggregate(total=Sum('due_amount'))
#         total_due = total_due_dict['total'] or Decimal('0.00')

#         # Defaulters List
#         defaulters = unpaid_renters.filter(due_amount__gt=0).select_related('tenant')
#         defaulters_data = [
#             {
#                 "name": r.name,
#                 "phone_number": r.phone_number,
#                 "building_name": r.tenant.name,
#                 "due_amount": r.due_amount
#             } for r in defaulters
#         ]

#         return Response({
#             "property_overview": {
#                 "total_buildings": total_buildings,
#                 "residential": residential,
#                 "commercial": commercial,
#                 "total_units": total_units,
#                 "occupied_units": occupied_units,
#                 "vacant_units": vacant_units
#             },
#             "rent_summary": {
#                 "total_collected": total_collected,
#                 "total_due": total_due,
#                 "paid_units": paid_renters.count(),
#                 "unpaid_units": unpaid_renters.count()
#             },
#             "rent_defaulters": defaulters_data
#         })


from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied # <--- NEW IMPORT
from django.db.models import Sum, Q
from django.utils import timezone
from decimal import Decimal

from .models import Owner, Tenant, UserProfile
from .serializers import OwnerSerializer, TenantSerializer, UserProfileSerializer
from .permissions import IsSuperAdmin 

# --- ORIGINAL VIEWS ---

class OwnerListCreateView(generics.ListCreateAPIView):
    queryset = Owner.objects.all()
    serializer_class = OwnerSerializer

class TenantListCreateView(generics.ListCreateAPIView):
    serializer_class = TenantSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Tenant.objects.filter(owner_id=self.request.user.id).annotate(
            rent_paid=Sum('userprofiles__rent_amount', filter=Q(userprofiles__rent_status='Paid')),
            rent_due=Sum('userprofiles__due_amount')
        )

    def perform_create(self, serializer):
        serializer.save(owner_id=self.request.user.id)

# --- NEW VIEW FOR THE BUILDING DETAIL PAGE (Image 2) ---
class TenantDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = TenantSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        # Ensures an owner can only view/edit their own buildings
        return Tenant.objects.filter(owner_id=self.request.user.id).annotate(
            rent_paid=Sum('userprofiles__rent_amount', filter=Q(userprofiles__rent_status='Paid')),
            rent_due=Sum('userprofiles__due_amount')
        )

# --- UPDATED VIEW FOR THE RENTER MODAL (Image 2) ---
class UserListCreateView(generics.ListCreateAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        # Only return renters for this specific owner's buildings
        return UserProfile.objects.filter(tenant__owner_id=self.request.user.id)
    
    def perform_create(self, serializer):
        # Security: Ensure the building actually belongs to the logged-in owner
        tenant_building = serializer.validated_data.get('tenant')
        if tenant_building.owner_id != self.request.user.id:
            raise PermissionDenied("You can only add tenants to your own buildings.")
        serializer.save()


# --- SUPER ADMIN DASHBOARD VIEW (Untouched) ---
class SuperAdminDashboardView(APIView):
    permission_classes = [IsAuthenticated] 

    def get(self, request):
        now = timezone.now()
        
        total_buildings = Tenant.objects.count()
        total_tenants = UserProfile.objects.count()
        
        active_owners = Owner.objects.filter(
            is_active_subscriber=True
        ).exclude(subscription_end_date__lt=now).count()
        
        expired_owners = Owner.objects.filter(
            subscription_end_date__lt=now
        ).count()

        recent_owners = Owner.objects.all().order_by('-subscription_start_date')[:5]
        owners_data = [
            {
                "email": o.email,
                "buildings": o.tenants.count(),
                "status": "Expired" if o.has_expired else "Active"
            } for o in recent_owners
        ]

        return Response({
            "total_buildings": total_buildings,
            "total_tenants": total_tenants,
            "active_owners": active_owners,
            "expired_owners": expired_owners,
            "recent_owners": owners_data
        })

# --- NEW OWNER PORTAL DASHBOARD VIEW (Untouched) ---
class OwnerDashboardView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        owner_id = request.user.id
        
        buildings = Tenant.objects.filter(owner_id=owner_id)
        renters = UserProfile.objects.filter(tenant__owner_id=owner_id)

        # Property Overview
        total_buildings = buildings.count()
        residential = buildings.filter(tenant_type='Residential').count()
        commercial = buildings.filter(tenant_type='Commercial').count()
        
        total_units_dict = buildings.aggregate(total=Sum('total_units'))
        total_units = total_units_dict['total'] or 0
        
        occupied_units = renters.count()
        vacant_units = total_units - occupied_units

        # Rent Summary
        paid_renters = renters.filter(rent_status='Paid')
        unpaid_renters = renters.filter(rent_status='Unpaid')

        total_collected_dict = paid_renters.aggregate(total=Sum('rent_amount'))
        total_collected = total_collected_dict['total'] or Decimal('0.00')

        total_due_dict = renters.aggregate(total=Sum('due_amount'))
        total_due = total_due_dict['total'] or Decimal('0.00')

        # Defaulters List
        defaulters = unpaid_renters.filter(due_amount__gt=0).select_related('tenant')
        defaulters_data = [
            {
                "name": r.name,
                "phone_number": r.phone_number,
                "building_name": r.tenant.name,
                "due_amount": r.due_amount
            } for r in defaulters
        ]

        return Response({
            "property_overview": {
                "total_buildings": total_buildings,
                "residential": residential,
                "commercial": commercial,
                "total_units": total_units,
                "occupied_units": occupied_units,
                "vacant_units": vacant_units
            },
            "rent_summary": {
                "total_collected": total_collected,
                "total_due": total_due,
                "paid_units": paid_renters.count(),
                "unpaid_units": unpaid_renters.count()
            },
            "rent_defaulters": defaulters_data
        })