# from django.shortcuts import render

# Create your views here.
import json
import requests
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
import os

# Load Registry.json dynamically
REGISTRY_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'registry.json')
with open(REGISTRY_PATH, 'r') as f:
    REGISTRY = json.load(f)['services']

def verify_token(auth_header):
    """Pings Auth Service to validate the JWT"""
    if not auth_header or not auth_header.startswith('Bearer '):
        return False
    
    token = auth_header.split(' ')[1]
    # Use the URL from your registry.json
    verify_url = f"{REGISTRY['auth']['url']}/auth/verify/" 
    
    try:
        response = requests.post(verify_url, json={"token": token})
        return response.status_code == 200
    except requests.RequestException:
        return False

@csrf_exempt
def proxy_view(request, path):
    """Single entry point for all API requests"""
    method = request.method
    headers = {
        'Authorization': request.headers.get('Authorization', ''),
        'Content-Type': request.headers.get('Content-Type', 'application/json'),
    }
    
    # 1. Route to Auth Service (Unprotected routes)
    if path.startswith('auth/'):
        target_url = f"{REGISTRY['auth']['url']}/{path}"
        
    # 2. Route to User Service (Protected routes)
    elif path.startswith(('owners/', 'tenants/', 'users/')):
        # Authenticate first!
        if not verify_token(headers['Authorization']):
            return JsonResponse({'error': 'Unauthorized or Invalid Token'}, status=401)
            
        target_url = f"{REGISTRY['users']['url']}/{path}"
        
    # 3. Route Not Found
    else:
        return JsonResponse({'error': 'Service not found'}, status=404)

    # Forward the request to the target microservice
    try:
        params = request.GET.dict()
        data = request.body if request.body else None
        
        response = requests.request(
            method=method,
            url=target_url,
            headers=headers,
            params=params,
            data=data
        )
        
        return HttpResponse(
            response.content,
            status=response.status_code,
            content_type=response.headers.get('Content-Type', 'application/json')
        )
        
    except requests.RequestException as e:
        return JsonResponse({'error': f'Failed to connect to internal service: {str(e)}'}, status=503)