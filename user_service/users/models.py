# from django.db import models
# import uuid
# from django.utils import timezone

# class Owner(models.Model):
#     id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
#     email = models.EmailField(unique=True)
#     # Subscription fields for Super Admin Dashboard
#     is_active_subscriber = models.BooleanField(default=True)
#     subscription_start_date = models.DateTimeField(auto_now_add=True)
#     subscription_end_date = models.DateTimeField(null=True, blank=True)

#     def __str__(self):
#         return self.email

#     @property
#     def has_expired(self):
#         if self.subscription_end_date:
#             return timezone.now() > self.subscription_end_date
#         return False

# class Tenant(models.Model):
#     id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
#     name = models.CharField(max_length=255)
#     owner = models.ForeignKey(Owner, on_delete=models.CASCADE)

#     def __str__(self):
#         return self.name

# class UserProfile(models.Model):
#     id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
#     email = models.EmailField(unique=True)
#     tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE)

#     def __str__(self):
#         return self.email


from django.db import models
import uuid
from django.utils import timezone

class Owner(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    
    # Profile & Address Fields for Super Admin UI
    name = models.CharField(max_length=255, null=True, blank=True)
    phone_number = models.CharField(max_length=20, null=True, blank=True)
    street_address = models.CharField(max_length=255, null=True, blank=True)
    area_name = models.CharField(max_length=255, null=True, blank=True)
    state = models.CharField(max_length=100, null=True, blank=True)
    zip_code = models.CharField(max_length=20, null=True, blank=True)
    country = models.CharField(max_length=100, default="United States")

    # Subscription fields for Super Admin Dashboard
    is_active_subscriber = models.BooleanField(default=True)
    subscription_start_date = models.DateTimeField(auto_now_add=True)
    subscription_end_date = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.email

    @property
    def has_expired(self):
        if self.subscription_end_date:
            return timezone.now() > self.subscription_end_date
        return False

class Tenant(models.Model): # In your structure, this acts as the "Building"
    TYPE_CHOICES = (
        ('Residential', 'Residential'),
        ('Commercial', 'Commercial'),
    )
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    owner = models.ForeignKey(Owner, on_delete=models.CASCADE, related_name='tenants')
    
    # New fields for Dashboard
    tenant_type = models.CharField(max_length=50, choices=TYPE_CHOICES, default='Residential')
    total_units = models.IntegerField(default=0)

    def __str__(self):
        return self.name

class UserProfile(models.Model): # In your structure, this acts as the "Renter"
    STATUS_CHOICES = (
        ('Paid', 'Paid'),
        ('Unpaid', 'Unpaid'),
    )
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True, null=True, blank=True)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='userprofiles')
    
    # New fields for Dashboard
    name = models.CharField(max_length=255, default='Unknown')
    phone_number = models.CharField(max_length=20, default='0000000000')
    floor_number = models.CharField(max_length=10, default='1')
    rent_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Unpaid')
    rent_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    due_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)

    def __str__(self):
        return self.email or self.name