from rest_framework import generics, status, serializers
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied, ValidationError
from django.db.models import Sum, Q, Count
from django.utils import timezone
from decimal import Decimal
from django.shortcuts import get_object_or_404

from .models import Owner, Building, Tenant, Unit, Payment, MaintenanceRequest
from .serializers import OwnerSerializer, BuildingSerializer, TenantSerializer, UnitSerializer, PaymentSerializer, MaintenanceRequestSerializer

class SuperAdminOwnerListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if self.request.user.role != 'superadmin':
            raise PermissionDenied("Only super admins can view all owners.")
        
        return Owner.objects.annotate(
            # Added distinct=True to prevent SQL join duplication bugs
            total_buildings=Count('buildings', distinct=True),
            residential_count=Count('buildings', filter=Q(buildings__building_type='Residential'), distinct=True),
            commercial_count=Count('buildings', filter=Q(buildings__building_type='Commercial'), distinct=True),
            
            # The Magic Line: Reaching through buildings to count tenants
            total_tenants=Count('buildings__tenants', distinct=True) 
        ).order_by('owner_id')

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        
        owners_data = []
        for owner in queryset:
            owners_data.append({
                "owner_id": owner.owner_id,
                "owner_code": owner.owner_code,
                "name": owner.name,
                "email": owner.email,
                "phone_number": owner.phone_number,
                "is_active": owner.is_active,
                "total_buildings": getattr(owner, 'total_buildings', 0),
                "residential_count": getattr(owner, 'residential_count', 0),
                "commercial_count": getattr(owner, 'commercial_count', 0),
                
                # Expose the new count to the JSON response
                "total_tenants": getattr(owner, 'total_tenants', 0) 
            })

        return Response({
            "summary": {"total_owners": queryset.count()},
            "owners": owners_data
        })

class SuperAdminOwnerDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Owner.objects.all()
    serializer_class = OwnerSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'owner_id' 

    def get_object(self):
        if self.request.user.role != 'superadmin':
            raise PermissionDenied("Only super admins can view owner details.")
        return super().get_object()

class OwnerListCreateView(generics.ListCreateAPIView):
    queryset = Owner.objects.all()
    serializer_class = OwnerSerializer
    permission_classes = [IsAuthenticated]

class BuildingListCreateView(generics.ListCreateAPIView):
    serializer_class = BuildingSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Building.objects.filter(owner_id=self.request.user.id)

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
        return Building.objects.filter(owner_id=self.request.user.id).annotate(
            rent_paid=Sum('tenants__rent_amount', filter=Q(tenants__rent_status='Paid')),
            rent_due=Sum('tenants__due_amount')
        )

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
        # Prevent deleting occupied units
        if instance.is_occupied:
            raise ValidationError("Cannot delete this unit because it is currently occupied. Please remove the tenant first.")
            
        # Soft delete
        instance.is_active = False
        instance.save()

class UnitListCreateView(generics.ListCreateAPIView):
    serializer_class = UnitSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        building_id = self.kwargs.get('building_id')
        building = get_object_or_404(Building, building_id=building_id)
        
        if str(building.owner_id) != str(self.request.user.id):
            raise PermissionDenied("You can only view units in your own buildings.")

        # Correctly grab the query param
        is_past = self.request.query_params.get('status', 'active') == 'past'
        
        # Ensure we are returning a valid QuerySet and explicitly filtering by is_active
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

class TenantListCreateView(generics.CreateAPIView):
    serializer_class = TenantSerializer
    permission_classes = [IsAuthenticated]
    
    def perform_create(self, serializer):
        unit_code = self.request.data.get('unit_code')
        unit = get_object_or_404(Unit, unit_code=unit_code)

        if str(unit.building.owner_id) != str(self.request.user.id):
            raise PermissionDenied("You can only add tenants to units in your own buildings.")
             
        if unit.is_occupied:
             raise serializers.ValidationError({"unit": "This unit is already occupied."})

        serializer.save(unit=unit, building=unit.building)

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
            # FIX: Change status_text.HTTP_200_OK to status.HTTP_200_OK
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

        # THE FIX: Only count as fully paid if status is explicitly 'Paid'
        paid_tenants = tenants.filter(rent_status='Paid')
        
        # THE FIX: Anyone with a due_amount > 0 is considered unpaid/partial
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

    def perform_update(self, serializer):
        # Strict constraint: Only owners can approve
        if self.request.user.role != 'owner':
            raise PermissionDenied("Only owners can approve payments.")

        payment = self.get_object()
        
        if str(payment.tenant.building.owner_id) != str(self.request.user.id):
            raise PermissionDenied("You do not own the building this tenant resides in.")

        new_status = self.request.data.get('approval_status')
        if new_status not in ['Approved', 'Rejected']:
            raise ValidationError("You must provide an approval_status of 'Approved' or 'Rejected'.")

        tenant = payment.tenant

        if new_status == 'Approved':
            payment.status = 'Paid'
            payment.payment_date = timezone.now().date()
            
            # THE FIX: Deduct the exact amount paid from the due amount
            tenant.due_amount = tenant.due_amount - payment.amount
            
            # Smart Status Check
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
            # If rejected, we don't change the tenant's due amount.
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
        if request.user.role not in ['owner', 'superadmin']:
            raise PermissionDenied("Only owners can view their profile.")
            
        owner = get_object_or_404(Owner, owner_id=request.user.id)
        serializer = OwnerSerializer(owner)
        return Response(serializer.data, status=status.HTTP_200_OK)
    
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

    # The Soft Delete Logic
    def perform_destroy(self, instance):
        if instance.unit:
            # 1. Save their unit number for historical records
            instance.past_unit_identifier = f"{instance.unit.unit_type} - Unit {instance.unit.unit_number}"
            # 2. Mark the unit as vacant
            instance.unit.is_occupied = False
            instance.unit.save()
            # 3. Sever the OneToOne tie so a new tenant can move in
            instance.unit = None 
        
        # 4. Soft delete the tenant
        instance.is_active = False
        instance.save()
    
class TenantPaymentHistoryView(generics.ListAPIView):
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        tenant_id = self.kwargs.get('tenant_id')
        user = self.request.user
        tenant = get_object_or_404(Tenant, tenant_id=tenant_id)

        # Security Checks
        if user.role == 'owner' and str(tenant.building.owner_id) != str(user.id):
            raise PermissionDenied("You do not have permission to view this tenant's payments.")
        
        # Superadmins can view any, and Tenants can only view their own
        elif user.role == 'tenant' and str(user.id) != str(tenant_id):
            raise PermissionDenied("You can only view your own payment history.")

        return Payment.objects.filter(tenant=tenant).order_by('-created_at')
    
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
        # Filter requests where the tenant's building belongs to this owner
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
        
        # ---> ADD THIS SECURITY CHECK <---
        if req.status == 'Resolved':
            raise ValidationError("This request has already been resolved and cannot be updated.")
            
        if str(req.tenant.building.owner_id) != str(self.request.user.id):
            raise PermissionDenied("You do not own this building.")
            
        new_status = self.request.data.get('status', req.status)
        owner_reply = self.request.data.get('owner_reply', req.owner_reply)
        
        serializer.save(status=new_status, owner_reply=owner_reply)