from django.contrib.auth.models import AbstractBaseUser, BaseUserManager
from django.db import models
import uuid

class AuthUserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('The Email field must be set')
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

class AuthUser(AbstractBaseUser):
    ROLE_CHOICES = (
        ('super_admin', 'Super Admin'),
        ('owner', 'Owner'),
        ('tenant_owner', 'Tenant Owner'),
        ('tenant_user', 'Tenant User'),
        ('superadmin', 'Super Admin'),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='tenant_user')
    tenant_id = models.UUIDField(null=True, blank=True) # Null for Super Admin/Owner
    is_active = models.BooleanField(default=True)

    objects = AuthUserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['role']

    def __str__(self):
        return f"{self.email} - {self.role}"