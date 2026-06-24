from rest_framework import serializers
from .models import Owner, Building, Tenant, Unit, Payment, SecurityStaff, VisitorLog
from .models import MaintenanceRequest

# class OwnerSerializer(serializers.ModelSerializer):
#     owner_id = serializers.IntegerField() 
#     owner_code = serializers.CharField(read_only=True) 
#     class Meta:
#         model = Owner
#         fields = '__all__'

class OwnerSerializer(serializers.ModelSerializer):

    owner_id = serializers.IntegerField(required=True)

    owner_code = serializers.CharField(read_only=True)

    class Meta:
        model = Owner

        fields = [
            'owner_id',
            'owner_code',
            'name',
            'email',
            'phone_number',
            'area_name',
            'city',
            'state',
            'zip_code',
            'is_active',
            'is_active_subscriber',
            'subscription_start_date',
            'subscription_end_date'
        ]

        read_only_fields = [
            'owner_code',
            'is_active',
            'is_active_subscriber',
            'subscription_start_date',
            'subscription_end_date'
        ]

class TenantSerializer(serializers.ModelSerializer):
    tenant_id = serializers.IntegerField() 
    class Meta:
        model = Tenant
        fields = '__all__'
        read_only_fields = ('building', 'unit')

class UnitSerializer(serializers.ModelSerializer):
    class Meta:
        model = Unit
        fields = '__all__'
        read_only_fields = ('building', 'unit_code', 'is_occupied')

class BuildingSerializer(serializers.ModelSerializer):
    floors_data = serializers.JSONField(write_only=True, required=False)
    units = UnitSerializer(many=True, read_only=True)
    
    count_1rk = serializers.SerializerMethodField()
    count_1bhk = serializers.SerializerMethodField()
    count_2bhk = serializers.SerializerMethodField()
    count_3bhk = serializers.SerializerMethodField()

    rent_paid = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    rent_due = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    
    class Meta:
        model = Building
        fields = (
            'building_id', 'owner', 'name', 'building_type', 
            'count_1rk', 'count_1bhk', 'count_2bhk', 'count_3bhk',
            'building_code', 'total_floors', 'total_units',
            'price_1rk', 'price_1bhk', 'price_2bhk', 'price_3bhk',
            'rent_paid', 'rent_due', 
            'floors_data', 
            'units' 
        )
        read_only_fields = ('owner', 'building_code', 'total_units') 

    def get_count_1rk(self, obj): return obj.units.filter(unit_type='1 RK').count()
    def get_count_1bhk(self, obj): return obj.units.filter(unit_type='1 BHK').count()
    def get_count_2bhk(self, obj): return obj.units.filter(unit_type='2 BHK').count()
    def get_count_3bhk(self, obj): return obj.units.filter(unit_type='3 BHK').count()

    def create(self, validated_data):
        floors_data = validated_data.pop('floors_data', [])
        building = Building.objects.create(**validated_data)
        
        building.save() 
        
        for floor in floors_data:
            floor_num = floor.get('floor_number')
            for unit_data in floor.get('units', []):
                u_type = unit_data.get('unit_type')
                u_num = unit_data.get('unit_number')
                
                price = 0
                if u_type == '1 RK': price = building.price_1rk
                elif u_type == '1 BHK': price = building.price_1bhk
                elif u_type == '2 BHK': price = building.price_2bhk
                elif u_type == '3 BHK': price = building.price_3bhk

                Unit.objects.create(
                    building=building,
                    floor_number=floor_num,
                    unit_number=u_num,
                    unit_type=u_type,
                    price=price
                )
        
        building.total_units = building.units.count()
        building.save()
        return building

class PaymentSerializer(serializers.ModelSerializer):
    tenant_name = serializers.CharField(source='tenant.name', read_only=True)
    unit_code = serializers.CharField(source='tenant.unit.unit_code', read_only=True)

    class Meta:
        model = Payment
        fields = '__all__'
        read_only_fields = ('tenant', 'approval_status', 'status', 'payment_date')

class MaintenanceRequestSerializer(serializers.ModelSerializer):
    tenant_name = serializers.CharField(source='tenant.name', read_only=True)
    unit_code = serializers.CharField(source='tenant.unit.unit_code', read_only=True)
    building_name = serializers.CharField(source='tenant.building.name', read_only=True)

    class Meta:
        model = MaintenanceRequest
        fields = '__all__'
        read_only_fields = ['tenant', 'status', 'owner_reply'] # Tenants shouldn't edit these directly on creation

class SecurityStaffSerializer(serializers.ModelSerializer):
    building_name = serializers.CharField(source='building.name', read_only=True)

    class Meta:
        model = SecurityStaff
        fields = '__all__'

class VisitorLogSerializer(serializers.ModelSerializer):
    building_name = serializers.CharField(source='building.name', read_only=True)
    tenant_name_display = serializers.CharField(source='tenant.name', read_only=True)

    class Meta:
        model = VisitorLog
        fields = '__all__'