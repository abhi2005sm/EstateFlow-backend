# from rest_framework import serializers
# from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
# from .models import AuthUser

# class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
#     @classmethod
#     def get_token(cls, user):
#         token = super().get_token(user)

#         # THIS IS THE MISSING MAGIC!
#         # We explicitly stamp the identity details into the JWT payload
#         # so the User Service knows EXACTLY who is making the request.
#         token['email'] = user.email
#         token['role'] = user.role
#         token['tenant_id'] = user.tenant_id

#         return token

# class ChangePasswordSerializer(serializers.Serializer):
#     old_password = serializers.CharField(required=True)
#     new_password = serializers.CharField(required=True)

from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from .models import AuthUser

class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)

        # We explicitly stamp the identity details into the JWT payload
        token['email'] = user.email
        token['role'] = user.role

        return token

class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True)
    new_password = serializers.CharField(required=True)