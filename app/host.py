"""Register only our stdio server. Leave conflicting or unrelated MCP entries alone."""
import base64, hashlib, json, os, shutil, subprocess, sys, tarfile, tempfile
from pathlib import Path
APP=Path(__file__).resolve().parent
BASE=APP.parent
NAME='weflow_local'
HOST=BASE/'client'/'bin'/'codex.exe'
PREFIX='package/vendor/x86_64-pc-windows-msvc/'

def host(install=False):
    if HOST.is_file(): return HOST
    # On clean machines install an official, pinned private client. On developer machines
    # prefer a native Codex if one already exists; never run an arbitrary .ps1 or .bat.
    exe=shutil.which('codex.exe')
    if exe: return Path(exe)
    if not install: raise RuntimeError('还没有安装 Codex，请先打开「配置微信读取」。')
    meta=json.loads((APP/'codex-dist.json').read_text(encoding='utf-8-sig'))
    print('首次设置：从 OpenAI 的 npm 官方包下载 Codex（约 120 MB）；无需管理员权限。',flush=True)
    with tempfile.TemporaryDirectory(dir=BASE) as temp:
        stage=Path(temp); archive=stage/'client.tgz'
        curl=Path(os.environ['SystemRoot'])/'System32/curl.exe'
        subprocess.run([str(curl),'--fail','--location','--retry','2','--connect-timeout','20','--max-time','600','--output',str(archive),meta['tarball']],check=True)
        with archive.open('rb') as f: digest=base64.b64encode(hashlib.file_digest(f,'sha512').digest()).decode()
        if 'sha512-'+digest!=meta['integrity']: raise RuntimeError('Codex 下载完整性校验失败。')
        dest=stage/'client'; dest.mkdir()
        with tarfile.open(archive,'r:gz') as t:
            for item in t:
                if not item.name.startswith(PREFIX) or not item.isfile(): continue
                rel=item.name[len(PREFIX):]; out=(dest/rel).resolve()
                if not out.is_relative_to(dest) or ':' in rel: raise RuntimeError('无效软件包。')
                out.parent.mkdir(parents=True,exist_ok=True)
                with t.extractfile(item) as inp,out.open('wb') as f: shutil.copyfileobj(inp,f)
        if not (dest/'bin/codex.exe').is_file(): raise RuntimeError('软件包缺少 Codex。')
        (BASE/'client').parent.mkdir(exist_ok=True)
        dest.rename(BASE/'client')
    return HOST

def output(args):
    return subprocess.run(list(map(str,args)),capture_output=True,text=True,encoding='utf-8',check=True).stdout

def entries(codex):
    return {r['name']:r for r in json.loads(output([codex,'mcp','list','--json']))}

def matches(row):
    t=row.get('transport') or {}
    return (t.get('type')=='stdio' and Path(t.get('command') or '')==BASE/'node/node.exe'
            and [Path(x) for x in t.get('args',[])]==[APP/'reader.mjs'])

def register(codex):
    previous=entries(codex).get(NAME)
    if previous:
        if not matches(previous): raise RuntimeError('已存在另一个 weflow_local。为保护原配置，本安装程序不会覆盖它。')
        if not previous.get('enabled'): raise RuntimeError('已有条目被禁用；请在客户端中检查其状态。')
        return
    output([codex,'mcp','add',NAME,'--',BASE/'node/node.exe',APP/'reader.mjs'])
    row=entries(codex).get(NAME,{})
    if not matches(row) or not row.get('enabled'): raise RuntimeError('Codex 未确认登记成功。')

def unregister():
    try: codex=host()
    except RuntimeError: return
    if matches(entries(codex).get(NAME,{})): output([codex,'mcp','remove',NAME])

