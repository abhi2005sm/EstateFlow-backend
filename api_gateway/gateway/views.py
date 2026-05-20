import json
import requests
import os
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt

# Load Registry dynamically
REGISTRY_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'registry.json')

def load_registry():
    with open(REGISTRY_PATH, 'r') as f:
        return json.load(f)['services']

def verify_token(token, auth_service_url):
    """Pings Auth Service to validate the JWT"""
    if not token:
        return False
    
    verify_url = f"{auth_service_url}/auth/verify/" 
    
    try:
        response = requests.post(verify_url, json={"token": token}, timeout=5)
        return response.status_code == 200
    except requests.RequestException:
        return False

@csrf_exempt
def proxy_view(request, path):
    """Dynamic entry point for all API requests"""
    services_registry = load_registry()
    
    full_path = f"/{path}"
    if not full_path.endswith('/'):
        full_path += '/'

    selected_service = None
    service_name_key = None

    for name, info in services_registry.items():
        for route in info['routes']:
            if full_path.startswith(route):
                selected_service = info
                service_name_key = name
                break
        if selected_service:
            break

    if not selected_service:
        return JsonResponse({'error': 'Service not found'}, status=404)

    # SECURITY: Check for token in Cookies first, fallback to Header
    if service_name_key != 'auth':
        token = request.COOKIES.get('access_token')
        
        if not token:
            auth_header = request.headers.get('Authorization', '')
            if auth_header.startswith('Bearer '):
                token = auth_header.split(' ')[1]

        if not verify_token(token, services_registry['auth']['url']):
            return JsonResponse({'error': 'Unauthorized or Invalid Token'}, status=401)

    target_url = f"{selected_service['url']}{full_path}"
    
    try:
        # Exclude host and cookie headers so requests library handles them cleanly
        forward_headers = {k: v for k, v in request.headers.items() if k.lower() not in ['host', 'cookie']}
        
        # FORWARD THE REQUEST (Pass cookies directly to the microservice)
        response = requests.request(
            method=request.method,
            url=target_url,
            headers=forward_headers,
            cookies=request.COOKIES, 
            params=request.GET.dict(),
            data=request.body if request.body else None,
            timeout=10
        )
        
        django_response = HttpResponse(
            response.content,
            status=response.status_code,
            content_type=response.headers.get('Content-Type', 'application/json')
        )

        # RETURN THE COOKIES (Catch Set-Cookie and pass back to Postman with explicit path='/')
        for cookie in response.cookies:
            age = 86400 if cookie.name == 'refresh_token' else 3600
            
            django_response.set_cookie(
                key=cookie.name,
                value=cookie.value,
                httponly=True,
                secure=False, 
                samesite='Lax',
                max_age=age,
                path='/' # <--- THIS FIXES THE GATEWAY BUG
            )
        
        return django_response
        
    except requests.RequestException as e:
        return JsonResponse({'error': f'Internal service error: {str(e)}'}, status=503)