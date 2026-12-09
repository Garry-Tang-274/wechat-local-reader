# Adapted from weflow-cli 1.21.17 scripts/nt_decrypt.py (MIT; see LICENSE).
import hashlib, html, os, re
from nt_common import table_columns, MESSAGE_ANCHOR_COLUMNS

def msg_tables(conn):
    """Names of the per-conversation Msg_ tables in one shard."""
    try:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'Msg\\_%' ESCAPE '\\'"
        ).fetchall()
    except Exception:
        return set()
    return {row[0] for row in rows}

_PREVIEW_LABELS = {
    3: '[图片]', 34: '[语音]', 43: '[视频]', 47: '[表情]', 48: '[位置]',
    42: '[名片]', 49: '[链接/文件]', 10000: '[系统消息]', 10002: '[系统消息]',
}

def _clean_preview(text, limit=50):
    """预览用：清掉控制字符、压掉换行/连续空白、去掉行首的二进制残渣、截断。

    行首清洗只针对 **ASCII 标点**：群消息的 `source` 有时前面带三四个字节的碎片
    （实测一条广告消息长这样：`(/ }25984981651785937@openim:🔰周黑鸭…`），
    不处理的话列表第一列就是这堆符号。中文标点与 emoji 开头**不动**——
    `？好的`、`😂收到` 都是正常消息。
    """
    if not isinstance(text, str):
        return ''
    cleaned = ''.join(ch for ch in text if ch >= ' ' or ch == '\t')
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    # 空格也要算在"垃圾前缀"里：实测前缀是 `(/ }`，中间那个空格会把
    # 「连续 ASCII 标点」这条匹配打断，于是整段清理失效（2026-10-19 实测）。
    cleaned = re.sub(r'^[\x20-\x2f\x3a-\x40\x5b-\x60\x7b-\x7e]{1,8}(?=[A-Za-z0-9\u4e00-\u9fff])', '', cleaned)
    return cleaned[:limit]

def _looks_broken(text):
    """这段"文本"其实是被当成文本的二进制吗？

    判据只看两样：UTF-8 解码时留下的替换字符、以及不可打印字符的占比。
    实测样本：一条 openim 消息的 `message_content` 解出来是
    `(/ }25984981651785937@openim:` 加一个替换字符 —— 直接显示就是垃圾。
    """
    if not text:
        return False
    # 出现**任何**替换字符就说明原始字节不是合法 UTF-8 —— 正常中文/emoji 不会产生它。
    # 阈值不能是"两个以上"：实测那条 openim 消息只在结尾丢了一个字节，
    # 前面全是可打印的压缩碎片，比例判据根本拦不住。
    if '\ufffd' in text:
        return True
    printable = sum(1 for ch in text if ch.isprintable())
    return printable / max(1, len(text)) < 0.9

def _summarise(row):
    """(last_time, summary) from the newest message row of a conversation."""
    last_time = row[0] or 0
    msg_type = row[3] or 0
    source_text = row[1]
    content_text = row[2]

    if msg_type == 1:
        # 文本：`message_content` 与 `source` 里**哪个更像人话就用哪个**。
        # 只认 `message_content` 会踩到"这一列其实是二进制"的消息（见 `_looks_broken`）。
        candidates = []
        for value in (content_text, source_text):
            if isinstance(value, bytes):
                value = value.decode('utf-8', errors='ignore')
            if isinstance(value, str) and value.strip():
                candidates.append(value)
        if not candidates:
            return last_time, ""
        best = min(candidates, key=lambda s: s.count('\ufffd') / max(1, len(s)))
        if _looks_broken(best):
            return last_time, '[内容无法显示]'
        return last_time, _clean_preview(best)

    # 非文本：先按类型给标签。**不再从 `source` 里剥标签抠文字** —— 那条路只有在
    # XML 是明文 appmsg 时才成立，而 4.x 上它经常是压缩的，抠出来就是二进制碎片。
    #
    # `local_type` 在 4.x 里是**打包值**：高位放 subtype，低 32 位才是基础类型
    # （实测 `25769803825` = 0x6_00000031，低 8 位 0x31 = 49 = 链接/文件）。
    # 不 mask 的话，一张「链接卡片」会被报成 `[消息类型 25769803825]`。
    raw_type = int(msg_type) if msg_type else 0
    base_type = raw_type & 0xFFFFFFFF
    label = _PREVIEW_LABELS.get(base_type)
    if label:
        return last_time, label

    if isinstance(source_text, str) and source_text.strip():
        clean = re.sub(r'<[^>]+>', '', source_text)
        if clean.strip():
            # 兜底也要过一遍"这其实是二进制吗"：某些消息两列都是压缩数据，
            # 剥掉尖括号后看着像文字，实际是 `(/ }25984...` 这种碎片。
            if _looks_broken(clean):
                return last_time, '[内容无法显示]'
            return last_time, _clean_preview(clean)
    return last_time, ('[消息类型 %d]' % base_type) if base_type else ''

def get_sessions(conns):
    """Get chat sessions, newest message per conversation across every shard."""
    sessions = {}

    # NT format: each chat has its own Msg_<MD5> table
    # The Name2Id table maps usernames to IDs (user_name, is_session)
    for conn in conns:
        c = conn.cursor()
        try:
            c.execute("SELECT user_name FROM Name2Id WHERE is_session = 1 LIMIT 500")
            usernames = [row[0] for row in c.fetchall() if row[0]]
        except Exception:
            continue

        tables = msg_tables(conn)
        for username in usernames:
            entry = sessions.setdefault(username, {"summary": "", "last_time": 0})
            msg_table = f"Msg_{hashlib.md5(username.encode()).hexdigest()}"
            if msg_table not in tables:
                continue
            try:
                c.execute(f'SELECT create_time, source, message_content, local_type FROM "{msg_table}" ORDER BY create_time DESC LIMIT 1')
                row = c.fetchone()
                if row:
                    last_time, summary = _summarise(row)
                    # A conversation spans shards; only the newest speaks for it.
                    if last_time >= entry["last_time"]:
                        entry["last_time"] = last_time
                        entry["summary"] = summary
            except Exception:
                continue

    result = [{
        "username": username,
        "type": 1 if "@chatroom" in username else 0,
        "unreadCount": 0,
        "summary": entry["summary"],
        "sortTimestamp": entry["last_time"],
        "lastTimestamp": entry["last_time"],
        "displayName": username,
    } for username, entry in sessions.items()]

    # Sort by timestamp descending
    result.sort(key=lambda s: s.get("sortTimestamp", 0), reverse=True)
    return {"sessions": result}

def _strip_group_speaker(content, known_ids):
    """Drop the `wxid_...:` prefix group rows carry in their content.

    Only an id the shard's Name2Id actually knows is accepted, so a message
    that merely starts with `note: ...` is left alone.
    """
    match = re.match(r'^([A-Za-z0-9_@.-]{5,64})\s*[:：]\s', str(content or ''))
    if not match or match.group(1) not in known_ids:
        return content
    return content[match.end():]

MESSAGE_COLUMNS = ('local_id', 'server_id', 'local_type', 'real_sender_id',
                   'create_time', 'message_content')

APPMSG_SUBTYPE = 49

NON_TEXT_LABELS = {
    3: '图片', 34: '语音', 42: '名片', 43: '视频', 47: '表情', 48: '位置',
}

APPMSG_LABELS = {
    4: '链接', 5: '链接', 6: '文件', 19: '聊天记录', 33: '小程序', 57: '引用', 63: '直播',
    2000: '转账', 2001: '红包',
}

APPMSG_UNKNOWN_LABEL = '应用消息'

QUOTE_SEP = ' ｜ 引：'

QUOTE_CLIP = 120

ZSTD_MAGIC = bytes([0x28, 0xB5, 0x2F, 0xFD])

def _decode_content(raw):
    """消息内容 → 文本。实现在 `nt_common.decode_content`（各脚本共用一份）。

    保留这个名字是为了不动 `non_text_display` 等既有调用点；行为与公共函数一致：
    str 原样、zstd frame 解压、其它 bytes 按 UTF-8 解码，解不出回空串。
    """
    from nt_common import decode_content
    return decode_content(raw)

def _xml_block(xml, tag):
    """取一个元素的起始标签到它自己的结束标签之间的整段（含标签）。

    只在区块内找 `title`/`des`：整份 payload 里还有 `<emotionpageshared><title>` 这类
    同名标签，在全文里搜会匹配到那个去（自验时真的把一段 XML 当文本吐出来过）。
    """
    text = xml or ''
    match = re.search(r'<%s(?:\s[^>]*)?>.*?</%s>' % (tag, tag), text, re.S)
    return match.group(0) if match else ''

def _xml_text(xml, tag):
    """取一个标签的文本（含 CDATA）。取不到回空串——`<title />` 这种自闭合就是取不到。

    起始标签里**不许出现 `/`**：否则 `<title />` 会被当成开标签，一路吃到后面某个
    `</title>`，把中间整段 XML 当成文本返回（自验时真的吐出来过）。

    实体在这**解掉**：显示形态是给人（和模型）读的，`a&amp;b` 该显示成 `a&b`。
    TS 侧的 `appMsgFormat.tagText` 同样解，两边一致——否则同一条消息 3.x 与 4.x 读起来
    不一样。
    """
    match = re.search(
        r'<%s(?:\s[^>/]*)?>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</%s>' % (tag, tag), xml or '', re.S)
    return html.unescape(match.group(1).strip()) if match else ''

def _clip(text, limit):
    """超长截断并**留下省略号**。

    不标记的截断读起来像一句说完的话——`title[:60]` 此前就是这样，被引原文最长的
    12733 字，切完看着像"这就是全部"。
    """
    if len(text) <= limit:
        return text
    return text[:limit] + '…'

def non_text_display(local_type, raw):
    """非文本消息 → 给下游看的文本。**绝不返回空串**——这是这次修复的全部要点。

    宁可写 `[未识别的消息类型 81604378673]`，也不要让下游看到空字符串：空串在下游与
    "这条消息不存在"无法区分，而它的真实后果是助手回答"我没解析出内容"。
    """
    lt = int(local_type or 0)
    text = _decode_content(raw)

    if lt & 0xFFFFFFFF == APPMSG_SUBTYPE:
        apptype = lt >> 32
        label = APPMSG_LABELS.get(apptype, APPMSG_UNKNOWN_LABEL)
        block = _xml_block(text, 'appmsg')
        title = _xml_text(block, 'title') or _xml_text(block, 'des')
        # 实测 payload 里 `<emotionpageshared>` 这类**嵌套容器**也带 `<title>`，取到的是
        # 它们自己的占位值（`null`）。这种不是标题，按"没有标题"处理。
        if title.lower() in ('null', 'undefined', '0'):
            title = ''
        # 截断：解析万一走偏，也不许把一段 XML 当成标题交给下游。
        title = _clip(title, 60)
        # 引用消息（apptype 57）：`title` 是**回复正文**，被引用的原文在 `refermsg/content`。
        # 实测 37 条真实引用消息，被引原文中位 36 字。此前只留回复，模型看到的是一句
        # "是呀，够得意个"却不知道在回什么——引用不带原文等于没引用。
        if apptype == 57:
            quoted = _xml_text(_xml_block(text, 'refermsg'), 'content')
            if quoted.lower() in ('null', 'undefined', '0'):
                quoted = ''
            quoted = _clip(quoted, QUOTE_CLIP)
            if quoted:
                body = (title + QUOTE_SEP + quoted) if title else quoted
                return '[%s] %s' % (label, body)
        return '[%s] %s' % (label, title) if title else '[%s]' % label

    label = NON_TEXT_LABELS.get(lt)
    if label:
        return '[%s]' % label
    if lt == 10000:                       # 系统消息：撤回、拍一拍、入群提示
        return _xml_text(text, 'content') or '[系统消息]'
    return '[未识别的消息类型 %d]' % lt

def _message_dict(row, sender_id_map, name_map, own_wxid, is_group=False):
    """One message row -> the CLI's message shape.

    `row` is a column-name keyed dict, not a tuple. Positional access assumes
    every column exists; when a WeChat version drops one, the whole shard read
    fails and the conversation looks empty. Reading by name means a missing
    column costs that one field instead.
    """
    local_type = row.get('local_type') or 0
    create_time = row.get('create_time') or 0
    real_sender_id = row.get('real_sender_id') or 0

    # Resolve sender: real_sender_id -> Name2Id -> user_name
    sender_username = sender_id_map.get(real_sender_id, "")

    # Determine if message is from self
    # own_wxid may have _xxxx suffix (from xwechat_files dir), try both
    is_self = bool(own_wxid and (
        sender_username == own_wxid or
        (own_wxid.endswith('_') is False and sender_username.startswith(own_wxid))
    ))
    if not is_self and own_wxid:
        # Strip _xxxx suffix and retry
        parts = own_wxid.rsplit('_', 1)
        if len(parts) == 2 and len(parts[1]) == 4 and parts[1].isalnum():
            is_self = (sender_username == parts[0])

    # Resolve sender display name from contact map
    if is_self:
        sender_display = ""  # Let the CLI show "我"
    else:
        sender_display = name_map.get(sender_username, sender_username) if sender_username else sender_username

    # Parse message_content - TEXT column
    raw_content = row.get('message_content')
    # **普通文本也可能是 zstd 压缩的 BLOB**（issue #12）。这里原来只认 `str`，
    # 于是 `local_type == 1` 的压缩正文被置空、再交给 `non_text_display()`，
    # 最终输出 `[未识别的消息类型 1]` —— 消息还在，正文没了，下游按
    # `parsedContent` 做的关键词 / @所有人 筛选就漏掉这些通知。
    # `_decode_content()` 已经处理三种形态（str / zstd frame / 普通 bytes），复用它即可。
    if local_type == 1:
        content = _decode_content(raw_content)
    else:
        content = raw_content if isinstance(raw_content, str) else ""

    # `content`/`rawContent` stay exactly as stored; only `parsedContent` - the
    # field every consumer reads first - gets the display-ready form.
    #
    # 非文本消息（图片/表情/文件/引用/撤回/红包…）在过去得到的是**空串**：它们的内容是
    # JSON 里不是 str 的 BLOB，上面那行会把它置空。现在它们走 `non_text_display`，
    # 至少拿到 `[图片]`，多数还能带上文件名、被引用的原文或"谁撤回了一条消息"。
    if content:
        display = _strip_group_speaker(content, set(sender_id_map.values())) if is_group else content
    else:
        display = non_text_display(local_type, raw_content)

    return {
        "localId": row.get('local_id') or 0,
        "serverId": str(row.get('server_id') or ''),
        "localType": local_type,
        "createTime": create_time,
        "isSend": 1 if is_self else 0,  # 1 = I sent this
        "senderUsername": sender_username,
        "senderDisplay": sender_display,
        "content": content,
        "rawContent": content,
        # 文本不截断：末尾的 `@所有人` 一类关键词正是下游筛选要用的，截掉等于静默漏消息
        # （issue #12）。非文本仍保留 200 字的展示上限——它们是标签和标题，不是正文。
        "parsedContent": display if local_type == 1 else display[:200],
    }

def get_messages(conns, talker, limit=100, offset=0, name_map=None, own_wxid=None,
                 shard_names=None, shard_report=None, from_time=None, to_time=None):
    """Get messages for a specific talker, merged across every shard.

    Args:
        name_map: optional {wxid: display_name} dict for resolving sender names
        own_wxid: account owner wxid for self-message detection
        shard_names: optional basename per connection, parallel to `conns`
        shard_report: optional list to append one outcome dict per shard to.
            Purely additive: the returned messages are identical with or
            without it, which is asserted by test/nt_decrypt_shards_test.py.
        from_time: optional inclusive lower bound on `create_time` (unix
            seconds), pushed into SQL so a bounded read does not have to fetch
            and discard the whole conversation.
        to_time: optional inclusive upper bound, same units.

    A requested window is only ever honoured or refused, never approximated: a
    shard whose table has no `create_time` is skipped and reported as
    WINDOW_UNAVAILABLE rather than returning out-of-range rows that a caller
    tracking coverage would count as covered. Every in-tree caller that passes
    a window also passes `shard_report`, so that refusal is always visible.
    """
    if name_map is None:
        name_map = {}

    window_requested = from_time is not None or to_time is not None

    msg_table = f"Msg_{hashlib.md5(talker.encode()).hexdigest()}"
    is_group = '@chatroom' in talker

    def record(index, opened, has_table, rows_for_talker, reason, missing=None):
        if shard_report is None:
            return
        name = shard_names[index] if shard_names and index < len(shard_names) else ''
        shard_report.append({
            'name': name,
            'opened': opened,
            'hasTalkerTable': has_table,
            'rowsForTalker': rows_for_talker,
            'reason': reason,
            # Columns this shard does not have. A non-empty list together with
            # a null `reason` means the read succeeded but lost fields, which is
            # a different thing from a failed read and has to stay visible.
            'missingColumns': list(missing or ()),
        })

    # Each shard only needs to yield its newest window: once every shard's rows
    # are merged and re-sorted, nothing older than that can reach this page.
    window = 0 if limit <= 0 else limit + offset
    collected = []
    found = False

    for index, conn in enumerate(conns):
        c = conn.cursor()
        try:
            c.execute("SELECT COUNT(*) FROM sqlite_master WHERE name=?", (msg_table,))
            if c.fetchone()[0] == 0:
                # The shard is readable and simply holds nothing for this
                # conversation - distinct from not being readable at all.
                record(index, True, False, None, None)
                continue
            found = True
            rows_for_talker = c.execute(
                'SELECT COUNT(*) FROM "%s"' % msg_table).fetchone()[0]

            available = table_columns(c, msg_table)
            selected = [col for col in MESSAGE_COLUMNS if col in available]
            missing = [col for col in MESSAGE_COLUMNS if col not in available]
            if not [col for col in MESSAGE_ANCHOR_COLUMNS if col in available]:
                # The row shape no longer matches anything the reader can name.
                record(index, True, True, rows_for_talker, 'SCHEMA_MISMATCH',
                       missing=missing)
                continue
            if window_requested and 'create_time' not in available:
                record(index, True, True, rows_for_talker, 'WINDOW_UNAVAILABLE',
                       missing=missing)
                continue

            order = [col for col in MESSAGE_ANCHOR_COLUMNS
                     if col in available]
            sql = 'SELECT %s FROM "%s"' % (
                ', '.join('"%s"' % col for col in selected), msg_table)
            params = []
            clauses = []
            if from_time is not None:
                clauses.append('"create_time" >= ?')
                params.append(from_time)
            if to_time is not None:
                clauses.append('"create_time" <= ?')
                params.append(to_time)
            if clauses:
                sql += ' WHERE ' + ' AND '.join(clauses)
            sql += ' ORDER BY ' + ', '.join('"%s" DESC' % col for col in order)
            if window:
                sql += ' LIMIT ?'
                params.append(window)
            c.execute(sql, params)
            # Dicts rather than driver rows: the SELECT list varies per shard,
            # so position no longer identifies a column. Built here rather than
            # via row_factory, which every other reader sharing these
            # connections would inherit.
            rows = [dict(zip(selected, values)) for values in c.fetchall()]

            # Sender ids are rowids, so the map has to come from the same
            # shard. Absent, it costs sender names and nothing else, so it is
            # probed rather than left to raise and lose the whole shard.
            has_name_table = c.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE name='Name2Id'").fetchone()[0] > 0
            sender_id_map = {}
            if has_name_table:
                c.execute("SELECT rowid, user_name FROM Name2Id")
                sender_id_map = {rowid: uname for rowid, uname in c.fetchall()}
        except Exception:
            # This shard had the conversation's table but could not be read.
            # Previously this was indistinguishable from "no rows here".
            record(index, True, None, None, 'READ_FAILED')
            continue
        record(index, True, True, rows_for_talker, None, missing=missing)

        for row in rows:
            collected.append(_message_dict(row, sender_id_map, name_map, own_wxid, is_group))

    if not found:
        return {"error": f"未找到会话: {talker}"}

    collected.sort(key=lambda m: (m["createTime"], m["localId"]), reverse=True)
    if limit > 0:
        collected = collected[offset:offset + limit]
    return {"messages": collected}
