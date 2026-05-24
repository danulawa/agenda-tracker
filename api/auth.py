import os
from functools import wraps
from flask import request, jsonify
from supabase import create_client, Client

# Load credentials
supabase_url = os.environ.get("SUPABASE_URL")
supabase_key = os.environ.get("SUPABASE_ANON_KEY")
flask_env = os.environ.get("FLASK_ENV", "development")

# Initialize client if configured
supabase_client = None
if supabase_url and supabase_key:
    try:
        supabase_client = create_client(supabase_url, supabase_key)
    except Exception as e:
        print(f"Warning: Failed to initialize Supabase client: {e}")

def require_auth(f):
    """
    Decorator to protect admin endpoints.
    Verifies the JWT Bearer token supplied in the Authorization header against Supabase.
    Includes a local developer fallback if Supabase environment variables are not yet defined.
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get("Authorization")
        
        # 1. Check if Authorization header exists and has the correct prefix
        if not auth_header or not auth_header.startswith("Bearer "):
            return jsonify({
                "error": "Unauthorized", 
                "message": "Missing or malformed Authorization header. Expected 'Bearer <token>'."
            }), 401
            
        token = auth_header.split(" ")[1]
        
        # 2. Local Developer Mock Bypass
        # If Supabase credentials are not configured, OR we are explicitly in dev mode and using the mock token, bypass auth
        is_dev = flask_env == "development"
        supabase_not_configured = not supabase_url or not supabase_key or supabase_client is None
        
        if token == "mock-admin-token" and (is_dev or supabase_not_configured):
            # Attach a mock user object
            request.user = {
                "id": "mock-admin-id",
                "email": "local-developer@agendatrack.local",
                "role": "authenticated"
            }
            return f(*args, **kwargs)
            
        # 3. If Supabase is not configured and token isn't mock, guide the developer
        if supabase_not_configured:
            return jsonify({
                "error": "Authentication Misconfigured",
                "message": "Supabase environment variables are missing in your local .env configuration. "
                           "For local development, you may pass 'mock-admin-token' as the Bearer token."
            }), 500

        # 4. Standard Supabase Authentication
        try:
            # Query the Supabase Auth server using the token to check validity and get user profile
            user_response = supabase_client.auth.get_user(token)
            if not user_response or not user_response.user:
                return jsonify({
                    "error": "Unauthorized", 
                    "message": "Invalid or expired Supabase authentication session."
                }), 401
                
            # Attach Supabase user context to the flask request
            request.user = user_response.user
        except Exception as e:
            return jsonify({
                "error": "Unauthorized", 
                "message": f"Authentication validation failed: {str(e)}"
            }), 401
            
        return f(*args, **kwargs)
    return decorated
