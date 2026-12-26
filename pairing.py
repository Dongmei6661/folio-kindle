"""One-use codes and revocable browser logins. Never persist raw credentials."""
import hashlib, json, re, secrets, threading, time
from http.cookies import SimpleCookie
from config import DATA
PATH=DATA/'trusted-browsers.json'
LOCK=threading.Lock()
AGE=180*86400
pending=None

def records():
    rows=json.loads(PATH.read_text('utf8')) if PATH.exists() else []
    return [r for r in rows if r['until']>time.time()]

def save(rows):
    tmp=PATH.with_suffix('.part')
    tmp.write_text(json.dumps(rows),'utf8')
    tmp.replace(PATH)

def issue():
    global pending
    with LOCK:
        code=secrets.token_urlsafe(24)
        pending=(code,time.time()+180)
        return code

def identify(headers,desktop):
    cookies=SimpleCookie()
    cookies.load(headers.get('Cookie',''))
    c=cookies.get('folio')
    if not c or not re.fullmatch('[a-f0-9]{64}',c.value):return
    digest=hashlib.sha256(c.value.encode()).hexdigest()
    with LOCK:
        return next((r for r in records() if r['desktop']==desktop and secrets.compare_digest(r['hash'],digest)),None)

def register(code,desktop,agent,old):
    global pending
    with LOCK:
        if not desktop:
            if not pending or time.time()>pending[1] or not isinstance(code,str) or not secrets.compare_digest(pending[0].encode(),code.encode()):
                raise ValueError('二维码已使用或过期，请在电脑重新生成')
            pending=None
        name=next((n for n in ['iPhone','iPad','Android','Windows','Macintosh'] if n in agent),'Browser')
        token=secrets.token_hex(32)
        row=dict(id=secrets.token_hex(8),name=name,desktop=desktop,until=int(time.time())+AGE,
                 hash=hashlib.sha256(token.encode()).hexdigest())
        rows=[r for r in records() if not old or r['id']!=old['id']]
        save(rows+[row])
        return 'folio='+token+'; Path=/; HttpOnly; SameSite=Strict; Max-Age='+str(AGE)

def phones():
    with LOCK:
        return [{k:r[k] for k in ('id','name','until')} for r in records() if not r['desktop']]

def revoke(key):
    with LOCK:save([r for r in records() if r['id']!=key])
