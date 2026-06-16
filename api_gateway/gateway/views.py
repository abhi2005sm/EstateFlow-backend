# import json
# import requests
# import os
# from django.http import JsonResponse, HttpResponse
# from django.views.decorators.csrf import csrf_exempt

# # Load Registry dynamically
# REGISTRY_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'registry.json')

# def load_registry():
#     with open(REGISTRY_PATH, 'r') as f:
#         return json.load(f)['services']

# def verify_token(token, auth_service_url):
#     """Pings Auth Service to validate the JWT"""
#     if not token:
#         return False
    
#     verify_url = f"{auth_service_url}/auth/verify/" 
    
#     try:
#         response = requests.post(verify_url, json={"token": token}, timeout=5)
#         return response.status_code == 200
#     except requests.RequestException:
#         return False

# @csrf_exempt
# def proxy_view(request, path):
#     """Dynamic entry point for all API requests"""
#     services_registry = load_registry()
    
#     full_path = f"/{path}"
#     if not full_path.endswith('/'):
#         full_path += '/'

#     selected_service = None
#     service_name_key = None

#     for name, info in services_registry.items():
#         for route in info['routes']:
#             if full_path.startswith(route):
#                 selected_service = info
#                 service_name_key = name
#                 break
#         if selected_service:
#             break

#     if not selected_service:
#         return JsonResponse({'error': 'Service not found'}, status=404)

#     # SECURITY: Check for token in Cookies first, fallback to Header
#     if service_name_key != 'auth':
#         token = request.COOKIES.get('access_token')
        
#         if not token:
#             auth_header = request.headers.get('Authorization', '')
#             if auth_header.startswith('Bearer '):
#                 token = auth_header.split(' ')[1]

#         if not verify_token(token, services_registry['auth']['url']):
#             return JsonResponse({'error': 'Unauthorized or Invalid Token'}, status=401)

#     target_url = f"{selected_service['url']}{full_path}"
    
#     try:
#         # Exclude host and cookie headers so requests library handles them cleanly
#         forward_headers = {k: v for k, v in request.headers.items() if k.lower() not in ['host', 'cookie']}
        
#         # FORWARD THE REQUEST (Pass cookies directly to the microservice)
#         response = requests.request(
#             method=request.method,
#             url=target_url,
#             headers=forward_headers,
#             cookies=request.COOKIES, 
#             params=request.GET.dict(),
#             data=request.body if request.body else None,
#             timeout=10
#         )
        
#         django_response = HttpResponse(
#             response.content,
#             status=response.status_code,
#             content_type=response.headers.get('Content-Type', 'application/json')
#         )

#         # RETURN THE COOKIES (Catch Set-Cookie and pass back to Postman with explicit path='/')
#         for cookie in response.cookies:
#             age = 86400 if cookie.name == 'refresh_token' else 3600
            
#             django_response.set_cookie(
#                 key=cookie.name,
#                 value=cookie.value,
#                 httponly=True,
#                 secure=False, 
#                 samesite='Lax',
#                 max_age=age,
#                 path='/' # <--- THIS FIXES THE GATEWAY BUG
#             )
        
#         return django_response
        
#     except requests.RequestException as e:
#         return JsonResponse({'error': f'Internal service error: {str(e)}'}, status=503)
import json
import requests
import os

from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.core.cache import cache
from django.conf import settings

def health_check(request):
    """Liveness and readiness probe for the Gateway itself"""
    return JsonResponse({"status": "healthy", "service": "api_gateway"}, status=200)

REGISTRY_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    'registry.json'
)


def load_registry():
    with open(REGISTRY_PATH, 'r') as f:
        services = json.load(f)['services']
    
    # Overwrite registry URLs with settings if defined (avoids routing to remote instances in local dev)
    if hasattr(settings, 'AUTH_SERVICE_URL') and 'auth' in services:
        services['auth']['url'] = settings.AUTH_SERVICE_URL.rstrip('/')
    if hasattr(settings, 'USER_SERVICE_URL') and 'users' in services:
        services['users']['url'] = settings.USER_SERVICE_URL.rstrip('/')
        
    return services



def verify_token(token, auth_service_url):
    if not token:
        return False

    verify_url = f"{auth_service_url}/auth/verify/"

    try:
        response = requests.post(
            verify_url,
            json={"token": token},
            timeout=10
        )
        return response.status_code == 200
    except Exception as e:
        print("TOKEN VERIFY ERROR:", str(e))
        return False


@csrf_exempt
def proxy_view(request, path):
    # ==========================================
    # RATE LIMITING (100 requests/minute per IP)
    # ==========================================
    client_ip = request.META.get('HTTP_X_FORWARDED_FOR', request.META.get('REMOTE_ADDR', '127.0.0.1')).split(',')[0].strip()
    rate_key = f"rate_limit_{client_ip}"
    request_count = cache.get(rate_key, 0)
    
    if request_count >= 100:
        return JsonResponse(
            {'error': 'Rate limit exceeded. Please try again later.'},
            status=429
        )
    cache.set(rate_key, request_count + 1, 60)

    print("\n===================================")
    print("NEW REQUEST RECEIVED")
    print("PATH:", path)
    print("METHOD:", request.method)

    services_registry = load_registry()

    print("REGISTRY:", services_registry)

    full_path = f"/{path}"

    # NORMALIZE TRAILING SLASH
    if not full_path.endswith('/'):
        full_path += '/'

    print("FULL PATH:", full_path)

    selected_service = None
    service_name_key = None

    # FIND MATCHING SERVICE
    for name, info in services_registry.items():
        for route in info['routes']:
            if full_path.startswith(route):
                selected_service = info
                service_name_key = name
                print("MATCHED SERVICE:", name)
                print("MATCHED ROUTE:", route)
                break
        if selected_service:
            break

    # SERVICE NOT FOUND
    if not selected_service:
        print("NO SERVICE MATCHED")
        return JsonResponse(
            {'error': 'Service not found'},
            status=404
        )

    # ==========================================
    # AUTH VALIDATION
    # ==========================================
    if service_name_key != 'auth':
        token = request.COOKIES.get('access_token')

        # FALLBACK TO AUTHORIZATION HEADER
        if not token:
            auth_header = request.headers.get('Authorization', '')
            if auth_header.startswith('Bearer '):
                token = auth_header.split(' ')[1]

        auth_valid = verify_token(
            token,
            services_registry['auth']['url']
        )

        print("TOKEN VALID:", auth_valid)

        if not auth_valid:
            return JsonResponse(
                {'error': 'Unauthorized'},
                status=401
            )

    # TARGET MICROSERVICE URL
    target_url = f"{selected_service['url']}{full_path}"

    print("TARGET URL:", target_url)

    try:
        # ==========================================
        # SAFE HEADER FILTERING
        # ==========================================
        EXCLUDED_HEADERS = {
            'host',
            'content-length',
            'accept-encoding',
            'connection',

            # Cloudflare headers
            'cf-connecting-ip',
            'cf-ipcountry',
            'cf-ray',
            'cf-visitor',

            # Render internal proxy headers
            'render-proxy-ttl',
            'rndr-id',

            # Proxy chain headers
            'x-forwarded-for',
            'x-forwarded-host',
            'x-forwarded-proto',
            'x-request-start',

            # Misc proxy headers
            'true-client-ip',
        }

        headers = {
            key: value
            for key, value in request.headers.items()
            if key.lower() not in EXCLUDED_HEADERS
        }

        print("FORWARD HEADERS:", headers)

        # ==========================================
        # FORWARD REQUEST WITH WAKE-UP RETRY LOOP
        # ==========================================
        response = None

        # ONLY SEND BODY FOR METHODS THAT SUPPORT IT
        request_data = (
            request.body
            if request.method in ['POST', 'PUT', 'PATCH', 'DELETE']
            else None
        )

        upstream_timeout = int(os.getenv("GATEWAY_UPSTREAM_TIMEOUT", "10"))
        upstream_retries = int(os.getenv("GATEWAY_UPSTREAM_RETRIES", "1"))

        for attempt in range(upstream_retries):
            try:
                response = requests.request(
                    method=request.method,
                    url=target_url,
                    headers=headers,
                    data=request_data,
                    params=request.GET,
                    cookies=request.COOKIES,
                    timeout=upstream_timeout
                )
                break
            except Exception as retry_error:
                print(f"RETRY {attempt + 1} FAILED (Upstream service sleeping/unreachable):", str(retry_error))

        # Drop fallback error if upstream failed all allocation loops
        if response is None:
            return JsonResponse(
                {'error': 'Upstream service unavailable or timed out'},
                status=502
            )

        print("SERVICE RESPONSE STATUS:", response.status_code)

        # ==========================================
        # SAFE JSON RESPONSE HANDLING
        # ==========================================
        try:
            # TRY JSON RESPONSE
            json_data = response.json()
            django_response = JsonResponse(
                json_data,
                status=response.status_code,
                safe=False
            )
        except Exception:
            # FALLBACK FOR TEXT / HTML RESPONSES
            django_response = HttpResponse(
                content=response.text,
                status=response.status_code,
                content_type=response.headers.get(
                    'Content-Type',
                    'text/plain'
                )
            )

        # ==========================================
        # FORWARD COOKIES
        # ==========================================
        cookie_secure = not getattr(settings, 'DEBUG', True)
        for cookie in response.cookies:
            django_response.set_cookie(
                key=cookie.name,
                value=cookie.value,
                httponly=True,
                secure=cookie_secure,
                samesite='Lax',
                path='/'
            )

        return django_response

    except Exception as e:
        print("GATEWAY ERROR:", str(e))
        return JsonResponse(
            {'error': str(e)},
            status=500
        )