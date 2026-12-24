"""Process-isolated regression runner. Uses a new Unix-socket-only cluster per invocation."""
import argparse
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile
import time

import psycopg
import yaml

parser=argparse.ArgumentParser()
parser.add_argument('--staging', action='store_true', help='Also request the fixed staging URL, GET only')
args=parser.parse_args()
os.umask(0o077)
env={k:os.environ[k] for k in ('PATH','HOME','LANG','TMPDIR','USER','LOGNAME','DISPLAY','XDG_RUNTIME_DIR') if k in os.environ}
env.update(PYTHONPATH=str(Path.cwd()),QTWEBENGINE_CHROMIUM_FLAGS='--disable-gpu')
py=sys.executable
bin_dir=Path(os.environ['QA_PG_BIN'])
logs=Path('.runtime/verification')/time.strftime('%Y%m%d-%H%M%S')
logs.mkdir(parents=True,exist_ok=True)
failed=[]

def command(*cmd, timeout=180):
    return sp.check_output(cmd,env=env,stderr=sp.STDOUT,timeout=timeout,text=True)

def check(name, fn):
    start=time.monotonic()
    try:
        result=fn() or ''
        if name=='backend' and ('skipped=' in result or 'Ran 0 tests' in result):
            raise AssertionError('Incomplete backend suite')
    except Exception as exc:
        failed.append(name)
        result=getattr(exc,'output',None) or type(exc).__name__
    if isinstance(result,bytes):
        result=result.decode(errors='replace')
    (logs/(name+'.log')).write_text(result)
    print('FAIL' if name in failed else 'PASS',name,round(time.monotonic()-start,2),'s',flush=True)

def manifest():
    service=yaml.safe_load(Path('render.yaml').read_text())['services'][0]
    assert service['runtime']=='python' and service['healthCheckPath']=='/api/health'
    for key in ['buildCommand','startCommand']:
        shell,script=service[key].split()
        assert shell=='bash' and Path(script).is_file()
    for script in Path('scripts').glob('*.sh'):
        command('bash','-n',script)
    assert {v['key'] for v in service['envVars'] if v.get('sync') is False}=={'SUPABASE_PUBLISHABLE_KEY','AGENTPULSE_DATABASE_URL'}

def exports_qt(width,height):
    url=command(py,'-m','tests.browser').strip().splitlines()[-1]
    assert url.startswith('file:')
    return command(py,'-m','tests.qt_browser',url,str(width),str(height))

def safety():
    command('git','diff','--check')
    for name in ('.env','.env.local','frontend/.env'):
        command('git','check-ignore',name)
    pattern=re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|(?:sk-(?:proj-|ant-)?|sb_secret_|sb_publishable_|pplx-|xai-)[A-Za-z0-9_-]{24,}|AIza[A-Za-z0-9_-]{34,}|eyJ[\w-]{14,}\.eyJ[\w-]{14,}\.[\w-]{15,}|gh[pousr]_[a-zA-Z0-9]{30,}')
    paths=[Path(p) for p in command('git','ls-files','-co','--exclude-standard').splitlines()]
    paths.extend(Path('frontend/dist').rglob('*'))
    for f in paths:
        if f.is_file():
            assert not pattern.search(f.read_bytes())
            assert not f.name.startswith('.env') or f.name=='.env.example'

def database():
    with psycopg.connect(host=env['AP_TEST_SOCKET'],port=54985,dbname='postgres',user='postgres',autocommit=True) as conn:
        conn.execute('create schema auth; create table auth.users(id uuid primary key); create role anon; create role authenticated')
        for migration in sorted(Path('supabase/migrations').glob('*.sql')):
            conn.execute(migration.read_text())

if not __debug__:
    raise SystemExit('Python assertions are required.')
check('manifest',manifest)
check('production-build',lambda:command('npm','--prefix','frontend','run','build'))
check('git-bundle',safety)
check('render',lambda:command(py,'-m','tests.render_smoke'))
check('benchmark',lambda:command(py,'-m','tests.benchmark'))
with tempfile.TemporaryDirectory(prefix='apqa-',dir='/tmp') as temp:
    cluster=Path(temp)/'pg'
    env['AP_TEST_SOCKET']=temp
    env['TMPDIR']=temp
    try:
        command(bin_dir/'initdb','-D',cluster,'-U','postgres','-A','trust','--no-locale','-E','UTF8')
        command(bin_dir/'pg_ctl','-D',cluster,'-l',Path(temp)/'postgres.log','-o',f"-h '' -k {temp} -p 54985",'start')
        database()
        check('backend',lambda:command(py,'-m','unittest','discover','-s','tests','-v'))
        check('workspace',lambda:command(py,'-m','tests.workspace_browser'))
    except Exception as exc:
        failed.append('fixture')
        (logs/'fixture.log').write_text(str(getattr(exc,'output',None) or type(exc).__name__))
        print('BLOCKED isolated PostgreSQL fixture',type(exc).__name__)
    finally:
        if (cluster/'postmaster.pid').exists():
            command(bin_dir/'pg_ctl','-D',cluster,'-m','fast','stop')
        env.pop('AP_TEST_SOCKET')
    check('frontend',lambda:sp.check_output(['node','check.mjs'],cwd='frontend',env=env,stderr=sp.STDOUT,text=True,timeout=90))
    for test in ['showcase','auth_browser','exports_browser']:
        check(test,lambda:command(py,'-m','tests.'+test))
    for width,height in [(1440,1000),(1280,720),(390,844)]:
        check(f'qt-{width}',lambda: exports_qt(width,height))
    if args.staging:
        check('staging',lambda:command(py,'-m','tests.staging_smoke',timeout=300))
print('Logs:',logs,'Failed or blocked:',failed)
sys.exit(bool(failed))
