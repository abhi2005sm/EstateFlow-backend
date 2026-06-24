from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed
from .blacklist import check_blacklist_status

class StatelessUser:
    """
    A memory-only user object. 
    Because this is a microservice, we don't hit the DB. 
    We just trust the validated JWT payload!
    """
    def __init__(self, validated_token):
        self.id = validated_token.get('user_id')
        self.email = validated_token.get('email', '')
        
        # If your Auth service puts the role in the token, we grab it here.
        # Otherwise, we default to 'user'
        self.role = validated_token.get('role', 'user') 
        
        self.is_authenticated = True
        self.is_active = True

class CookieJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        # 1. Grab the token from the Cookie (or Header fallback)
        token = request.COOKIES.get('access_token')
        
        if not token:
            auth_header = request.headers.get('Authorization')
            if auth_header and auth_header.startswith('Bearer '):
                token = auth_header.split(' ')[1]

        if not token:
            return None

        # 2. Validate the token signature using the shared SECRET_KEY
        try:
            validated_token = self.get_validated_token(token)
        except Exception:
            raise AuthenticationFailed('Invalid or expired token')

        # Check blacklist status
        jti = validated_token.get('jti')
        if jti and check_blacklist_status(jti):
            raise AuthenticationFailed('Token has been revoked')

        # 3. THE FIX: Do not hit the database! 
        # We instantly return our in-memory StatelessUser instead.
        user = StatelessUser(validated_token)
        
        return user, validated_token