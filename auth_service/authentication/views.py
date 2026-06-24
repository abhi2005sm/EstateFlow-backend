import os
import secrets
import requests
from django.core.mail import send_mail
from django.conf import settings
from django.http import JsonResponse
from django.db import connection
from .blacklist import blacklist_access_token, blacklist_refresh_token

from rest_framework import status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.tokens import UntypedToken

from .models import AuthUser
from .serializers import CustomTokenObtainPairSerializer, ChangePasswordSerializer

def health_check(request):
    """Liveness and readiness check for Auth Service database connectivity"""
    try:
        connection.ensure_connection()
        return JsonResponse({"status": "healthy", "service": "auth_service", "database": "connected"}, status=200)
    except Exception as e:
        return JsonResponse({"status": "unhealthy", "service": "auth_service", "error": str(e)}, status=503)

# ==========================================
# DYNAMIC SERVICE ROUTING CONFIGURATION
# ==========================================
USER_SERVICE_URL = os.getenv("USER_SERVICE_URL", "https://estateflow-user-service.onrender.com")

class IsSuperAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == 'superadmin')

class IsOwner(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == 'owner')

class VerifyTokenView(APIView):
    """API Gateway uses this endpoint to silently verify incoming JWT token strings"""
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        token = request.data.get("token")
        if not token:
            return Response({"error": "No token provided"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            UntypedToken(token)
            return Response({"message": "Valid"}, status=status.HTTP_200_OK)
        except Exception:
            return Response({"error": "Invalid or expired token"}, status=status.HTTP_401_UNAUTHORIZED)


class RegisterView(APIView):
    permission_classes = [IsSuperAdmin]

    def post(self, request):
        email = request.data.get('email')

        if AuthUser.objects.filter(email=email).exists():
            return Response(
                {"error": "User with this email already exists"},
                status=status.HTTP_400_BAD_REQUEST
            )

        import hashlib
        password = hashlib.sha256(f"{email}-{settings.SECRET_KEY}".encode('utf-8')).hexdigest()[:12]

        # ==========================================
        # CREATE AUTH USER
        # ==========================================
        auth_user = AuthUser.objects.create_user(
            email=email,
            password=password,
            role='owner'
        )

        profile_data = {
            "owner_id": auth_user.id,
            "email": email,
            "name": request.data.get("name"),
            "phone_number": request.data.get("phone_number"),
            "area_name": request.data.get("area_name"),
            "city": request.data.get("city"),
            "state": request.data.get("state"),
            "zip_code": request.data.get("zip_code")
        }

        try:
            token = request.COOKIES.get('access_token')

            if not token:
                auth_header = request.headers.get('Authorization', '')
                if auth_header.startswith('Bearer '):
                    token = auth_header.split(' ')[1]

            headers = {
                'Authorization': f'Bearer {token}'
            }

            target_endpoint = f"{USER_SERVICE_URL.rstrip('/')}/users/owners/"

            user_service_response = requests.post(
                target_endpoint,
                json=profile_data,
                headers=headers,
                timeout=15
            )

            content_type = user_service_response.headers.get("Content-Type", "")

            if "application/json" in content_type:
                try:
                    owner_response_data = user_service_response.json()
                except ValueError:
                    owner_response_data = {
                        "error": "Failed to parse JSON response",
                        "details": user_service_response.text[:500]
                    }
            else:
                owner_response_data = {
                    "error": f"User Service Error ({user_service_response.status_code})",
                    "details": user_service_response.text[:500]
                }

            if user_service_response.status_code != 201:
                auth_user.delete()
                return Response(
                    owner_response_data,
                    status=user_service_response.status_code
                )

        except requests.RequestException as e:
            auth_user.delete()
            return Response(
                {
                    "error": "Failed to sync with User Service",
                    "details": str(e)
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )

        # ==========================================
        # SEND EMAIL ONLY AFTER DB SUCCESS
        # ==========================================
        owner_message = f"""Welcome to Estatia!

Your property management account has been created successfully.

Login URL: http://localhost:3000/login
Email: {email}
Temporary Password: {password}

Please log in and change your password immediately.

Best Regards,
The Estatia Team
"""
        try:
            send_mail(
                subject="Welcome to Estatia - Your Owner Account",
                message=owner_message,
                from_email=os.getenv('DEFAULT_FROM_EMAIL'),
                recipient_list=[email],
                fail_silently=False,
            )
            print("OWNER EMAIL SENT SUCCESSFULLY")
        except Exception as email_error:
            print(f"OWNER EMAIL FAILED: {str(email_error)}")

        response_payload = {
            "message": "Owner added successfully",
            "generated_password": password,
            "owner": owner_response_data
        }

        return Response(response_payload, status=status.HTTP_201_CREATED)


class RegisterTenantView(APIView):
    permission_classes = [IsOwner]

    def post(self, request):
        email = request.data.get('email')

        if AuthUser.objects.filter(email=email).exists():
            return Response(
                {"error": "User with this email already exists"},
                status=status.HTTP_400_BAD_REQUEST
            )

        import hashlib
        password = hashlib.sha256(f"{email}-{settings.SECRET_KEY}".encode('utf-8')).hexdigest()[:12]

        # ==========================================
        # CREATE AUTH USER
        # ==========================================
        auth_user = AuthUser.objects.create_user(
            email=email,
            password=password,
            role='tenant'
        )

        profile_data = {
            "tenant_id": auth_user.id,
            "email": email,
            "name": request.data.get("name"),
            "phone_number": request.data.get("phone_number"),
            "unit_code": request.data.get("unit_code"),
            "tenant_type": request.data.get("tenant_type", "Family"),
            "male_count": request.data.get("male_count", 0),
            "female_count": request.data.get("female_count", 0),
            "adult_count": request.data.get("adult_count", 0),
            "children_count": request.data.get("children_count", 0),
            "dietary_preference": request.data.get("dietary_preference", "Any"),
            "pet_details": request.data.get("pet_details", "None"),
            "occupancy_type": request.data.get("occupancy_type", "Rent")
        }

        try:
            token = request.COOKIES.get('access_token')

            if not token:
                auth_header = request.headers.get('Authorization', '')
                if auth_header.startswith('Bearer '):
                    token = auth_header.split(' ')[1]

            headers = {
                'Authorization': f'Bearer {token}'
            }

            target_endpoint = f"{USER_SERVICE_URL.rstrip('/')}/users/tenants/"

            response = requests.post(
                target_endpoint,
                json=profile_data,
                headers=headers,
                timeout=15
            )

            content_type = response.headers.get("Content-Type", "")

            if "application/json" in content_type:
                try:
                    tenant_response_data = response.json()
                except ValueError:
                    tenant_response_data = {
                        "error": "Failed to parse JSON response",
                        "details": response.text[:500]
                    }
            else:
                tenant_response_data = {
                    "error": f"User Service Error ({response.status_code})",
                    "details": response.text[:500]
                }

            if response.status_code != 201:
                auth_user.delete()
                return Response(
                    tenant_response_data,
                    status=response.status_code
                )

        except requests.RequestException as e:
            auth_user.delete()
            return Response(
                {
                    "error": "Failed to sync with User Service",
                    "details": str(e)
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )

        # ==========================================
        # SEND EMAIL ONLY AFTER DB SUCCESS
        # ==========================================
        tenant_name = request.data.get('name', 'Resident')
        owner_name = request.data.get('owner_name', 'Your Property Management')
        building_name = request.data.get('building_name', 'our building')

        tenant_message = f"""Hello {tenant_name},

We are so happy to welcome you to {building_name}!

Your tenant portal has been created successfully.

Login URL: http://localhost:3000/login
Email: {email}
Temporary Password: {password}

Please log in and change your password immediately.

Thank you,
{owner_name}
"""
        try:
            send_mail(
                subject=f"Welcome to {building_name} - Your Tenant Portal",
                message=tenant_message,
                from_email=os.getenv('DEFAULT_FROM_EMAIL'),
                recipient_list=[email],
                fail_silently=False,
            )
            print("TENANT EMAIL SENT SUCCESSFULLY")
        except Exception as email_error:
            print(f"TENANT EMAIL FAILED: {str(email_error)}")

        response_payload = {
            "message": "Tenant created successfully",
            "generated_password": password,
            "tenant": tenant_response_data
        }

        return Response(response_payload, status=status.HTTP_201_CREATED)


class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        access_token = str(serializer.validated_data.get('access'))
        refresh_token = str(serializer.validated_data.get('refresh'))
        user_role = serializer.user.role  

        res = Response({
            'message': 'Login successful',
            'role': user_role,
            'access_token': access_token,
            'refresh_token': refresh_token
        }, status=status.HTTP_200_OK)

        cookie_secure = not getattr(settings, 'DEBUG', True)
        res.set_cookie(key='access_token', value=access_token, httponly=True, secure=cookie_secure, samesite='Lax', max_age=3600, path='/')
        res.set_cookie(key='refresh_token', value=refresh_token, httponly=True, secure=cookie_secure, samesite='Lax', max_age=86400, path='/')
        
        return res

class LogoutView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        # 1. Grab tokens from Cookies
        access_token = request.COOKIES.get('access_token')
        refresh_token = request.COOKIES.get('refresh_token')

        # Fallback to authorization header if access_token cookie is missing
        if not access_token:
            auth_header = request.headers.get('Authorization')
            if auth_header and auth_header.startswith('Bearer '):
                access_token = auth_header.split(' ')[1]

        # 2. Blacklist tokens in Redis
        if access_token:
            blacklist_access_token(access_token)
        if refresh_token:
            blacklist_refresh_token(refresh_token)

        # 3. Clear cookies and return response
        response = Response({"message": "Logged out successfully"}, status=status.HTTP_200_OK)
        response.delete_cookie('access_token', path='/', samesite='Lax')
        response.delete_cookie('refresh_token', path='/', samesite='Lax')
        return response

class ChangePasswordView(APIView):
    permission_classes = [permissions.IsAuthenticated] 

    def post(self, request, *args, **kwargs):
        user = request.user
        serializer = ChangePasswordSerializer(data=request.data)

        if serializer.is_valid():
            if not user.check_password(serializer.validated_data.get("old_password")):
                return Response({"error": "Wrong old password."}, status=status.HTTP_400_BAD_REQUEST)
            user.set_password(serializer.validated_data.get("new_password"))
            user.save() 
            return Response({"message": "Password updated successfully"}, status=status.HTTP_200_OK)
            
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)