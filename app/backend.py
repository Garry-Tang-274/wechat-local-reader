"""Read only the account explicitly selected by this Windows user."""
import contextlib, json, os, re, shutil, sys, tempfile
from pathlib import Path
from sqlcipher3 import dbapi2 as sql
from nt_common import derive_database_key
from read_queries import get_messages, get_sessions
import vault

def shards(account):
    return sorted(p for p in (account/'db_storage/message').glob('message_*.db')
                  if re.fullmatch(r'message_\d+\.db',p.name))

@contextlib.contextmanager
def connect(path, phrase):
    # No journal, cache or shared-memory files are created beside WeChat databases.
    if not path.is_file(): raise ValueError('找不到数据库')
    with contextlib.ExitStack() as stack:
        work=path
        if Path(str(path)+'-wal').exists():
            temp=Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='wechat-reader-')))
            work=temp/path.name
            shutil.copyfile(path,work)
            for suffix in ('-wal','-shm'):
                src=Path(str(path)+suffix)
                if src.is_file(): shutil.copyfile(src,Path(str(work)+suffix))
            uri=work.as_uri()+'?mode=ro'
        else: uri=work.as_uri()+'?mode=ro&immutable=1'
        key,salt=derive_database_key(work,'','',phrase)
        if not key or not salt: raise ValueError('数据库文件头无效')
        db=sql.connect(uri,uri=True)
        stack.callback(db.close)
        db.execute(f"""PRAGMA key = "x'{key}{salt}'" """)
        db.execute('PRAGMA query_only=ON')
        db.execute('SELECT count(*) FROM sqlite_master').fetchone()
        yield db

def contact_file(account): return account/'db_storage/contact/contact.db'

def authorize(account,phrase):
    account=Path(account).resolve()
    if not re.fullmatch('[0-9a-fA-F]{64}',phrase): raise ValueError('需要已有的 64 位十六进制数据库口令；不是微信登录密码。')
    with connect(contact_file(account),phrase) as db:
        db.execute('select username from contact limit 1').fetchone()
    for p in shards(account):
        try:
            with connect(p,phrase) as db: db.execute('select user_name from Name2Id limit 1').fetchone()
        except (sql.Error,OSError,ValueError): continue
        vault.save({'account':str(account),'phrase':phrase})
        return
    raise ValueError('未能验证任何消息分片；原授权保持不变。')

def search_contacts(db,keyword,limit):
    result=[]
    for user,alias,remark,nick in db.execute('select username,alias,remark,nick_name from contact'):
        if not user: continue
        if not keyword or any(keyword.casefold() in (s or '').casefold() for s in (user,alias,remark,nick)):
            result.append(dict(username=user,displayName=remark or nick or alias or user,remark=remark or ''))
            if limit and len(result)>=limit: break
    return result

def query(action,q):
    cfg=vault.load(); account=Path(cfg['account']); phrase=cfg['phrase']
    with contextlib.ExitStack() as stack:
        contacts=stack.enter_context(connect(contact_file(account),phrase))
        if action=='contacts': return {'contacts':search_contacts(contacts,q['keyword'],q['limit'])}
        names={u:(r or n or a or u) for u,a,r,n in contacts.execute('SELECT username,alias,remark,nick_name FROM contact')}
        paths=shards(account); opened=[]; labels=[]
        for p in paths:
            try: db=stack.enter_context(connect(p,phrase))
            except (sql.Error,OSError,ValueError): continue
            opened.append(db); labels.append(p.name)
        if not opened: raise ValueError('没有可读取的消息库')
        if action=='sessions':
            needle=q['keyword'].casefold(); hits=[]
            for s in get_sessions(opened)['sessions']:
                u=s['username']; title=names.get(u,u)
                if needle in (u+' '+title+' '+(s.get('summary') or '')).casefold():
                    hits.append(dict(username=u,displayName=title,lastTimestamp=s.get('lastTimestamp')))
            return {'sessions':hits[:30]}
        if action!='messages': raise ValueError('未知操作')
        report=[]
        result=get_messages(opened,q['talker'],q['limit'],q['offset'],names,account.name,
                            shard_names=labels,shard_report=report,from_time=q.get('from'))
        if 'error' in result: raise ValueError('消息查询失败')
        result['messages']=[{**{k: row.get(k) for k in ('localType','createTime','senderUsername','isSend')},
                             'content':str(row.get('content') or '')[:4000]} for row in result['messages']]
        return {**result,'shards':dict(scanned=len(paths),opened=len(opened),failed=len(paths)-len(opened))}

if __name__=='__main__':
    try:
        if not vault.location().is_file(): output=dict(success=False,error='需要先在开始菜单打开「配置微信读取」完成本机授权。')
        else: output=dict(success=True,**query(sys.argv[1],json.loads(sys.stdin.buffer.read())))
    except Exception: output=dict(success=False,error='读取失败：请检查账号数据路径，或重新完成本机授权。')
    print(json.dumps(output,ensure_ascii=True))


