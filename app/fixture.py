import hashlib
import sys
from pathlib import Path
from sqlcipher3 import dbapi2 as sqlite

import os
import backend
root=Path(sys.argv[1]).resolve()
if not root.name.startswith('wechat-reader-demo-') or root != Path(os.environ['LOCALAPPDATA']).resolve() or any(root.iterdir()):
    raise SystemExit('Refusing to create a fixture outside an empty isolated demo directory.')
work = root / "xwechat_files" / "wxid_synthetic" / "db_storage"
group = "fixture_chat@chatroom"
table = "Msg_" + hashlib.md5(group.encode()).hexdigest()
def new_database(name):
    path = work / name
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite.connect(str(path))
    connection.execute("PRAGMA key = 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'")
    return connection

with new_database("contact/contact.db") as con:
    con.execute("CREATE TABLE contact (username TEXT, alias TEXT, remark TEXT, nick_name TEXT)")
    con.execute("INSERT INTO contact VALUES (?, '', '', ?)", (group, "样例群"))
with new_database("message/message_0.db") as con:
    con.execute("CREATE TABLE Name2Id (user_name TEXT, is_session INTEGER)")
    con.execute("INSERT INTO Name2Id VALUES (?, 1)", (group,))
    con.execute(f"CREATE TABLE {table} (local_id INTEGER, server_id INTEGER, local_type INTEGER, real_sender_id INTEGER, create_time INTEGER, message_content TEXT, source TEXT)")
    con.execute(f"INSERT INTO {table} VALUES (1, 2, 1, 1, 1794945600, '样例文本，不是真实微信数据。', '')")

con.close()
backend.authorize(work.parent, '61'*32)

