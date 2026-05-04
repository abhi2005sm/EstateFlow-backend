# VetPharmX Microservices Project

## Setup Instructions
For each service (`api_gateway`, `auth_service`, `user_service`), follow these steps in separate terminals:

1. `cd <service_folder>`
2. `python -m venv venv`
3. `source venv/Scripts/activate`
4. `pip install -r requirements.txt`
5. `python manage.py migrate`
6. `python manage.py runserver <port>`

## Port Mapping
- **API Gateway:** Port 8000
- **Auth Service:** Port 8001
- **User Service:** Port 8002

## Testing
Always send requests to the **Gateway (8000)**. 
1. Register/Login at `/auth/` to get a JWT token.
2. Use that token as a **Bearer Token** for `/tenants/` or `/users/`.