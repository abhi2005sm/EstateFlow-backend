from django.db import models
from django.utils import timezone

class Owner(models.Model):
    owner_id = models.IntegerField(primary_key=True) 
    owner_code = models.CharField(max_length=20, unique=True, blank=True, null=True) 
    
    email = models.EmailField(unique=True)
    name = models.CharField(max_length=255, null=True, blank=True)
    phone_number = models.CharField(max_length=20, null=True, blank=True)
    street_address = models.CharField(max_length=255, null=True, blank=True)
    area_name = models.CharField(max_length=255, null=True, blank=True)
    city = models.CharField(max_length=100, null=True, blank=True)
    state = models.CharField(max_length=100, null=True, blank=True)
    zip_code = models.CharField(max_length=20, null=True, blank=True)
    country = models.CharField(max_length=100, default="United States")

    is_active = models.BooleanField(default=True) 
    is_active_subscriber = models.BooleanField(default=True)
    subscription_start_date = models.DateTimeField(auto_now_add=True)
    subscription_end_date = models.DateTimeField(null=True, blank=True)

    @property
    def has_expired(self):
        return timezone.now() > self.subscription_end_date if self.subscription_end_date else False

    def save(self, *args, **kwargs):
        if not self.owner_code:
            self.owner_code = f"o-{self.owner_id}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.owner_code} | {self.name}"

class Building(models.Model): 
    TYPE_CHOICES = (('Residential', 'Residential'), ('Commercial', 'Commercial'))
    
    building_id = models.BigAutoField(primary_key=True)
    building_code = models.CharField(max_length=20, unique=True, blank=True, null=True) 
    
    owner = models.ForeignKey(Owner, on_delete=models.CASCADE, related_name='buildings')
    name = models.CharField(max_length=255)
    building_type = models.CharField(max_length=50, choices=TYPE_CHOICES, default='Residential')
    
    total_floors = models.IntegerField(default=1)
    total_units = models.IntegerField(default=0) 
    
    price_1rk = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    price_1bhk = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    price_2bhk = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    price_3bhk = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if is_new and not self.building_code:
            self.building_code = f"b-{self.building_id}"
            self.save(update_fields=['building_code'])

    def __str__(self):
        return f"{self.building_code} | {self.name} ({self.owner.name})"

class Unit(models.Model):
    UNIT_TYPES = (('1 RK', '1 RK'), ('1 BHK', '1 BHK'), ('2 BHK', '2 BHK'), ('3 BHK', '3 BHK'))
    OCCUPANCY_CHOICES = (('Rent', 'Rent'), ('Lease', 'Lease')) 

    unit_id = models.BigAutoField(primary_key=True)
    unit_code = models.CharField(max_length=50, unique=True, blank=True, null=True) 
    
    building = models.ForeignKey(Building, on_delete=models.CASCADE, related_name='units')
    floor_number = models.IntegerField()
    unit_number = models.CharField(max_length=10) 
    unit_type = models.CharField(max_length=20, choices=UNIT_TYPES)
    
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    occupancy_type = models.CharField(max_length=20, choices=OCCUPANCY_CHOICES, default='Rent')
    is_occupied = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    def save(self, *args, **kwargs):
        if not self.unit_code:
            self.unit_code = f"{self.building.owner.owner_code}-{self.building.building_code}-{self.unit_number}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.unit_code} - {self.unit_type}"

class Tenant(models.Model): 
    # THE FIX: Added 'Partial' to STATUS_CHOICES
    STATUS_CHOICES = (('Paid', 'Paid'), ('Unpaid', 'Unpaid'), ('Partial', 'Partial'))
    OCCUPANCY_CHOICES = (('Rent', 'Rent'), ('Lease', 'Lease')) 
    TENANT_TYPES = (('Bachelor', 'Bachelor'), ('Spinster', 'Spinster'), ('Family', 'Family'), ('Office', 'Office'))
    DIET_CHOICES = (('Veg', 'Veg'), ('Non-Veg', 'Non-Veg'), ('Any', 'Any'))
    VACATE_STATUS_CHOICES = (('Active', 'Active'), ('Pending Confirmation', 'Pending Confirmation'), ('Vacated', 'Vacated'))

    tenant_id = models.IntegerField(primary_key=True) 
    email = models.EmailField(unique=True, null=True, blank=True)
    
    building = models.ForeignKey(Building, on_delete=models.CASCADE, related_name='tenants')
    unit = models.OneToOneField(Unit, on_delete=models.SET_NULL, null=True, blank=True, related_name='tenant')
    
    name = models.CharField(max_length=255, default='Unknown')
    phone_number = models.CharField(max_length=20, default='0000000000')
    
    tenant_type = models.CharField(max_length=20, choices=TENANT_TYPES, default='Family')
    male_count = models.IntegerField(default=0)
    female_count = models.IntegerField(default=0)
    adult_count = models.IntegerField(default=0)
    children_count = models.IntegerField(default=0)
    dietary_preference = models.CharField(max_length=20, choices=DIET_CHOICES, default='Any')
    pet_details = models.CharField(max_length=255, blank=True, null=True, default='None')
    
    occupancy_type = models.CharField(max_length=20, choices=OCCUPANCY_CHOICES, default='Rent')
    lease_start_date = models.DateField(null=True, blank=True)
    lease_end_date = models.DateField(null=True, blank=True)

    rent_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Unpaid')
    rent_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    due_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    deposit_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    vacate_status = models.CharField(max_length=30, choices=VACATE_STATUS_CHOICES, default='Active')

    # Add these below your existing fields in the Tenant model:
    is_active = models.BooleanField(default=True)
    past_unit_identifier = models.CharField(max_length=50, blank=True, null=True)
    deposit_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    vacate_status = models.CharField(max_length=30, default="Active")

    def save(self, *args, **kwargs):
        # Check if this is a brand new tenant being created
        adding = self._state.adding 
        
        if self.unit and not self.rent_amount:
            self.rent_amount = self.unit.price
            self.unit.is_occupied = True
            self.unit.save()
            
        # THE FIX: Automatically set their starting due_amount to the full rent amount
        if adding:
            self.due_amount = self.rent_amount
            
        super().save(*args, **kwargs)

class Payment(models.Model): 
    STATUS_CHOICES = (('Paid', 'Paid'), ('Unpaid', 'Unpaid'))
    FEE_CHOICES = (('Rent', 'Rent'), ('Maintenance', 'Maintenance'), ('Other', 'Other'))
    METHOD_CHOICES = (('Cash', 'Cash'), ('Online', 'Online'))
    APPROVAL_CHOICES = (('Pending', 'Pending'), ('Approved', 'Approved'), ('Rejected', 'Rejected'))

    payment_id = models.BigAutoField(primary_key=True) 
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='payments')
    
    fee_type = models.CharField(max_length=50, choices=FEE_CHOICES, default='Rent')
    rent_month = models.CharField(max_length=20) 
    rent_year = models.IntegerField()            
    
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_method = models.CharField(max_length=20, choices=METHOD_CHOICES, default='Online')
    transaction_id = models.CharField(max_length=100, blank=True, null=True) 
    
    approval_status = models.CharField(max_length=20, choices=APPROVAL_CHOICES, default='Pending')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Unpaid')
    
    due_date = models.DateField(null=True, blank=True)
    payment_date = models.DateField(null=True, blank=True) 
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.tenant.name} - {self.rent_month} {self.rent_year} - {self.approval_status}"
    
class MaintenanceRequest(models.Model):
    STATUS_CHOICES = (
        ('Pending', 'Pending'), 
        ('In Progress', 'In Progress'), 
        ('Resolved', 'Resolved')
    )

    request_id = models.BigAutoField(primary_key=True)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='maintenance_requests')
    
    issue_title = models.CharField(max_length=255)
    description = models.TextField()
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')
    owner_reply = models.TextField(blank=True, null=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.tenant.name} - {self.issue_title} ({self.status})"

class SecurityStaff(models.Model):
    SHIFT_CHOICES = (
        ('Morning', 'Morning'),
        ('Evening', 'Evening'),
        ('Night', 'Night'),
        ('24/7', '24/7'),
    )
    staff_id = models.BigAutoField(primary_key=True)
    owner_id = models.IntegerField()
    building = models.ForeignKey(Building, on_delete=models.CASCADE, related_name='security_staff')
    name = models.CharField(max_length=255)
    phone = models.CharField(max_length=20, blank=True, null=True)
    shift = models.CharField(max_length=20, choices=SHIFT_CHOICES, default='Morning')
    shift_start = models.TimeField(blank=True, null=True)
    shift_end = models.TimeField(blank=True, null=True)
    is_on_duty = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} - {self.shift} ({self.building.name})"

class VisitorLog(models.Model):
    STATUS_CHOICES = (
        ('Pending', 'Pending'),
        ('PENDING', 'PENDING'),
        ('APPROVED', 'APPROVED'),
        ('REJECTED', 'REJECTED'),
    )
    request_id = models.BigAutoField(primary_key=True)
    building = models.ForeignKey(Building, on_delete=models.CASCADE, related_name='visitor_logs')
    security_staff = models.ForeignKey(SecurityStaff, on_delete=models.SET_NULL, null=True, blank=True, related_name='visitor_logs')
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, null=True, blank=True, related_name='visitor_logs')
    visitor_name = models.CharField(max_length=255)
    visitor_phone = models.CharField(max_length=20, blank=True, null=True)
    purpose = models.CharField(max_length=255, blank=True, null=True)
    unit = models.CharField(max_length=50, blank=True, null=True)
    tenant_name = models.CharField(max_length=255, blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.visitor_name} -> {self.tenant_name} ({self.status})"