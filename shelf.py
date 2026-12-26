"""Read KOReader book metadata over USB without executing device scripts."""
import ctypes, json, re, string, time, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from config import DATA

PATH=DATA/'shelf.json'
connected=False

def load():
    return json.loads(PATH.read_text('utf8')) if PATH.is_file() else {'items':[]}

def xml(z,name):
    if z.getinfo(name).file_size>2_000_000:raise ValueError()
    data=z.read(name)
    if b'<!ENTITY' in data.upper():raise ValueError()
    return ET.fromstring(data)

def describe(p):
    info={'title':p.stem,'author':'','lang':''}
    try:
        with zipfile.ZipFile(p) as z:
            opf=xml(z,'META-INF/container.xml').find('.//{*}rootfile').get('full-path')
            meta=xml(z,opf).find('.//{*}metadata')
            for key,tag in [('title','title'),('author','creator'),('lang','language')]:
                val=(meta.findtext('{*}'+tag) or '').strip()
                if val:info[key]=val[:180]
    except (zipfile.BadZipFile,ValueError,RuntimeError,KeyError,ET.ParseError,AttributeError):pass
    return info

def scan(root):
    prev=load()
    old={r['file']:r for r in prev['items']}
    folder=root/'Books'
    items=[]
    history=root/'koreader/history.lua'
    paths=re.findall(r'\["file"\]\s*=\s*"/mnt/us/Books/([^"]+)"',history.read_text('utf8','replace')) if history.is_file() else []
    for p in folder.glob('*.epub'):
        stat=p.stat()
        sig=[stat.st_size,int(stat.st_mtime)]
        row=old.get(p.name,{})
        if row.get('sig')!=sig:row=dict(describe(p),file=p.name,sig=sig)
        meta=p.with_suffix('.sdr')/'metadata.epub.lua'
        match=re.search(r'(?m)^    \["percent_finished"\]\s*=\s*([0-9.eE+-]+)',meta.read_text('utf8','replace')) if meta.is_file() else None
        row['percent']=round(min(1,max(0,float(match[1])))*100) if match else None
        items.append(row)
    items.sort(key=lambda r:(paths.index(r['file']) if r['file'] in paths else len(paths),r['percent'] is None,r['title']))
    if items!=prev['items'] or not PATH.exists():
        tmp=PATH.with_suffix('.part')
        tmp.write_text(json.dumps(dict(items=items,at=int(time.time())),ensure_ascii=False),'utf8')
        tmp.replace(PATH)

def check():
    global connected
    drives=ctypes.windll.kernel32.GetLogicalDrives()
    for i in range(3,26):
        if not drives&(1<<i):continue
        root=Path(string.ascii_uppercase[i]+':/')
        if ctypes.windll.kernel32.GetDriveTypeW(str(root))!=2:continue
        if (root/'koreader/git-rev').is_file() and (root/'Books').is_dir() and (root/'koreader/plugins/bookdrop.koplugin/pair.lua').is_file():
            scan(root)
            connected=True
            return
    connected=False

def watch():
    global connected
    while True:
        try:check()
        except (OSError,ValueError):connected=False
        time.sleep(45)
