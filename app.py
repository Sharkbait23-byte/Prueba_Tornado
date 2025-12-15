from tornado.ioloop import IOLoop
from tornado.web import Application
from handlers import MainHandler, CoursesHandler, AboutHandler, LoginHandler, LogoutHandler, LoginMonitorWebSocket, MonitorHandler, StudentdashHandler, StudentdashDataHandler, ErrorHandler, AdmindashHandler, AdmindashDataHandler, CoursesDataHandler, EnrollHandler, TestHandler, CursosHandler
from utils.connection import load_config, CookiesLoader
import asyncio
import psutil
import json
import signal


config=load_config('utils/connection.yaml')
cookie_loader= CookiesLoader(config)

async def monitor_performance():
    while True:
        cpu_usage=psutil.cpu_percent()
        memory_usage=psutil.virtual_memory().percent 
        process_count = len(psutil.pids())

        data={
                "type": "performance",
                "cpu":cpu_usage,
                "memory":memory_usage,
                "processes":process_count
        }


        await LoginMonitorWebSocket.notify_admins(json.dumps(data))

        await asyncio.sleep(2)


async def make_app():
    return Application([
        (r"/", MainHandler),
        (r"/courses", CoursesHandler),
        (r"/about", AboutHandler),
        (r"/login", LoginHandler),
        (r"/logout", LogoutHandler),
        (r"/monitor", MonitorHandler),
        (r"/ws", LoginMonitorWebSocket),
        (r"/studentdash", StudentdashHandler),
        (r"/admindash", AdmindashHandler),
        (r"/api/studentdash/(.*)", StudentdashDataHandler),
        (r"/api/admindash/(.*)", AdmindashDataHandler),
        (r"/api/courses/(.*)", CoursesDataHandler),
        (r"/api/enroll", EnrollHandler),
        (r"/course/undefined", CursosHandler),
        (r"/test", TestHandler)
        ],
                       default_handler_class=ErrorHandler, 
                       cookie_secret=cookie_loader.get_cookie(), 
                       template_path="templates", 
                       static_path="static", 
                       debug=True
                       )

async def main():
    app=await make_app()
    app.listen(8888, address="0.0.0.0")
    print("Server is running in http://localhost:8888")
    asyncio.create_task(monitor_performance())
    await asyncio.Event().wait()

def signal_handler(sig, frame):
    print('Caught signal: %s' % sig)
    IOLoop.current().add_callback(shutdown)

def shutdown():
    print('Stopping http server')
    IOLoop.current().stop()
    print('Exiting...')

if __name__=="__main__":
    asyncio.run(main())
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    IOLoop.current().start()
  
