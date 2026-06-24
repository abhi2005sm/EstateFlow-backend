from rest_framework import generics, status, serializers
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied, ValidationError
from django.db.models import Sum, Q, Count
from django.db import transaction  # <--- NEW: Transaction support
from django.utils import timezone
from decimal import Decimal
from django.shortcuts import get_object_or_404
from django.http import JsonResponse
from django.db import connection

def health_check(request):
    """Liveness and readiness check for User Service database connectivity"""
    try:
        connection.ensure_connection()
        return JsonResponse({"status": "healthy", "service": "user_service", "database": "connected"}, status=200)
    except Exception as e:
        return JsonResponse({"status": "unhealthy", "service": "user_service", "error": str(e)}, status=503)

from .models import Owner, Building, Tenant, Unit, Payment, MaintenanceRequest, SecurityStaff, VisitorLog
from .serializers import (
    OwnerSerializer, BuildingSerializer, TenantSerializer, UnitSerializer, 
    PaymentSerializer, MaintenanceRequestSerializer, SecurityStaffSerializer, VisitorLogSerializer
)

# ==========================================
# SUPER ADMIN VIEWS
# ==========================================

class SuperAdminOwnerListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if self.request.user.role != 'superadmin':
            raise PermissionDenied("Only super admins can view all owners.")
        
        return Owner.objects.annotate(
            total_buildings=Count('buildings', distinct=True),
            residential_count=Count('buildings', filter=Q(buildings__building_type='Residential'), distinct=True),
            commercial_count=Count('buildings', filter=Q(buildings__building_type='Commercial'), distinct=True),
            total_tenants=Count('buildings__tenants', distinct=True) 
        ).order_by('owner_id')

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        
        # Paginate the response using DRF's built-in pagination
        page = self.paginate_queryset(queryset)
        if page is not None:
            owners_data = self._format_owners_data(page)
            return self.get_paginated_response({
                "summary": {"total_owners": queryset.count()},
                "owners": owners_data
            })

        owners_data = self._format_owners_data(queryset)
        return Response({
            "summary": {"total_owners": queryset.count()},
            "owners": owners_data
        })

    def _format_owners_data(self, owners):
        return [{
            "owner_id": owner.owner_id,
            "owner_code": owner.owner_code,
            "name": owner.name,
            "email": owner.email,
            "phone_number": owner.phone_number,
            "is_active": owner.is_active,
            "total_buildings": getattr(owner, 'total_buildings', 0),
            "residential_count": getattr(owner, 'residential_count', 0),
            "commercial_count": getattr(owner, 'commercial_count', 0),
            "total_tenants": getattr(owner, 'total_tenants', 0) 
        } for owner in owners]


class SuperAdminOwnerDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Owner.objects.all()
    serializer_class = OwnerSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'owner_id' 

    def get_object(self):
        if self.request.user.role != 'superadmin':
            raise PermissionDenied("Only super admins can view owner details.")
        return super().get_object()


class SuperAdminDashboardView(APIView):
    permission_classes = [IsAuthenticated] 

    def get(self, request):
        now = timezone.now()
        total_buildings = Building.objects.count()
        total_tenants = Tenant.objects.count()
        
        active_owners = Owner.objects.filter(is_active_subscriber=True).exclude(subscription_end_date__lt=now).count()
        expired_owners = Owner.objects.filter(subscription_end_date__lt=now).count()

        recent_owners = Owner.objects.all().order_by('-subscription_start_date')[:5]
        owners_data = [
            {
                "email": o.email,
                "name": o.name,
                "buildings_count": o.buildings.count(),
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

# ==========================================
# OWNER & PROPERTY VIEWS
# ==========================================

# class OwnerListCreateView(generics.ListCreateAPIView):
#     serializer_class = OwnerSerializer
#     permission_classes = [IsAuthenticated]

#     def get_queryset(self):
#         if self.request.user.role != 'superadmin':
#             raise PermissionDenied("Only superadmins can access owners registry.")
#         return Owner.objects.all()

#     def perform_create(self, serializer):
#         if self.request.user.role != 'superadmin':
#             raise PermissionDenied("Only superadmins can create new owner records.")
#         serializer.save()
class OwnerListCreateView(generics.ListCreateAPIView):

    serializer_class = OwnerSerializer

    permission_classes = [IsAuthenticated]

    def get_queryset(self):

        if self.request.user.role != 'superadmin':
            raise PermissionDenied(
                "Only superadmins can access owners registry."
            )

        return Owner.objects.all()

    def create(self, request, *args, **kwargs):

        if request.user.role != 'superadmin':

            raise PermissionDenied(
                "Only superadmins can create new owner records."
            )

        serializer = self.get_serializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        owner = serializer.save()

        return Response(
            OwnerSerializer(owner).data,
            status=status.HTTP_201_CREATED
        )

class BuildingListCreateView(generics.ListCreateAPIView):
    serializer_class = BuildingSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        # OPTIMIZATION: prefetch_related fixes N+1 query loops
        return Building.objects.prefetch_related('tenants', 'units').filter(owner_id=self.request.user.id).annotate(
            rent_paid=Sum('tenants__rent_amount', filter=Q(tenants__rent_status='Paid')),
            rent_due=Sum('tenants__due_amount')
        )

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        
        residential_count = queryset.filter(building_type='Residential').count()
        commercial_count = queryset.filter(building_type='Commercial').count()
        
        building_names = [f"{b.name} ({'R' if b.building_type == 'Residential' else 'C'})" for b in queryset]

        return Response({
            "summary": {
                "total_buildings": queryset.count(),
                "residential_count": residential_count,
                "commercial_count": commercial_count,
                "building_names": building_names
            },
            "buildings": serializer.data
        })

    def perform_create(self, serializer):
        serializer.save(owner_id=self.request.user.id)


class BuildingDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = BuildingSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'building_id'

    def get_queryset(self):
        return Building.objects.prefetch_related('tenants', 'units').filter(owner_id=self.request.user.id).annotate(
            rent_paid=Sum('tenants__rent_amount', filter=Q(tenants__rent_status='Paid')),
            rent_due=Sum('tenants__due_amount')
        )


class UnitListCreateView(generics.ListCreateAPIView):
    serializer_class = UnitSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        building_id = self.kwargs.get('building_id')
        building = get_object_or_404(Building, building_id=building_id)
        
        if str(building.owner_id) != str(self.request.user.id):
            raise PermissionDenied("You can only view units in your own buildings.")

        is_past = self.request.query_params.get('status', 'active') == 'past'
        
        if is_past:
             return Unit.objects.filter(building=building, is_active=False).order_by('floor_number', 'unit_number')
        else:
             return Unit.objects.filter(building=building, is_active=True).order_by('floor_number', 'unit_number')

    def perform_create(self, serializer):
        building_id = self.kwargs.get('building_id')
        building = get_object_or_404(Building, building_id=building_id)
        
        if str(building.owner_id) != str(self.request.user.id):
            raise PermissionDenied("You can only add units to your own buildings.")
            
        serializer.save(building=building, is_occupied=False, is_active=True)


class UnitDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Unit.objects.all()
    serializer_class = UnitSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'unit_code' 

    def get_object(self):
        unit = super().get_object()
        if str(unit.building.owner_id) != str(self.request.user.id):
            raise PermissionDenied("You can only access units in your own buildings.")
        return unit

    def perform_destroy(self, instance):
        if instance.is_occupied:
            raise ValidationError("Cannot delete this unit because it is currently occupied. Please remove the tenant first.")
            
        instance.is_active = False
        instance.save()


class OwnerDashboardView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        owner_id = request.user.id
        buildings = Building.objects.filter(owner_id=owner_id)
        tenants = Tenant.objects.filter(building__owner_id=owner_id, is_active=True)

        total_buildings = buildings.count()
        residential = buildings.filter(building_type='Residential').count()
        commercial = buildings.filter(building_type='Commercial').count()
        
        total_units_dict = buildings.aggregate(total=Sum('total_units'))
        total_units = total_units_dict['total'] or 0
        
        occupied_units = tenants.count()
        vacant_units = total_units - occupied_units

        paid_tenants = tenants.filter(rent_status='Paid')
        unpaid_tenants = tenants.filter(due_amount__gt=0)

        total_collected_dict = paid_tenants.aggregate(total=Sum('rent_amount'))
        total_collected = total_collected_dict['total'] or Decimal('0.00')

        total_due_dict = tenants.aggregate(total=Sum('due_amount'))
        total_due = total_due_dict['total'] or Decimal('0.00')

        defaulters = unpaid_tenants.filter(due_amount__gt=0).select_related('building')
        defaulters_data = [
            {
                "name": t.name,
                "phone_number": t.phone_number,
                "building_name": t.building.name,
                "due_amount": t.due_amount
            } for t in defaulters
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
                "paid_units": paid_tenants.count(),
                "unpaid_units": unpaid_tenants.count()
            },
            "rent_defaulters": defaulters_data
        })

# ==========================================
# TENANT MANAGEMENT VIEWS
# ==========================================

class TenantListCreateView(generics.ListCreateAPIView):
    serializer_class = TenantSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Tenant.objects.filter(building__owner_id=self.request.user.id)
    
    @transaction.atomic # <--- CRITICAL FIX: Locks the DB state during the dual-save
    def perform_create(self, serializer):
        unit_code = self.request.data.get('unit_code')
        unit = get_object_or_404(Unit, unit_code=unit_code)

        if str(unit.building.owner_id) != str(self.request.user.id):
            raise PermissionDenied("You can only add tenants to units in your own buildings.")
             
        if unit.is_occupied:
             raise serializers.ValidationError({"unit": "This unit is already occupied."})

        serializer.save(unit=unit, building=unit.building)

        unit.is_occupied = True
        unit.save()


class TenantDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Tenant.objects.all()
    serializer_class = TenantSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'tenant_id'

    def get_object(self):
        tenant = super().get_object()
        user = self.request.user
        
        if user.role == 'superadmin':
            raise PermissionDenied("Superadmin can only view owner details, not tenant details.")
            
        if user.role == 'owner':
            if str(tenant.building.owner_id) != str(user.id):
                raise PermissionDenied("You do not have permission to view or edit this tenant.")
            return tenant
            
        raise PermissionDenied("You do not have permission to access this profile.")

    @transaction.atomic # <--- CRITICAL FIX: Prevents unit stranding if soft delete crashes
    def perform_destroy(self, instance):
        if instance.unit:
            instance.past_unit_identifier = f"{instance.unit.unit_type} - Unit {instance.unit.unit_number}"
            instance.unit.is_occupied = False
            instance.unit.save()
            instance.unit = None 
        
        instance.is_active = False
        instance.save()


class TenantsByBuildingView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, building_id):
        building = get_object_or_404(Building, building_id=building_id)
        
        if str(building.owner_id) != str(request.user.id):
            raise PermissionDenied("You can only view tenants in your own buildings.")

        is_past = request.query_params.get('status') == 'past'
        tenants = Tenant.objects.filter(building=building, is_active=not is_past).order_by('-tenant_id')
        
        if not tenants.exists():
            status_text = "past" if is_past else "active"
            return Response({"message": f"No {status_text} tenants found."}, status=status.HTTP_200_OK)

        serializer = TenantSerializer(tenants, many=True)
        return Response({
            "building_name": building.name,
            "total_tenants": tenants.count(),
            "tenants": serializer.data
        }, status=status.HTTP_200_OK)


class TenantByUnitView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, unit_code):
        unit = get_object_or_404(Unit, unit_code=unit_code)

        if str(unit.building.owner_id) != str(request.user.id):
            raise PermissionDenied("You can only view units in your own buildings.")

        try:
            tenant = Tenant.objects.get(unit=unit)
            serializer = TenantSerializer(tenant)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Tenant.DoesNotExist:
            return Response({"message": f"Unit {unit.unit_code} is currently vacant."}, status=status.HTTP_200_OK)

# ==========================================
# ACCOUNT PROFILE VIEWS
# ==========================================

class TenantProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role != 'tenant':
            raise PermissionDenied("Only tenants can view their profile.")
            
        tenant = get_object_or_404(Tenant, tenant_id=request.user.id)
        serializer = TenantSerializer(tenant)
        return Response(serializer.data, status=status.HTTP_200_OK)
    

class OwnerProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role == 'superadmin':
            return Response(
                {"message": "Superadmin profile handled separately inside account systems."}, 
                status=status.HTTP_403_FORBIDDEN
            )
            
        if request.user.role != 'owner':
            raise PermissionDenied("Only owners can view their operational profile data.")
            
        owner = get_object_or_404(Owner, owner_id=request.user.id)
        serializer = OwnerSerializer(owner)
        return Response(serializer.data, status=status.HTTP_200_OK)

# ==========================================
# RENT LEDGER & PAYMENT VIEWS
# ==========================================

class TenantPaymentCreateView(generics.CreateAPIView):
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        if self.request.user.role != 'tenant':
            raise PermissionDenied("Only tenants can submit payments.")
        
        tenant = get_object_or_404(Tenant, tenant_id=self.request.user.id)
        serializer.save(tenant=tenant, approval_status='Pending', status='Unpaid')


class OwnerPendingPaymentsView(generics.ListAPIView):
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if self.request.user.role != 'owner':
            raise PermissionDenied("Only owners can view pending payments.")
            
        return Payment.objects.filter(
            tenant__building__owner_id=self.request.user.id,
            approval_status='Pending'
        ).order_by('-created_at')


class OwnerApprovePaymentView(generics.UpdateAPIView):
    queryset = Payment.objects.all()
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'payment_id'

    @transaction.atomic # <--- CRITICAL FIX: Locks financial ledge state transitions
    def perform_update(self, serializer):
        if self.request.user.role != 'owner':
            raise PermissionDenied("Only owners can approve payments.")

        payment = self.get_object()

        if payment.status != 'Unpaid' or payment.approval_status != 'Pending':
             raise ValidationError("This payment has already been processed.")
        
        if str(payment.tenant.building.owner_id) != str(self.request.user.id):
            raise PermissionDenied("You do not own the building this tenant resides in.")

        new_status = self.request.data.get('approval_status')
        if new_status not in ['Approved', 'Rejected']:
            raise ValidationError("You must provide an approval_status of 'Approved' or 'Rejected'.")

        tenant = payment.tenant

        if new_status == 'Approved':
            payment.status = 'Paid'
            payment.payment_date = timezone.now().date()
            
            tenant.due_amount = tenant.due_amount - payment.amount
            
            if tenant.due_amount <= 0:
                tenant.due_amount = Decimal('0.00')
                tenant.rent_status = 'Paid'
            elif tenant.due_amount < tenant.rent_amount:
                tenant.rent_status = 'Partial'
            else:
                tenant.rent_status = 'Unpaid'
                
            tenant.save()
            
        elif new_status == 'Rejected':
            payment.status = 'Unpaid'
            tenant.save()

        serializer.save(
            approval_status=new_status, 
            status=payment.status, 
            payment_date=payment.payment_date
        )


class PaymentHistoryView(generics.ListAPIView):
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        
        if user.role == 'owner':
            return Payment.objects.filter(
                tenant__building__owner_id=user.id
            ).order_by('-created_at')
            
        elif user.role == 'tenant':
            return Payment.objects.filter(
                tenant_id=user.id
            ).order_by('-created_at')
            
        else:
            raise PermissionDenied("You do not have permission to view payment history.")
        

class TenantPaymentHistoryView(generics.ListAPIView):
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        tenant_id = self.kwargs.get('tenant_id')
        user = self.request.user
        tenant = get_object_or_404(Tenant, tenant_id=tenant_id)

        if user.role == 'owner' and str(tenant.building.owner_id) != str(user.id):
            raise PermissionDenied("You do not have permission to view this tenant's payments.")
        
        elif user.role == 'tenant' and str(user.id) != str(tenant_id):
            raise PermissionDenied("You can only view your own payment history.")

        return Payment.objects.filter(tenant=tenant).order_by('-created_at')

# ==========================================
# MAINTENANCE TICKETING VIEWS
# ==========================================

class TenantMaintenanceView(generics.ListCreateAPIView):
    serializer_class = MaintenanceRequestSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if self.request.user.role != 'tenant':
            raise PermissionDenied("Only tenants can access this.")
        return MaintenanceRequest.objects.filter(tenant__tenant_id=self.request.user.id).order_by('-created_at')

    def perform_create(self, serializer):
        if self.request.user.role != 'tenant':
            raise PermissionDenied("Only tenants can raise maintenance requests.")
        tenant = get_object_or_404(Tenant, tenant_id=self.request.user.id)
        serializer.save(tenant=tenant)


class OwnerMaintenanceListView(generics.ListAPIView):
    serializer_class = MaintenanceRequestSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if self.request.user.role != 'owner':
            raise PermissionDenied("Only owners can access this.")
        return MaintenanceRequest.objects.filter(
            tenant__building__owner_id=self.request.user.id
        ).order_by('-created_at')


class OwnerMaintenanceDetailView(generics.UpdateAPIView):
    serializer_class = MaintenanceRequestSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'request_id'

    def get_queryset(self):
        return MaintenanceRequest.objects.all()

    def perform_update(self, serializer):
        if self.request.user.role != 'owner':
            raise PermissionDenied("Only owners can update maintenance requests.")
        
        req = self.get_object()
        
        if req.status == 'Resolved':
            raise ValidationError("This request has already been resolved and cannot be updated.")
            
        if str(req.tenant.building.owner_id) != str(self.request.user.id):
            raise PermissionDenied("You do not own this building.")
            
        serializer.save(status=new_status, owner_reply=owner_reply)

# ==========================================
# SECURITY STAFF & VISITOR LOG VIEWS
# ==========================================

class SecurityStaffListCreateView(generics.ListCreateAPIView):
    serializer_class = SecurityStaffSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.role == 'owner':
            return SecurityStaff.objects.filter(building__owner_id=user.id).order_by('-created_at')
        elif user.role == 'security':
            # Security staff checking their own profiles
            return SecurityStaff.objects.filter(staff_id=user.id)
        elif user.role == 'superadmin':
            return SecurityStaff.objects.all().order_by('-created_at')
        # Tenants might want to see staff on duty at their building
        try:
            tenant = Tenant.objects.get(tenant_id=user.id)
            return SecurityStaff.objects.filter(building=tenant.building).order_by('-created_at')
        except Tenant.DoesNotExist:
            return SecurityStaff.objects.none()

    def perform_create(self, serializer):
        if self.request.user.role != 'owner':
            raise PermissionDenied("Only owners can register security staff.")
        
        building_id = self.request.data.get('building')
        building = get_object_or_404(Building, building_id=building_id)
        if str(building.owner_id) != str(self.request.user.id):
            raise PermissionDenied("You can only assign staff to your own buildings.")
            
        serializer.save(owner_id=self.request.user.id, building=building)


class VisitorLogListCreateView(generics.ListCreateAPIView):
    serializer_class = VisitorLogSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.role == 'owner':
            return VisitorLog.objects.filter(building__owner_id=user.id).order_by('-created_at')
        elif user.role == 'tenant':
            # Tenants see visitors for their unit or their specific tenant record
            return VisitorLog.objects.filter(tenant_id=user.id).order_by('-created_at')
        elif user.role == 'security':
            # Security staff see visitors in the buildings they guard
            try:
                staff = SecurityStaff.objects.get(staff_id=user.id)
                return VisitorLog.objects.filter(building=staff.building).order_by('-created_at')
            except SecurityStaff.DoesNotExist:
                # Fallback: if not registered in SecurityStaff profile, return all logs they created
                return VisitorLog.objects.filter(security_staff_id=user.id).order_by('-created_at')
        elif user.role == 'superadmin':
            return VisitorLog.objects.all().order_by('-created_at')
        return VisitorLog.objects.none()

    def perform_create(self, serializer):
        user = self.request.user
        building_id = self.request.data.get('building')
        
        # If building_id is not supplied, try to auto-detect from user profile
        building = None
        tenant_obj = None
        staff_obj = None

        if user.role == 'tenant':
            tenant_obj = get_object_or_404(Tenant, tenant_id=user.id)
            building = tenant_obj.building
        elif user.role == 'security':
            try:
                staff_obj = SecurityStaff.objects.get(staff_id=user.id)
                building = staff_obj.building
            except SecurityStaff.DoesNotExist:
                pass

        if not building and building_id:
            building = get_object_or_404(Building, building_id=building_id)

        if not building:
            raise ValidationError("Building could not be determined for this visitor log.")

        # If tenant target is supplied, look it up
        tenant_id = self.request.data.get('tenant')
        if tenant_id:
            tenant_obj = get_object_or_404(Tenant, tenant_id=tenant_id)

        # Set default status depending on who creates it:
        # Tenants pre-approving: APPROVED
        # Security staff logging: PENDING (needs approval)
        status_val = 'APPROVED' if user.role == 'tenant' else 'PENDING'
        status_val = self.request.data.get('status', status_val)

        serializer.save(
            building=building,
            tenant=tenant_obj,
            security_staff=staff_obj,
            status=status_val
        )


class VisitorLogActionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, request_id):
        visitor_log = get_object_or_404(VisitorLog, request_id=request_id)
        
        # Security check: Only the targeted tenant or building owner can approve/reject
        user = request.user
        is_authorized = False
        
        if user.role == 'owner' and str(visitor_log.building.owner_id) == str(user.id):
            is_authorized = True
        elif user.role == 'tenant' and visitor_log.tenant and str(visitor_log.tenant.tenant_id) == str(user.id):
            is_authorized = True

        if not is_authorized:
            raise PermissionDenied("You do not have permission to approve/reject this visitor.")

        action = request.data.get('action')
        if action not in ['APPROVED', 'REJECTED', 'Approved', 'Rejected']:
            raise ValidationError("Invalid action. Must be APPROVED or REJECTED.")

        visitor_log.status = action.upper()
        visitor_log.save()

        return Response({
            "message": f"Visitor request {action.lower()} successfully.",
            "visitor_log": VisitorLogSerializer(visitor_log).data
        }, status=status.HTTP_200_OK)