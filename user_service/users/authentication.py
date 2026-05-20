from rest_framework_simplejwt.authentication import JWTAuthentication

class StatelessUser:
    """
    A mock user object that satisfies Django REST Framework's exact requirements
    without EVER needing to look up the user in the database.
    """
    def __init__(self, validated_token):
        self.id = validated_token.get('user_id')
        self.email = validated_token.get('email', 'unknown@estatia.com')
        self.role = validated_token.get('role', 'user')
        self.tenant_id = validated_token.get('tenant_id')
        
        # Mandatory attributes required by Django/DRF to consider the user valid
        self.is_authenticated = True
        self.is_active = True
        self.is_staff = False
        self.is_superuser = False

    @property
    def pk(self):
        return self.id

class MicroserviceJWTAuthentication(JWTAuthentication):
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

        # 3. SimpleJWT strictly expects the token as bytes
        if isinstance(raw_token, str):
            raw_token = raw_token.encode('utf-8')

        # 4. Validate the token and return the stateless user
        validated_token = self.get_validated_token(raw_token)
        return self.get_user(validated_token), validated_token

    def get_user(self, validated_token):
        """
        Overrides the default behavior. Instead of searching the database
        for the user ID, we instantly return our in-memory StatelessUser!
        """
        return StatelessUser(validated_token)