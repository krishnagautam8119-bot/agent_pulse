import base64
import unittest
from fastapi import FastAPI, WebSocket
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from backend.agentpulse.hosted import Hosted


class HostedTests(unittest.TestCase):
    def test_access(self):
        host = "example.onrender.com"
        web = FastAPI()
        web.add_middleware(Hosted, password="a"*24, host=host)

        @web.websocket("/ws")
        async def live(ws: WebSocket):
            await ws.accept()
            await ws.close()

        auth = {"Authorization":"Basic "+base64.b64encode(b"admin:"+b"a"*24).decode()}
        with TestClient(web, base_url="https://"+host) as client:
            self.assertEqual(client.get("/docs").status_code,401)
            self.assertEqual(client.get("/docs",headers=auth).status_code,200)
            self.assertEqual(client.post("/api/demo/launch",headers=auth).status_code,403)
            with self.assertRaises(WebSocketDisconnect):
                with client.websocket_connect("/ws"):
                    pass
            with client.websocket_connect("/ws",headers={**auth,"Origin":"https://"+host}):
                pass

    def test_request_approve_revoke(self):
        import re
        site = "https://example.onrender.com"
        app = FastAPI()
        app.add_middleware(Hosted,password="a"*24,host="example.onrender.com")
        @app.get("/")
        def home():
            return "private dashboard"
        @app.websocket("/ws")
        async def stream(ws: WebSocket):
            await ws.accept()
            await ws.receive_text()
            await ws.send_text("private")
        with TestClient(app,base_url=site,headers={"origin":site}) as user:
            self.assertIn("Request access",user.get("/").text)
            self.assertEqual(user.get("/access/admin").status_code,401)
            owner=("admin","a"*24)
            for action in ("deny","approve"):
                pending=user.post("/access/request",data={"name":"<John>"})
                code=re.search("<code>(.+?)</code>",pending.text)[1]
                self.assertIn("&lt;John&gt;",user.get("/access/admin",auth=owner).text)
                self.assertEqual(user.post("/access/admin",data={"code":code,"action":"approve"}).status_code,401)
                self.assertEqual(user.get("/docs").status_code,401)
                user.post("/access/admin",auth=owner,data={"code":code,"action":action})
                if action=="deny":
                    self.assertIn("Request access",user.get("/").text)
            self.assertIn("private dashboard",user.get("/").text)
            self.assertEqual(user.post("/api/gemini/launch").status_code,403)
            with user.websocket_connect("wss://example.onrender.com/ws",headers={"origin":site,"cookie":"__Host-agentpulse="+user.cookies.get("__Host-agentpulse")}) as ws:
                user.post("/access/admin",auth=owner,data={"code":code,"action":"revoke"})
                ws.send_text("next")
                with self.assertRaises(WebSocketDisconnect):
                    ws.receive_text()
            self.assertEqual(user.get("/docs").status_code,401)
