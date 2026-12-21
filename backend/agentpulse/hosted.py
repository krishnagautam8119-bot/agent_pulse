"""Shared HTTP Basic login for the hosted console and its API."""
import base64
import secrets

from starlette.datastructures import Headers
from starlette.responses import PlainTextResponse, RedirectResponse


class Hosted:
    def __init__(self, app, password, host):
        self.app = app
        self.host = host
        if len(password) < 16 or not host:
            raise RuntimeError("Configure a hostname and a strong password.")
        self.auth = base64.b64encode(("admin:" + password).encode())

    async def __call__(self, scope, receive, send):
        kind = scope["type"]
        if kind not in ("http", "websocket"):
            return await self.app(scope, receive, send)
        headers = Headers(scope=scope)
        path = scope["path"]
        method = scope.get("method")
        if method == "GET" and path == "/api/health":
            return await self.app(scope, receive, send)
        scheme, _, value = headers.get("authorization", "").partition(" ")
        valid = scheme.lower() == "basic" and secrets.compare_digest(value.encode("latin1"), self.auth)
        same = headers.get("origin") == "https://" + self.host
        if kind == "websocket":
            if not valid or not same:
                return await send({"type":"websocket.close","code":1008})
            return await self.app(scope, receive, send)
        if not valid:
            return await PlainTextResponse("Authentication required",401,headers={
                "WWW-Authenticate": 'Basic realm="AgentPulse"', "Cache-Control":"no-store"
            })(scope,receive,send)
        if method not in ("GET","HEAD") and not same:
            return await PlainTextResponse("Invalid origin",403)(scope,receive,send)
        if method in ("GET","HEAD") and path in ("/","/owner","/access/admin","/index.html","/console/"):
            return await RedirectResponse("/console#overview",302,headers={"Cache-Control":"no-store"})(scope,receive,send)
        if path == "/console":
            scope = dict(scope,path="/",raw_path=b"/")
        async def private(message):
            if message["type"]=="http.response.start":
                message["headers"]=[(k,v) for k,v in message["headers"] if k.lower()!=b"cache-control"]+[
                    (b"cache-control",b"private, no-store"),(b"x-frame-options",b"DENY")]
            await send(message)
        return await self.app(scope,receive,private)
