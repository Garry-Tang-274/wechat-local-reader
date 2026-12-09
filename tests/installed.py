"""Exercise an installed image with a new local profile, no system Node/Python/Codex."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
from unittest.mock import patch
root=Path(sys.argv[1]).resolve()
py=root/'python/python.exe'
node=root/'node/node.exe'
app=root/'app'
def run(*args,input=None,success=True):
    cmd=subprocess.run(list(map(str,args)),input=input,encoding='utf-8',capture_output=True,timeout=700)
    if success and cmd.returncode:
        raise RuntimeError(f'{Path(args[0]).name} exited {cmd.returncode}: '+cmd.stdout[-800:]+cmd.stderr[-800:])
    return cmd

with tempfile.TemporaryDirectory(prefix='wx-install-check-') as path:
    temp=Path(path)
    env={'PATH':str(Path(os.environ['SystemRoot'])/'System32'),'LOCALAPPDATA':str(temp/'local'),
         'APPDATA':str(temp/'roaming'),'USERPROFILE':str(temp/'user'),'CODEX_HOME':str(temp/'codex'),
         'PYTHONUTF8':'1'}
    for key in ('LOCALAPPDATA','APPDATA','USERPROFILE','CODEX_HOME'): Path(env[key]).mkdir()
    with patch.dict(os.environ,env):
        run(py,'-B','-X','utf8',app/'onboard.py','setup',input='\n')
        codex=root/'client/bin/codex.exe'
        def get(): return json.loads(run(codex,'mcp','get','weflow_local','--json').stdout)
        assert Path(get()['transport']['command'])==node
        no_access=json.loads(run(py,'-B',app/'backend.py','sessions',input='{}').stdout)
        assert not no_access['success']
        run(node,app/'selftest.mjs')
        run(py,'-B',app/'onboard.py','setup',input='\n')  # idempotent
        run(py,'-B',app/'onboard.py','uninstall')
        assert not json.loads(run(codex,'mcp','list','--json').stdout)
        run(codex,'mcp','add','weflow_local','--',node,'preserve-other-server')
        assert run(py,'-B',app/'onboard.py','setup',input='\n',success=False).returncode!=0
        run(py,'-B',app/'onboard.py','uninstall')
        assert get()['transport']['args']==['preserve-other-server']
print('PASS: clean-profile setup, official client, MCP registration, encrypted query, restart, conflict and removal.')

