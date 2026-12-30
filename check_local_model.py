"""Manual opt-in smoke test. Uses only the existing loopback Ollama adapter."""
import asyncio
import os
import tempfile
from pathlib import Path
from unittest.mock import patch


async def check():
    from backend.agentpulse.local import Local
    from backend.agentpulse.store import db, initialize
    async def collect(event):
        if event['event_type']=='finish':
            print(event['agent_id'],event['status'],event['metadata'].get('category') or '')
    initialize()
    engine=Local(collect)
    await engine.client.check()
    objective='Draft a short release checklist for a fictional offline notes app.'
    failed=await engine.launch(objective, failure={'agent':'coding','kind':'timeout'})
    await engine.task
    with db() as conn:
        result=conn.execute('SELECT category FROM incidents WHERE trace_id=?',(failed,)).fetchone()
        if not result or result[0]!='injected_timeout':
            raise RuntimeError('The run did not reach the controlled failure. Review the model status above.')
    retry=await engine.launch(original=failed)
    await engine.task
    with db() as conn:
        agents={r[0] for r in conn.execute("SELECT agent_id FROM executions WHERE trace_id=? AND status='success'",(retry,))}
        if agents!={'coding','verification','reporting'}:
            raise RuntimeError('Unexpected recovery result')
    print('Real local retry completed. Three upstream steps reused. Review output quality separately.')


if __name__=='__main__':
    if not os.getenv('AGENTPULSE_MODEL') or os.getenv('RENDER') or os.getenv('AGENTPULSE_HOSTED')=='1':
        raise SystemExit('Run locally with AGENTPULSE_MODEL set to an installed local tag.')
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{'AGENTPULSE_DB':str(Path(tmp)/'test.db'),'SUPABASE_URL':''}):
        asyncio.run(check())
