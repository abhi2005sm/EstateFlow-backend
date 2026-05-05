# # from django.shortcuts import render

# # Create your views here.
# import json
# import requests
# from django.http import JsonResponse, HttpResponse
# from django.views.decorators.csrf import csrf_exempt
# import os

# # Load Registry.json dynamically
# REGISTRY_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'registry.json')
# with open(REGISTRY_PATH, 'r') as f:
#     REGISTRY = json.load(f)['services']

# def verify_token(auth_header):
#     """Pings Auth Service to validate the JWT"""
#     if not auth_header or not auth_header.startswith('Bearer '):
#         return False
    
#     token = auth_header.split(' ')[1]
#     # Use the URL from your registry.json
#     verify_url = f"{REGISTRY['auth']['url']}/auth/verify/" 
    
#     try:
#         response = requests.post(verify_url, json={"token": token})
#         return response.status_code == 200
#     except requests.RequestException:
#         return False

# @csrf_exempt
# def proxy_view(request, path):
#     """Single entry point for all API requests"""
#     method = request.method
#     headers = {
#         'Authorization': request.headers.get('Authorization', ''),
#         'Content-Type': request.headers.get('Content-Type', 'application/json'),
#     }
    
#     # 1. Route to Auth Service (Unprotected routes)
#     if path.startswith('auth/'):
#         target_url = f"{REGISTRY['auth']['url']}/{path}"
        
#     # 2. Route to User Service (Protected routes)
#     elif path.startswith(('owners/', 'tenants/', 'users/')):
#         # Authenticate first!
#         if not verify_token(headers['Authorization']):
#             return JsonResponse({'error': 'Unauthorized or Invalid Token'}, status=401)
            
#         target_url = f"{REGISTRY['users']['url']}/{path}"
        
#     # 3. Route Not Found
#     else:
#         return JsonResponse({'error': 'Service not found'}, status=404)

#     # Forward the request to the target microservice
#     try:
#         params = request.GET.dict()
#         data = request.body if request.body else None
        
#         response = requests.request(
#             method=method,
#             url=target_url,
#             headers=headers,
#             params=params,
#             data=data
#         )
        
#         return HttpResponse(
#             response.content,
#             status=response.status_code,
#             content_type=response.headers.get('Content-Type', 'application/json')
#         )
        
#     except requests.RequestException as e:
#         return JsonResponse({'error': f'Failed to connect to internal service: {str(e)}'}, status=503)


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

def verify_token(auth_header, auth_service_url):
    """Pings Auth Service to validate the JWT"""
    if not auth_header or not auth_header.startswith('Bearer '):
        return False
    
    token = auth_header.split(' ')[1]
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
    
    # Normalize the path to match registry.json format (e.g., /super-admin/stats/)
    full_path = f"/{path}"
    if not full_path.endswith('/'):
        full_path += '/'

    selected_service = None
    service_name_key = None

    # 1. Dynamic Routing Loop
    for name, info in services_registry.items():
        for route in info['routes']:
            if full_path.startswith(route):
                selected_service = info
                service_name_key = name
                break
        if selected_service:
            break

    # 2. Route Not Found
    if not selected_service:
        return JsonResponse({'error': 'Service not found'}, status=404)

    # 3. Security: Authenticate everything except the Auth service
    auth_header = request.headers.get('Authorization', '')
    if service_name_key != 'auth':
        if not verify_token(auth_header, services_registry['auth']['url']):
            return JsonResponse({'error': 'Unauthorized or Invalid Token'}, status=401)

    # 4. Forward the request
    target_url = f"{selected_service['url']}{full_path}"
    
    try:
        # Prepare headers (excluding host to avoid issues)
        forward_headers = {k: v for k, v in request.headers.items() if k.lower() != 'host'}
        
        response = requests.request(
            method=request.method,
            url=target_url,
            headers=forward_headers,
            params=request.GET.dict(),
            data=request.body if request.body else None,
            timeout=10
        )
        
        return HttpResponse(
            response.content,
            status=response.status_code,
            content_type=response.headers.get('Content-Type', 'application/json')
        )
        
    except requests.RequestException as e:
        return JsonResponse({'error': f'Internal service error: {str(e)}'}, status=503)