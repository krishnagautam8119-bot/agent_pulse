import os,time
from unittest.mock import patch
with patch.dict(os.environ,RENDER='true',RENDER_EXTERNAL_HOSTNAME='staging.invalid',AGENTPULSE_STANDALONE='1',SUPABASE_URL='',SUPABASE_PUBLISHABLE_KEY=''):
 start=time.perf_counter()
 from fastapi.testclient import TestClient
 from backend.agentpulse.main import app
 with TestClient(app,base_url='https://staging.invalid') as c:
  assert c.get('/api/health').status_code==200
  print('Local Render mode import and first health check in ms',round(1000*(time.perf_counter()-start)))
  assert not c.get('/api/config').json()['standalone']
  for p in ('/','/signup','/signin','/console','/auth/callback','/auth/reset'):
   assert c.get(p).status_code==200
  assert c.get('/api/profile').status_code==401
  assert c.get('/api/health',headers={'host':'other.invalid'}).status_code==400
  assert c.post('/api/telemetry',headers={'origin':'http://staging.invalid'}).status_code==403
 print('Hosted guard and routing passed')
