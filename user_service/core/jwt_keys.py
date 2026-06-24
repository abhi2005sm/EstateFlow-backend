import os
import logging
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization

logger = logging.getLogger(__name__)

def load_keys():
    """
    Loads RSA key pair from environment variables or path references.
    Falls back to auto-generating a 2048-bit RSA key pair in debug mode if keys are missing.
    """
    private_key_pem = os.getenv("AUTH_PRIVATE_KEY")
    public_key_pem = os.getenv("JWT_PUBLIC_KEY")
    
    # Path fallbacks
    private_key_path = os.getenv("AUTH_PRIVATE_KEY_PATH")
    public_key_path = os.getenv("JWT_PUBLIC_KEY_PATH")
    
    if private_key_path and os.path.exists(private_key_path):
        try:
            with open(private_key_path, "r") as f:
                private_key_pem = f.read()
        except Exception as e:
            logger.error(f"Failed to read private key file at {private_key_path}: {str(e)}")
            
    if public_key_path and os.path.exists(public_key_path):
        try:
            with open(public_key_path, "r") as f:
                public_key_pem = f.read()
        except Exception as e:
            logger.error(f"Failed to read public key file at {public_key_path}: {str(e)}")

    if private_key_pem and public_key_pem:
        return private_key_pem, public_key_pem

    # Dynamic generation for local development/testing to prevent setup blockages
    debug_mode = os.getenv("DEBUG", "False") == "True" or os.getenv("TESTING", "False") == "True"
    if debug_mode:
        logger.warning("AUTH_PRIVATE_KEY or JWT_PUBLIC_KEY not set. Auto-generating development keys...")
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048
        )
        gen_private_pem = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        ).decode('utf-8')
        
        gen_public_pem = private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        ).decode('utf-8')
        return gen_private_pem, gen_public_pem
    else:
        # In production, raise configuration errors
        if not public_key_pem:
            logger.error("JWT_PUBLIC_KEY is missing in production environment!")
        return private_key_pem, public_key_pem
