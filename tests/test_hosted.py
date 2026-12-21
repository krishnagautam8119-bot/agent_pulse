import unittest
from fastapi import FastAPI, WebSocket
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from backend.agentpulse.hosted import Hosted


class HostedTests(unittest.TestCase):
    def test_shared_login(self):
        site = "https://example.onrender.com"
        app = FastAPI()
        app.add_middleware(Hosted,password="a"*24,host="example.onrender.com")
        @app.get("/")
        def home():
            return "private dashboard"
        @app.post("/api/launch")
        def launch():
            return "started"
        @app.websocket("/ws")
        async def stream(ws: WebSocket):
            await ws.accept()
            await ws.receive_text()
            await ws.send_text("private")
        with TestClient(app,base_url=site,headers={"origin":site}) as user:
            for path in ("/","/console","/docs","/api/traces","/owner"):
                response = user.get(path)
                self.assertEqual(response.status_code,401)
                self.assertEqual(response.headers["WWW-Authenticate"], 'Basic realm="AgentPulse"')
            self.assertEqual(user.get("/console",auth=("admin","bad")).status_code,401)
            self.assertEqual(user.post("/api/launch").status_code,401)
            with self.assertRaises(WebSocketDisconnect):
                with user.websocket_connect("/ws"):
                    pass
            import base64
            user.headers["Authorization"]="Basic "+base64.b64encode(b"admin:"+b"a"*24).decode()
            self.assertEqual(user.get("/",follow_redirects=False).headers["location"],"/console#overview")
            self.assertIn("private dashboard",user.get("/console").text)
            self.assertEqual(user.post("/api/launch").status_code,200)
            self.assertEqual(user.post("/api/launch",headers={"origin":"https://other.com"}).status_code,403)
            with user.websocket_connect("/ws",headers={"origin":site}) as ws:
                ws.send_text("next")
                self.assertEqual(ws.receive_text(),"private")
