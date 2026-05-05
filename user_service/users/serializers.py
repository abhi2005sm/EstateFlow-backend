from rest_framework import serializers
from .models import Owner, Tenant, UserProfile

class OwnerSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField()
    class Meta:
        model = Owner
        fields = '__all__'

class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserProfile
        fields = '__all__'

class TenantSerializer(serializers.ModelSerializer):
    # Calculated dynamically in the views for the Owner Portal UI
    rent_paid = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    rent_due = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    userprofiles = UserProfileSerializer(many=True, read_only=True) # Nests renters inside building

    class Meta:
        model = Tenant
        fields = '__all__'
        read_only_fields = ('owner',) # Set automatically by the view