"""Append signed, newly captured KOReader highlights to the user's daily notes."""
import datetime as dt
import json, hmac, re, os, threading, string, hashlib
from pathlib import Path

from config import DAILY
LOCK=threading.Lock()
last_import=None
def safe(s):
    return re.sub(r'([\\\[\]<>*_' + '\x60' + r'!#|~^$])',r'\\\1',' '.join(str(s or '').split()))
def accept(blob,key,via='Wi-Fi'):
    global last_import
    mac,_,body=blob.partition(b'\n')
    if not hmac.compare_digest(mac,hmac.digest(key.encode(),b'daily:'+body,'sha256').hex().encode()):
        raise ValueError('invalid signature')
    a=json.loads(body)
    if not re.fullmatch('[0-9a-f]{64}',a['id']) or not a['text'].strip():raise ValueError('invalid record')
    when=dt.datetime.strptime(a['created'],'%Y-%m-%d %H:%M:%S')
    day=when.date().isoformat()
    marker='^kindle-'+a['id'][:24]
    details=' · '.join(safe(a.get(k)) for k in ('author','chapter') if a.get(k))
    if a.get('page'):details+=(' · ' if details else '')+'第 '+safe(a['page'])+' 页'
    quote='\n'.join('> '+safe(line) for line in a['text'].strip().splitlines())
    section=f"### {when:%H:%M}　《{safe(a['title'])}》\n\n"
    if details:section+=details+'\n\n'
    section+=quote+'\n\n'+marker+'\n'
    note=a.get('note','').strip()
    if note:
        note_id=hashlib.sha256((marker+note).encode()).hexdigest()[:24]
        block=f"我的批注 · [[{day}#{marker}|原文]]　{safe(note)}\n\n^folio-note-{note_id}\n"
    with LOCK:
        file=DAILY/(day+'.md')
        if not DAILY.is_dir() or file.is_symlink():raise OSError('vault not found')
        old=file.read_text('utf-8-sig') if file.exists() else ''
        if marker in old:section=''
        if note and '^folio-note-'+note_id not in old:section+='\n'+block
        if not section:return False
        append(file,old,'## Kindle 划线',section)
        last_import=dict(day=day,via=via,at=dt.datetime.now().strftime('%m/%d %H:%M'))
    return True

def append(file,old,header,section):
    prefix='' if old else '# '+file.stem+'\n'
    headings=re.findall(r'^#{1,2} .+$',old,re.M)
    if not headings or headings[-1].strip()!=header:prefix+='\n'+header+'\n'
    with file.open('a',encoding='utf8',newline='\n') as out:
        out.write(('\n\n' if old else '')+prefix+'\n'+section)
        out.flush()
        os.fsync(out.fileno())

def reflect(text,day):
    now=dt.datetime.now()
    if day!=now.date().isoformat():raise ValueError('日期已变，请核对后重新提交')
    if not isinstance(text,str) or not 1<=len(text.strip())<=3000 or '\0' in text:raise ValueError('请填写 1 至 3000 字的感想')
    text='\n'.join(safe(line) for line in text.strip().splitlines())
    marker='^folio-thought-'+hashlib.sha256((day+text).encode()).hexdigest()[:24]
    file=DAILY/(day+'.md')
    with LOCK:
        if not DAILY.is_dir() or file.is_symlink():raise ValueError('电脑端笔记库不可用，内容尚未写入')
        old=file.read_text('utf-8-sig') if file.exists() else ''
        if marker not in old:
            append(file,old,'## 阅读感想',f"### {now:%H:%M}　页间\n\n{text}\n\n{marker}\n")
        return {'day':day,'duplicate':marker in old}

def usb_once(key,reported):
    import ctypes
    drives=ctypes.windll.kernel32.GetLogicalDrives()
    for i in range(3,26):
        if not drives&(1<<i):continue
        root=string.ascii_uppercase[i]+':/'
        if ctypes.windll.kernel32.GetDriveTypeW(root)!=2:continue
        folder=Path(root)/'koreader/settings/onepage-outbox'
        if not folder.is_dir():continue
        for file in folder.glob('*.json'):
            if file.name in reported or file.stat().st_size>524288:continue
            try:
                accept(file.read_bytes(),key,'USB')
                reported.add(file.name)
            except (ValueError,OSError,KeyError):pass

def watch(key):
    import time
    seen=set()
    while True:
        try:usb_once(key,seen)
        except OSError:pass
        time.sleep(25)
