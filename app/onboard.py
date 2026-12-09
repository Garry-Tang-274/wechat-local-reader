import getpass, os, subprocess, sys, warnings
from pathlib import Path
import backend, host, vault

def setup():
    print('微信本地读取 · 配置向导\n只读联系人、会话和消息。无需提供微信登录密码。\n')
    codex=host.host(install=True)
    host.register(codex)
    print('✓ 已登记 Codex 本地工具。')
    if vault.location().is_file() and input('已有本工具的授权，重新选择账号？[y/N] ').lower()!='y': return
    root=Path.home()/'xwechat_files'
    accounts=sorted(p for p in root.iterdir() if backend.contact_file(p).is_file()) if root.is_dir() else []
    for i,p in enumerate(accounts,1): print(f'  {i}. {p.name}')
    s=input('账号序号，或包含 db_storage 的账号目录完整路径（回车跳过授权）：').strip().strip('"')
    if not s:
        print('软件已安装，尚未授权读取。以后可从开始菜单继续。'); return
    if s.isdecimal():
        if not 1<=int(s)<=len(accounts): raise ValueError('账号序号无效。')
        account=accounts[int(s)-1]
    else: account=Path(s)
    if not backend.contact_file(account).is_file(): raise ValueError('所选目录中没有 db_storage/contact/contact.db。')
    if not sys.stdin.isatty(): raise RuntimeError('授权必须由你在本机终端完成。')
    print('请输入你已经持有的数据库口令；没有口令请按回车。这不是微信登录密码。')
    with warnings.catch_warnings():
        warnings.simplefilter('error',getpass.GetPassWarning)
        phrase=getpass.getpass('数据库口令（输入时不会显示）：').strip()
    if not phrase: print('已跳过，没有读取或保存授权。'); return
    backend.authorize(account,phrase)
    print('✓ 联系人库和消息库已验证。打开开始菜单「用 ChatGPT 读微信」，选择用 ChatGPT 账号登录。\n试问：总结「你的群名」最近 5 条消息。')

def main():
    action=sys.argv[1] if len(sys.argv)>1 else 'setup'
    if action=='uninstall':
        try: host.unregister()
        finally: vault.location().unlink(missing_ok=True)
        return
    if action=='start':
        codex=host.host()
        host.register(codex)
        # Start in a dedicated, empty working directory rather than the user's documents.
        cwd=vault.location().parent.parent/'workspace'; cwd.mkdir(parents=True,exist_ok=True)
        raise SystemExit(subprocess.call([str(codex)],cwd=cwd))
    if action=='revoke':
        vault.location().unlink(missing_ok=True); print('本工具的本地授权已清除。')
    elif action=='demo':
        subprocess.run([str(host.BASE/'node/node.exe'),str(host.APP/'selftest.mjs')],check=True)
    elif action=='setup': setup()
    else: raise ValueError('未知操作。')

if __name__=='__main__':
    code=0
    try: main()
    except (KeyboardInterrupt,EOFError): print('\n已取消。'); code=1
    except (RuntimeError,ValueError) as e: print('未完成：',e); code=1
    except Exception: print('未完成：请检查网络、账号数据路径和数据库口令，再从开始菜单重试。'); code=1
    if sys.stdin.isatty() and sys.argv[1:2]!=['uninstall']:
        try: input('\n按回车关闭。')
        except (EOFError,KeyboardInterrupt): pass
    sys.exit(code)


