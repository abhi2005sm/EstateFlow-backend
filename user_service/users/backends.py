from rest_framework_simplejwt.backends import TokenBackend
from rest_framework_simplejwt.exceptions import TokenBackendError
import jwt
import os

class DualAlgorithmTokenBackend(TokenBackend):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Store standard configurations
        self.rs256_verifying_key = self.verifying_key
        self.rs256_signing_key = self.signing_key
        
        # Load HS256 secret key fallback from settings/environment
        self.hs256_secret_key = os.getenv('JWT_SECRET_KEY', 'shared-secret-key-123')

    def encode(self, payload):
        """
        Always encode (sign) tokens using RS256 with the private signing key.
        """
        if not self.rs256_signing_key:
            raise TokenBackendError("Private signing key is missing for RS256 encoding")
            
        try:
            # Handle key encoding compatibility
            key = self.rs256_signing_key
            if isinstance(key, str):
                key = key.encode('utf-8') if not key.startswith('-----') else key
            return jwt.encode(
                payload,
                key,
                algorithm="RS256",
                headers=self.jwk,
            )
        except Exception as e:
            raise TokenBackendError(f"Error encoding token using RS256: {str(e)}")

    def decode(self, token, verify=True):
        """
        Decodes and validates token.
        If verification is enabled, tries RS256 first, then falls back to HS256 during migration.
        """
        try:
            # Try RS256 first
            options = {
                "verify_aud": self.audience is not None,
                "verify_signature": verify,
            }
            decoded = jwt.decode(
                token,
                self.rs256_verifying_key,
                algorithms=["RS256"],
                audience=self.audience,
                issuer=self.issuer,
                options=options,
            )
            return decoded
        except jwt.PyJWTError as rs_err:
            if not verify:
                raise TokenBackendError(str(rs_err))
            
            # If verification failed due to signature error or wrong algorithm, try HS256 fallback
            if isinstance(rs_err, (jwt.InvalidSignatureError, jwt.InvalidAlgorithmError)):
                try:
                    options = {
                        "verify_aud": self.audience is not None,
                        "verify_signature": verify,
                    }
                    decoded = jwt.decode(
                        token,
                        self.hs256_secret_key,
                        algorithms=["HS256"],
                        audience=self.audience,
                        issuer=self.issuer,
                        options=options,
                    )
                    return decoded
                except jwt.PyJWTError as hs_err:
                    raise TokenBackendError(
                        f"Signature validation failed for both RS256 and HS256. "
                        f"RS256: {str(rs_err)}. HS256: {str(hs_err)}"
                    )
            else:
                # E.g. ExpiredSignatureError should propagate directly
                raise TokenBackendError(str(rs_err))
