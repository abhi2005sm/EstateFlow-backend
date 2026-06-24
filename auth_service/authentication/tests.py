from unittest.mock import patch
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken
from django.contrib.auth import get_user_model
from django.core.cache import cache
from redis.exceptions import ConnectionError
from django.conf import settings

from authentication.blacklist import (
    blacklist_token,
    check_blacklist_status,
    blacklist_access_token,
    blacklist_refresh_token
)
from authentication.authenticate import CookieJWTAuthentication

User = get_user_model()

@override_settings(CACHES={
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'jwt-blacklist-tests',
    }
})
class JWTBlacklistAndRS256TestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.username = "testowner@example.com"
        self.password = "SecurePass123!"
        self.user = User.objects.create_user(
            email=self.username,
            password=self.password,
            role="owner"
        )
        # Generate tokens
        self.refresh = RefreshToken.for_user(self.user)
        self.access_token = str(self.refresh.access_token)
        self.refresh_token = str(self.refresh)

    def tearDown(self):
        cache.clear()

    # ==========================================
    # REDIS BLACKLIST TESTS
    # ==========================================

    @patch("django.core.cache.cache.get")
    def test_valid_token_access(self, mock_cache_get):
        """Test that a valid, non-blacklisted token is accepted."""
        mock_cache_get.return_value = None  # Not blacklisted
        
        authenticator = CookieJWTAuthentication()
        class DummyRequest:
            COOKIES = {"access_token": self.access_token}
            headers = {}
        
        user, token = authenticator.authenticate(DummyRequest())
        self.assertEqual(user.email, self.user.email)
        self.assertEqual(str(token), self.access_token)

    @patch("django.core.cache.cache.get")
    def test_revoked_token_rejection(self, mock_cache_get):
        """Test that a blacklisted JTI token is rejected."""
        mock_cache_get.return_value = "revoked"  # Blacklisted
        
        authenticator = CookieJWTAuthentication()
        class DummyRequest:
            COOKIES = {"access_token": self.access_token}
            headers = {}
            
        from rest_framework_simplejwt.exceptions import AuthenticationFailed
        with self.assertRaises(AuthenticationFailed) as context:
            authenticator.authenticate(DummyRequest())
        
        self.assertIn("Token has been revoked", str(context.exception))

    @patch("django.core.cache.cache.set")
    def test_logout_flow_blacklists_tokens(self, mock_cache_set):
        """Test that logging out blacklists the tokens in Redis cache."""
        self.client.cookies.load({
            "access_token": self.access_token,
            "refresh_token": self.refresh_token
        })
        
        response = self.client.post(reverse("auth_logout"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Verify cache.set was called to blacklist the token JTIs
        self.assertTrue(mock_cache_set.called)

    @patch("django.core.cache.cache.get")
    def test_redis_unavailable_fail_open(self, mock_cache_get):
        """Test that if Redis is down, check_blacklist_status fails open instead of crashing."""
        mock_cache_get.side_effect = ConnectionError("Redis server down")
        
        # Verify check_blacklist_status handles exception and returns False (not blacklisted)
        is_blacklisted = check_blacklist_status("test-jti")
        self.assertFalse(is_blacklisted)

    @patch("django.core.cache.cache.set")
    def test_redis_unavailable_blacklist_token(self, mock_cache_set):
        """Test that blacklist_token handles Redis connection failure gracefully."""
        mock_cache_set.side_effect = ConnectionError("Redis server down")
        
        success = blacklist_token("test-jti", 60)
        self.assertFalse(success)  # Returns False on failure, doesn't crash

    # ==========================================
    # RS256 ASYMMETRIC KEY TESTS
    # ==========================================

    def test_rs256_valid_token(self):
        """Test that a token signed with private key and verified with public key passes."""
        token = AccessToken.for_user(self.user)
        self.assertEqual(token.payload.get("token_type"), "access")
        
        authenticator = CookieJWTAuthentication()
        class DummyRequest:
            COOKIES = {"access_token": str(token)}
            headers = {}
            
        user, validated_token = authenticator.authenticate(DummyRequest())
        self.assertEqual(user.email, self.user.email)

    def test_invalid_signature_rejection(self):
        """Test that a token signed with a different private key is rejected."""
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.hazmat.primitives import serialization
        import jwt
        
        different_private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048
        )
        different_pem = different_private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        )
        
        payload = {
            "user_id": self.user.id,
            "email": self.user.email,
            "role": self.user.role,
            "token_type": "access",
            "jti": "different-jti-123"
        }
        tampered_token = jwt.encode(payload, different_pem, algorithm="RS256")
        
        authenticator = CookieJWTAuthentication()
        class DummyRequest:
            COOKIES = {"access_token": tampered_token}
            headers = {}
            
        from rest_framework_simplejwt.exceptions import AuthenticationFailed
        with self.assertRaises(AuthenticationFailed):
            authenticator.authenticate(DummyRequest())

    def test_tampered_payload_rejection(self):
        """Test that altering the payload of a valid token invalidates its signature."""
        token = AccessToken.for_user(self.user)
        token_str = str(token)
        
        parts = token_str.split(".")
        import base64
        import json
        
        # Tamper payload
        payload_data = json.loads(base64.urlsafe_b64decode(parts[1] + "==").decode('utf-8'))
        payload_data["role"] = "superadmin"
        tampered_payload_encoded = base64.urlsafe_b64encode(json.dumps(payload_data).encode('utf-8')).decode('utf-8').rstrip("=")
        
        tampered_token = f"{parts[0]}.{tampered_payload_encoded}.{parts[2]}"
        
        authenticator = CookieJWTAuthentication()
        class DummyRequest:
            COOKIES = {"access_token": tampered_token}
            headers = {}
            
        from rest_framework_simplejwt.exceptions import AuthenticationFailed
        with self.assertRaises(AuthenticationFailed):
            authenticator.authenticate(DummyRequest())

    def test_expired_token_rejection(self):
        """Test that an expired token is rejected."""
        import jwt
        from datetime import datetime, timezone, timedelta
        
        past_exp = datetime.now(timezone.utc) - timedelta(minutes=5)
        payload = {
            "user_id": self.user.id,
            "email": self.user.email,
            "role": self.user.role,
            "token_type": "access",
            "jti": "expired-jti-123",
            "exp": int(past_exp.timestamp())
        }
        expired_token = jwt.encode(payload, settings.SIMPLE_JWT["SIGNING_KEY"], algorithm="RS256")
        
        authenticator = CookieJWTAuthentication()
        class DummyRequest:
            COOKIES = {"access_token": expired_token}
            headers = {}
            
        from rest_framework_simplejwt.exceptions import AuthenticationFailed
        with self.assertRaises(AuthenticationFailed):
            authenticator.authenticate(DummyRequest())
            
    # ==========================================
    # BACKWARD COMPATIBILITY TEST
    # ==========================================

    def test_hs256_backward_compatibility_fallback(self):
        """Test that legacy HS256 tokens are still accepted during the rollout phase."""
        import jwt
        
        from datetime import datetime, timezone, timedelta
        future_exp = datetime.now(timezone.utc) + timedelta(hours=1)
        payload = {
            "user_id": self.user.id,
            "email": self.user.email,
            "role": self.user.role,
            "token_type": "access",
            "jti": "legacy-hs256-jti-999",
            "exp": int(future_exp.timestamp())
        }
        # Sign using HS256 and the shared key
        import os
        shared_secret = os.getenv("JWT_SECRET_KEY", "shared-secret-key-123")
        legacy_token = jwt.encode(payload, shared_secret, algorithm="HS256")
        
        authenticator = CookieJWTAuthentication()
        class DummyRequest:
            COOKIES = {"access_token": legacy_token}
            headers = {}
            
        # Verify it falls back successfully and authenticates
        user, validated_token = authenticator.authenticate(DummyRequest())
        self.assertEqual(user.email, self.user.email)
        self.assertEqual(validated_token.get("jti"), "legacy-hs256-jti-999")
