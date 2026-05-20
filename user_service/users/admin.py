from django.contrib import admin
from .models import Owner, Building, Tenant, Payment, Unit  # <-- Added Unit

admin.site.register(Owner)
admin.site.register(Building)
admin.site.register(Unit) # <-- Register it here
admin.site.register(Tenant)
admin.site.register(Payment)