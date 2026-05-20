# api_gateway/core/middleware.py

class TokenForwardingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # 1. Grab the cookie sent by the Next.js frontend
        access_token = request.COOKIES.get('access_token')
        
        # 2. If the cookie exists, but there is no Authorization header...
        if access_token and 'HTTP_AUTHORIZATION' not in request.META:
            # 3. Inject it as a Bearer token! The Gateway will now forward this to the microservices.
            request.META['HTTP_AUTHORIZATION'] = f"Bearer {access_token}"
        
        return self.get_response(request)