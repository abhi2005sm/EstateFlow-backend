from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed
from .blacklist import check_blacklist_status

class CookieJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        # 1. Try to get token from the cookie
        raw_token = request.COOKIES.get('access_token')
        
        # 2. Fallback to header if cookie is missing 
        if not raw_token:
            header = self.get_header(request)
            if header is not None:
                raw_token = self.get_raw_token(header)
                
        if raw_token is None:
            return None

        # 3. CRITICAL FIX: SimpleJWT strictly expects the token as bytes, not a string!
        if isinstance(raw_token, str):
            raw_token = raw_token.encode('utf-8')

        # 4. Validate the token and check blacklist
        validated_token = self.get_validated_token(raw_token)
        
        jti = validated_token.get('jti')
        if jti and check_blacklist_status(jti):
            raise AuthenticationFailed('Token has been revoked')

        return self.get_user(validated_token), validated_token