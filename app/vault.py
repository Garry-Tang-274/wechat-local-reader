"""Current Windows user's DPAPI store; no network, no global WeFlow credentials."""
import ctypes as c
from ctypes import wintypes as w
import json, os, tempfile
from pathlib import Path

class Blob(c.Structure):
    _fields_ = [('size',w.DWORD),('data',c.POINTER(c.c_ubyte))]

def transform(data, protect):
    buf=(c.c_ubyte*len(data)).from_buffer_copy(data)
    src=Blob(len(data),buf); dest=Blob()
    lib=c.WinDLL('crypt32',use_last_error=True)
    fn=lib.CryptProtectData if protect else lib.CryptUnprotectData
    fn.argtypes=[c.POINTER(Blob),c.c_void_p,c.POINTER(Blob),c.c_void_p,c.c_void_p,w.DWORD,c.POINTER(Blob)]
    if not fn(c.byref(src),None,None,None,None,1,c.byref(dest)):
        raise OSError("Windows DPAPI 无法处理授权，请使用原 Windows 用户重新授权。")
    try: return c.string_at(dest.data,dest.size)
    finally:
        free=c.windll.kernel32.LocalFree
        free.argtypes=[c.c_void_p];free.restype=c.c_void_p
        free(dest.data)

def location():
    return Path(os.environ['LOCALAPPDATA'])/'WeChatLocalReader'/'state'/'access.bin'

def save(value):
    encrypted=transform(json.dumps(value,ensure_ascii=False).encode(),True)
    path=location();path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name);f.write(encrypted)
    try: os.replace(tmp,path)
    finally: tmp.unlink(missing_ok=True)

def load():
    return json.loads(transform(location().read_bytes(),False))

