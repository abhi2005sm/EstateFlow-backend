import logging
from datetime import datetime, timezone
from django.core.cache import cache
from redis.exceptions import RedisError
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken


logger = logging.getLogger(__name__)

# Namespace for blacklist keys in Redis
BLACKLIST_KEY_PREFIX = "jwt_blacklist:"

def blacklist_token(jti, ttl):
    """
    Adds a JWT token's unique ID (jti) to the Redis blacklist with a specific TTL.
    """
    if not jti:
        return False
    
    key = f"{BLACKLIST_KEY_PREFIX}{jti}"
    try:
        # Save key with TTL (in seconds)
        # Using cache.set with a dynamic timeout (TTL) automatically handles self-deletion
        cache.set(key, "revoked", timeout=int(ttl))
        logger.info(f"Token JTI successfully blacklisted: {jti} with TTL {ttl}s")
        return True
    except (ConnectionError, RedisError) as e:
        logger.error(f"Failed to connect to Redis during token blacklisting for JTI {jti}: {str(e)}")
        return False
    except Exception as e:
        logger.error(f"Unexpected error during token blacklisting for JTI {jti}: {str(e)}")
        return False

def check_blacklist_status(jti):
    """
    Checks if a JWT token's unique ID (jti) is present in the Redis blacklist.
    Returns True if blacklisted (revoked), False otherwise.
    Fails open (returns False) if Redis is down, logging a critical error.
    """
    if not jti:
        return False
    
    key = f"{BLACKLIST_KEY_PREFIX}{jti}"
    try:
        is_revoked = cache.get(key) is not None
        if is_revoked:
            logger.warning(f"Revoked token access attempt blocked for JTI: {jti}")
        return is_revoked
    except (ConnectionError, RedisError) as e:
        logger.error(f"Redis connection failed during blacklist check for JTI {jti}: {str(e)}")
        return False
    except Exception as e:
        logger.error(f"Unexpected error checking blacklist for JTI {jti}: {str(e)}")
        return False

def blacklist_access_token(token_str):
    """
    Helper to extract JTI and remaining lifetime from an AccessToken string
    and add it to the Redis blacklist.
    """
    try:
        token = AccessToken(token_str)
        jti = token.get('jti')
        exp = token.get('exp')
        
        if not jti or not exp:
            return False
        
        # Calculate remaining TTL in seconds
        now = datetime.now(timezone.utc).timestamp()
        ttl = exp - now
        
        # If the token has already expired, no need to blacklist it
        if ttl <= 0:
            return True
            
        return blacklist_token(jti, ttl)
    except Exception as e:
        logger.error(f"Error parsing access token for blacklisting: {str(e)}")
        return False

def blacklist_refresh_token(token_str):
    """
    Helper to extract JTI and remaining lifetime from a RefreshToken string
    and add it to the Redis blacklist.
    """
    try:
        token = RefreshToken(token_str)
        jti = token.get('jti')
        exp = token.get('exp')
        
        if not jti or not exp:
            return False
        
        now = datetime.now(timezone.utc).timestamp()
        ttl = exp - now
        
        if ttl <= 0:
            return True
            
        return blacklist_token(jti, ttl)
    except Exception as e:
        logger.error(f"Error parsing refresh token for blacklisting: {str(e)}")
        return False
