from rest_framework import generics
from .models import Owner, Tenant, UserProfile
from .serializers import OwnerSerializer, TenantSerializer, UserProfileSerializer
from .permissions import IsSuperAdmin, IsOwner, IsTenantOwner

# --- SUPER ADMIN VIEWS ---
class OwnerListCreateView(generics.ListCreateAPIView):
    queryset = Owner.objects.all()
    serializer_class = OwnerSerializer
    permission_classes = [IsSuperAdmin]

# --- OWNER VIEWS ---
class TenantListCreateView(generics.ListCreateAPIView):
    serializer_class = TenantSerializer
    permission_classes = [IsOwner]

    def get_queryset(self):
        # Owners only see their own tenants
        # Assuming the token's user_id matches the Owner model's ID
        return Tenant.objects.filter(owner_id=self.request.user.id)

    def perform_create(self, serializer):
        serializer.save(owner_id=self.request.user.id)

# --- TENANT OWNER VIEWS ---
class UserListCreateView(generics.ListCreateAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [IsTenantOwner]

    def get_queryset(self):
        # MULTI-TENANT LOGIC: Strict data isolation
        return UserProfile.objects.filter(tenant_id=self.request.user.tenant_id)

    def perform_create(self, serializer):
        # Force the new user to belong to the creator's tenant
        serializer.save(tenant_id=self.request.user.tenant_id)