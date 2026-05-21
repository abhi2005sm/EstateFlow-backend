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

REGISTRY_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    'registry.json'
)


def load_registry():

    with open(REGISTRY_PATH, 'r') as f:
        return json.load(f)['services']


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

        headers = {}

        for key, value in request.headers.items():

            key_lower = key.lower()

            # ==========================================
            # REMOVE PROBLEMATIC HEADERS
            # ==========================================
            if key_lower not in [
                'host',
                'content-length',
                'accept-encoding'
            ]:
                headers[key] = value

        print("FORWARD HEADERS:", headers)

        # ==========================================
        # FORWARD REQUEST WITH WAKE-UP RETRY LOOP
        # ==========================================
        response = None

        # CRITICAL FIX: Only forward body data if the method explicitly supports mutations
        request_data = (
            request.body 
            if request.method in ['POST', 'PUT', 'PATCH', 'DELETE'] 
            else None
        )

        for attempt in range(3):
            try:
                response = requests.request(
                    method=request.method,
                    url=target_url,
                    headers=headers,
                    data=request_data,   # Safely bound to context data payload
                    params=request.GET,
                    cookies=request.COOKIES,
                    timeout=90  # Accommodates 40-60 second spin-ups
                )
                # If connection succeeds, break loop and process response
                break
            except Exception as retry_error:
                print(f"RETRY {attempt + 1} FAILED (Upstream service sleeping):", str(retry_error))

        # Drop fallback error if upstream failed all allocation loops
        if response is None:
            return JsonResponse(
                {'error': 'Upstream service unavailable or timed out during spin-up'},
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

            # ==========================================
            # FALLBACK FOR TEXT / HTML RESPONSES
            # IMPORTANT:
            # response.text prevents binary/gibberish
            # UTF-8 decoding issues
            # ==========================================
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
        for cookie in response.cookies:

            django_response.set_cookie(
                key=cookie.name,
                value=cookie.value,
                httponly=True,

                # ==========================================
                # LOCALHOST DEVELOPMENT SETTINGS
                # ==========================================
                # FOR LOCAL DEVELOPMENT:
                # secure=False
                # samesite='Lax'
                #
                # FOR VERCEL PRODUCTION:
                # secure=True
                # samesite='None'
                # ==========================================

                secure=False,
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