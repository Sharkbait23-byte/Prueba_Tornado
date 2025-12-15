import tornado.web
import json

async def get_user_data(handler, required_keys=None):
    if required_keys is None:
        required_keys=['user_id', 'user']

    user_data={}
    for key in required_keys:
        cookie=handler.get_secure_cookie(key)

        if cookie:
            try:
                user_data[key]=cookie.decode()

            except UnicodeDecodeError:
                print(f"Error decoding cookie: {key}")
                return None
        else:
            return None

    return user_data

def requires_auth(required_keys=None):
    def decorator(method):
        async def wrapper(self, *args, **kwargs):
            user_data=await get_user_data(self, required_keys)
            if user_data:
                return await method(self, *args, **kwargs)
            else:
                self.redirect("/login")
        return wrapper
    return decorator

def requires_data_auth():
    def decorator(method):
        async def wrapper(self, *args, **kwargs):
            required_keys=['user_id', 'user', 'email']
            user_data=await get_user_data(self, required_keys)
            if user_data:
                return await method(self, *args, **kwargs)
            else:
                self.set_status(401)
                self.write(json.dumps({"error": "Unathorized"}))
        return wrapper
    return decorator

def requires_role(role_value):
    def decorator(method):
        async def wrapper(self, *args, **kwargs):
            role_cookie=self.get_secure_cookie('rol')
            if role_cookie and role_cookie.decode()==role_value:
                return await method(self, *args, **kwargs)
            else:
                self.set_status(403)
                self.write(json.dumps({"error":"Forbidden - Insufficient role"}))
        return wrapper
    return decorator
