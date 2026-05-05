from rest_framework.permissions import BasePermission

class IsSuperAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.role == 'super_admin')
        



class IsOwner(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.role == 'owner')

class IsTenantOwner(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.role == 'tenant_owner')