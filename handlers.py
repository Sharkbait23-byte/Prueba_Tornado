from tornado.websocket import WebSocketHandler
from tornado.web import RequestHandler
from utils.connection import load_config, DatabaseConnection, QueryLoader
import traceback
import datetime
import asyncio
import json
import logging
import colorlog
from utils.security import requires_auth, requires_data_auth, requires_role 

#Connection.py section
config=load_config('utils/connection.yaml')
query_loader=QueryLoader(config)

#Logs section
#Dont delete, yet (Show all get/post messages)
#logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
handler=colorlog.StreamHandler()

formatter= colorlog.ColoredFormatter(
        '%(log_color)s%(asctime)s - %(levelname)s - %(message)s',
        log_colors={
            'DEBUG':'cyan',
            'INFO':'green',
            'WARNING':'yellow',
            'ERROR':'red',
            'CRITICAL':'red,bg_white',
            },
        secondary_log_colors={},
        style='%'
)

handler.setFormatter(formatter)

logger=logging.getLogger()
logger.addHandler(handler)
logger.setLevel(logging.INFO)

logger.debug('This is a debug message')
logger.info('This is an info message')
logger.warning('This is a warning message')
logger.error('This is an error message')
logger.critical('This is a critical message')

#Error handler
class ErrorHandler(RequestHandler):
    def write_error(self, status_code, **kwargs):
        self.render("404.html")
        """if status_code==404:
            logging.warning(f"404 Error: {self.request.method} {self.request.uri}")
            self.render("404.html")
        else:
            logging.error(f"HTTP Error {status_code}: {self.request.method} {self.request.uri}")
            self.render("404.html")"""

#Simple handler
class MainHandler(RequestHandler):
    async def get(self):
        self.render("index.html")

class CoursesHandler(RequestHandler):
    async def get(self):
        self.render("courses.html")

class AboutHandler(RequestHandler):
    async def get(self):
        self.render("about.html")

class MonitorHandler(RequestHandler):
    async def get(self):
        self.render("monitor.html")

class TestHandler(RequestHandler):
    async def get(self):
        self.render("test.html")

class CursosHandler(RequestHandler):
    @requires_auth()
    async def get(self):
        self.render("cursos.html")

#Websocket handler
class LoginMonitorWebSocket(WebSocketHandler):
    clients = set()

    async def open(self):
        ip_address = self.request.remote_ip
        LoginMonitorWebSocket.clients.add(self)
        ms={
                "type":"ws_connection",
                "message":f"Connected from {ip_address}",
                "timestamp":datetime.datetime.now().isoformat(),
                "responseTime":""
                }
        await self.notify_admins(json.dumps(ms))
    
    async def on_close(self):
        LoginMonitorWebSocket.clients.remove(self)

    @classmethod
    async def notify_admins(cls, message):
        for client in cls.clients:
            if client.ws_connection:
                await client.write_message(message)

    @classmethod
    def send_updates(cls, message):
        """Send updates to all connected clients."""
        for client in cls.clients:
            client.write_message(message)

#Login
class LoginHandler(RequestHandler):
    async def get(self):
        self.render("login.html")

    async def post(self):
        start_time=datetime.datetime.now()

        email = self.get_argument("email", "")
        password = self.get_argument("password", "")
        ip_address = self.request.remote_ip
        params=(email, password)

        try: 
            async with DatabaseConnection(config) as db:
                await db.connect()
                query_start=datetime.datetime.now()
                
                try: 
                    query=query_loader.get_query('login')
                    user= await db.fetch_all(query, params)
                except Exception as e:
                    query_end=datetime.datetime.now()
                    query_time=(query_end-query_start).total_seconds()*1000
                    ms={
                            "type":"query_error",
                            "message":f"Query failed: {e}",
                            "timestamp":datetime.datetime.now().isoformat(),
                            "responseTime":query_time
                            }
                    await LoginMonitorWebSocket.notify_admins(json.dumps(ms))

                await db.close()

            end_time=datetime.datetime.now()
            response_time= (end_time-start_time).total_seconds()*1000

            if user:
                data = dict(user[0])
                
                user_id=data["user_id"]
                nombre=data["Nombre"]
                correo=data["Correo"]
                rol=data["Rol"]

                #Set secure to true for production
                self.set_secure_cookie("user_id", str(user_id), expires_days=1, httponly=True, secure=False, samesite="Lax")
                self.set_secure_cookie("user", str(nombre), expires_days=1, httponly=True, secure=False, samesite="Lax")
                self.set_secure_cookie("email", str(correo), expires_days=1, httponly=True, secure=False, samesite="Lax")
                self.set_secure_cookie("rol", str(rol), expires_days=1, httponly=True, secure=False, samesite="Lax")
                ms={
                        "type":"login",
                        "message":f"User: {email} logged in from {ip_address}",
                        "timestamp":datetime.datetime.now().isoformat(),
                        "responseTime":response_time
                        }
                await LoginMonitorWebSocket.notify_admins(json.dumps(ms))


                response = {
                "success": True,
                "message": "Inicio de sesión exitoso",
                "rol":rol
                }
                self.write(response)
            else:
                ms={
                        "type":"failed_login",
                        "message":f"Failed login attempt from: {ip_address} for: {email}",
                        "timestamp":datetime.datetime.now().isoformat(),
                        "responseTime":response_time
                        }
                await LoginMonitorWebSocket.notify_admins(json.dumps(ms))


                self.write({"status": "Failed", "error":"Invalid Credentials"})

        except Exception as e:
            ms={
                        "type":"error",
                        "message":f"Error during login for {email}: {e}\n\n{traceback.format_exc()}\n\n",
                        "timestamp":datetime.datetime.now().isoformat(),
                        "responseTime":response_time
                        }
            await LoginMonitorWebSocket.notify_admins(json.dumps(ms))

            self.write({"status":"Failed", "error": "Internal Server Error"})

class LogoutHandler(RequestHandler):
    async def get(self):
        user_data={value: self.get_secure_cookie(value).decode() for value in ['user_id', 'user', 'email'] if self.get_secure_cookie(value)}
        ms={
                    "type":"logout",
                    "message":f"User: {user_data.get('email')} logged out",
                    "timestamp":datetime.datetime.now().isoformat(),
                    "responseTime":""
                    }
        await LoginMonitorWebSocket.notify_admins(json.dumps(ms))


        self.clear_cookie("user_id")
        self.clear_cookie("user")
        self.clear_cookie("email")
        self.clear_cookie("rol")       
        self.redirect("/login")


#Dashboards
class StudentdashHandler(RequestHandler):
    @requires_auth()
    async def get(self):
        self.render("studentdash.html", user=self.get_secure_cookie("user").decode())
        """user_data={value: self.get_secure_cookie(value).decode() for value in ['user_id', 'user'] if self.get_secure_cookie(value)}
        if user_data:
            self.render("studentdash.html", user=user_data.get('user'))
        else:
            self.redirect("/login")"""

class AdmindashHandler(RequestHandler):
    @requires_role('Administrador')
    async def get(self):
        self.render("admindash.html", user=self.get_secure_cookie("user").decode())
        """user_data={value: self.get_secure_cookie(value).decode() for value in ['user_id', 'user'] if self.get_secure_cookie(value)}
        if user_data:
            self.render("admindash.html", user=user_data.get('user'))
        else:
            self.redirect("/login")"""


#Dashboards APIs
class StudentdashDataHandler(RequestHandler):
    async def get(self, section):
        start_time=datetime.datetime.now()
        ip_address=self.request.remote_ip
        params=(section, )
        try:
            async with DatabaseConnection(config) as db:
                await db.connect()
                query_start=datetime.datetime.now()

                try:
                    query=query_loader.get_query('studentdash')
                    content=await db.fetch_all(query, params)
                except Exception as e:
                    query_end=datetime.datetime.now()
                    query_time=(query_end-query_start).total_seconds()*1000
                    ms={
                            "type":"query_error",
                            "message":f"Query failed: {e}",
                            "timestamp":datetime.datetime.now().isoformat(),
                            "responseTime":query_time
                            }
                    await LoginMonitorWebSocket.notify_admins(json.dumps(ms))

                await db.close()

            end_time=datetime.datetime.now()
            response_time=(end_time-start_time).total_seconds()*1000

            
            dashboard=dict(content[0])

            self.write(json.dumps(dashboard))


        except Exception as e:
            ms={
                        "type":"error",
                        "message":f"Error during data fetch for {self.get_secure_cookie("email").decode()}: {e}\n\n{traceback.format_exc()}\n\n",
                        "timestamp":datetime.datetime.now().isoformat(),
                        "responseTime":response_time
                        }
            await LoginMonitorWebSocket.notify_admins(json.dumps(ms))


class AdmindashDataHandler(RequestHandler):
    @requires_role(role_value='Administrador')
    async def get (self, section):
        start_time=datetime.datetime.now()
        ip_address=self.request.remote_ip
        params=(section,)
        try:
            async with DatabaseConnection(config) as db:
                await db.connect()
                query_start=datetime.datetime.now()
                try:
                    query=query_loader.get_query('admindash')
                    content=await db.fetch_all(query, params)
                except Exception as e:
                    query_end=datetime.datetime.now()
                    query_time=(query_end-query_start).total_seconds()*1000
                    ms={
                            "type":"query_error",
                            "message":f"Query failed: {e}",
                            "timestamp":datetime.datetime.now().isoformat(),
                            "responseTime":query_time
                            }
                    await LoginMonitorWebSocket.notify_admins(json.dumps(ms))
                await db.close()

            end_time=datetime.datetime.now()
            response_time=(end_time-start_time).total_seconds()*1000

            
            dashboard=dict(content[0])
            self.write(json.dumps(dashboard))

        except Exception as e:
            ms={
                    "type":"error",
                    "message":f"Error during data fetch for {self.get_secure_cookie("email").decode()}: {e}\n\n{traceback.format_exc()}\n\n",
                    "timestamp":datetime.datetime.now().isoformat(),
                    "responseTime":response_time
                    }
            await LoginMonitorWebSocket.notify_admins(json.dumps(ms))



#Courses APIs
class CoursesDataHandler(RequestHandler):
    @requires_auth()
    async def get(self, data):
        start_time=datetime.datetime.now()
        ip_address=self.request.remote_ip

        user=int(self.get_secure_cookie("user_id").decode())
        params=(user,)
        try:
            async with DatabaseConnection(config) as db:
                await db.connect()
                query_start=datetime.datetime.now()

                try:
                    query=query_loader.get_query(data)
                    courses =await db.fetch_all(query, params)
                except Exception as e:
                    query_end=datetime.datetime.now()
                    query_time=(query_end-query_start).total_seconds()*1000
                    ms={
                            "type":"query_error",
                            "message":f"Query failed: {e}",
                            "timestamp":datetime.datetime.now().isoformat(),
                            "responseTime":query_time
                            }
                    await LoginMonitorWebSocket.notify_admins(json.dumps(ms))

                await db.close()

            end_time=datetime.datetime.now()
            response_time=(end_time-start_time).total_seconds()*1000

            self.write(json.dumps(courses))
        except Exception as e:
            ms={
                        "type":"error",
                        "message":f"Error during data fetch for {self.get_secure_cookie("email").decode()}: {e}\n\n{traceback.format_exc()}\n\n",
                        "timestamp":datetime.datetime.now().isoformat(),
                        "responseTime":response_time
                        }
            await LoginMonitorWebSocket.notify_admins(json.dumps(ms))



class EnrollHandler(RequestHandler):
    @requires_auth()
    async def post(self):
        start_time=datetime.datetime.now()
        ip_address=self.request.remote_ip

        user_id=int(self.get_secure_cookie("user_id").decode())
        data=json.loads(self.request.body)
        course_id = int(data.get("course_id"))
        params=(user_id, course_id )
        print(params)
        try:
            async with DatabaseConnection(config) as db:
                await db.connect()
                query_start=datetime.datetime.now()
                print(params)

                try:
                    query=query_loader.get_query('enroll')
                    print(query)
                    print(params)
                    courses =await db.execute(query, params)
                except Exception as e:
                    query_end=datetime.datetime.now()
                    query_time=(query_end-query_start).total_seconds()*1000
                    ms={
                            "type":"query_error",
                            "message":f"Query failed: {e}",
                            "timestamp":datetime.datetime.now().isoformat(),
                            "responseTime":query_time
                            }
                    await LoginMonitorWebSocket.notify_admins(json.dumps(ms))

                await db.close()

            end_time=datetime.datetime.now()
            response_time=(end_time-start_time).total_seconds()*1000

            print(courses)
        except Exception as e:
            ms={
                        "type":"error",
                        "message":f"Error during data fetch for {self.get_secure_cookie("email").decode()}: {e}\n\n{traceback.format_exc()}\n\n",
                        "timestamp":datetime.datetime.now().isoformat(),
                        "responseTime":response_time
                        }
            await LoginMonitorWebSocket.notify_admins(json.dumps(ms))
                


                    





    


