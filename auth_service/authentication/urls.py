# from django.urls import path
# from .views import RegisterView, RegisterTenantView, CustomTokenObtainPairView, LogoutView, ChangePasswordView, VerifyTokenView

# urlpatterns = [
#     path('register/', RegisterView.as_view(), name='auth_register'),
#     path('register-tenant/', RegisterTenantView.as_view(), name='auth_register_tenant'), 
#     path('login/', CustomTokenObtainPairView.as_view(), name='auth_login'),
#     path('logout/', LogoutView.as_view(), name='auth_logout'),
#     path('change-password/', ChangePasswordView.as_view(), name='auth_change_password'),
#     path('verify/', VerifyTokenView.as_view(), name='auth_verify_token'), # NEW
# ]

from django.urls import path
from .views import RegisterView, RegisterTenantView, CustomTokenObtainPairView, LogoutView, ChangePasswordView, VerifyTokenView

urlpatterns = [
    path('register/', RegisterView.as_view(), name='auth_register'),
    path('register-tenant/', RegisterTenantView.as_view(), name='auth_register_tenant'), 
    path('login/', CustomTokenObtainPairView.as_view(), name='auth_login'),
    path('logout/', LogoutView.as_view(), name='auth_logout'),
    path('change-password/', ChangePasswordView.as_view(), name='auth_change_password'),
    path('verify/', VerifyTokenView.as_view(), name='auth_verify_token'),
]