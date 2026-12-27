"""Local reading presets and a narrowly scoped KOReader patch installer."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import string
import tempfile
import threading
import time

from config import ROOT, DATA

ROUTES = {'/reading', '/reading/save', '/reading/delete', '/reading/apply', '/reading/restore'}
LOCK = threading.Lock()
TEMPLATES = ROOT/'extras'/'patches'
TYPE, USB, START, END = '2-reading-type.lua', '2-folio-usb.lua', '1-folio-resume.lua', '9-folio-resume.lua'
FILES = (TYPE, START, END, USB)
FONTS = {
    'zh':['LXGW Neo ZhiSong Plus', 'Noto Serif CJK SC', 'Noto Sans CJK SC',
          'Source Han Serif SC', 'LXGW WenKai', 'Droid Sans Fallback', ''],
    'en':['Bookerly', 'Noto Serif', 'Noto Sans', 'FreeSerif', 'Literata', 'EB Garamond', ''],
}
DEFAULTS = {
    'zh':dict(font=FONTS['zh'][0], size=24, line=1.75, gap=0.65, gamma=1.7,
              tracking=0.02, indent=2, rule=0.8, align='justify', word=95),
    'en':dict(font=FONTS['en'][0], size=23, line=1.62, gap=0.65, gamma=1.25,
              tracking=0.01, indent=1.2, rule=1.1, align='left', word=110)
}
# KOReader uses zero-based indices into CRengine's gamma table.
GAMMA = {1:15,1.1:18,1.2:20,1.25:21,1.3:22,1.35:23,1.4:24,1.45:25,1.5:26,
         1.6:27,1.7:28,1.8:29,1.9:30,2:31,2.1:32}
RANGES = dict(size=(16,36), line=(1.2,2.2), gap=(0,1.5), tracking=(0,.1),
              indent=(0,3), rule=(.3,2), word=(80,140), gamma=(1,2.1))


def profile(params):
    if not isinstance(params,dict):
        raise ValueError('无法读取排版参数')
    pair = {}
    for lang in DEFAULTS:
        s = params.get(lang)
        if not isinstance(s,dict) or s.get('font') not in FONTS[lang] or s.get('align') not in ('left','justify'):
            raise ValueError('请检查字体和对齐方式')
        row = dict(font=s['font'], align=s['align'])
        for key,(low,high) in RANGES.items():
            v = s.get(key)
            if type(v) not in (int,float) or not low <= v <= high or (key in ('size','word') and int(v)!=v):
                raise ValueError('排版参数超出范围，请重新选择')
            row[key] = int(v) if key in ('size','word') else round(float(v),3)
        if row['gamma'] not in GAMMA:
            raise ValueError('请选择可用的墨色档位')
        pair[lang] = row
    return pair


def render(pair):
    """Generate Lua only from validated numbers and fixed menu choices."""
    pair = profile(pair)
    source = (TEMPLATES/TYPE).read_text('utf8')
    before,rest = source.split('-- FOLIO_STYLES_BEGIN')
    _,after = rest.split('-- FOLIO_STYLES_END')
    rows = ['local styles = {']
    for lang,s in pair.items():
        rev = hashlib.sha256(json.dumps(s,sort_keys=True).encode()).hexdigest()[:16]
        rows.append(f'    {lang} = {{ face = "{s["font"]}", size = {s["size"]}, '
                    f'height = "{round(s["line"]*100/1.2)}%", gap = "{s["gap"]:g}", '
                    f'gamma = {GAMMA[s["gamma"]]}, tracking = "{s["tracking"]:g}", '
                    f'rule = "{s["rule"]:g}", indent = "{s["indent"]:g}", '
                    f'align = "{s["align"]}", words = {s["word"]}, revision = "{rev}" }},')
    rows.append('}')
    meta = '-- Folio reading 1 ' + json.dumps(pair,separators=(',',':'))
    return (meta+'\n'+before+'\n'.join(rows)+after).encode('utf8')


def plain(path):
    # Never follow a link from removable media, including Windows junctions.
    if path.is_symlink() or path.is_junction() or (path.exists() and
        getattr(path.lstat(),'st_file_attributes',0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError('设备路径包含链接，请检查后重试')
    return path


def snapshot(folder):
    plain(folder)
    files = {}
    for name in FILES:
        p = plain(folder/name)
        if p.exists():
            if not p.is_file() or p.stat().st_size > 65536:
                raise ValueError('发现同名文件冲突，已停止写入')
            files[name] = p.read_bytes()
    return files


def fingerprint(key, files):
    h = hashlib.sha256(key.encode())
    for name in FILES:
        if name in files:
            h.update(name.encode()+hashlib.sha256(files[name]).digest())
    return h.hexdigest()


def volumes():
    if os.name != 'nt':
        return
    kernel = ctypes.windll.kernel32
    drives = kernel.GetLogicalDrives()
    for i in range(3,26):
        if not drives & (1<<i):
            continue
        root = Path(string.ascii_uppercase[i]+':/')
        if kernel.GetDriveTypeW(str(root)) != 2:
            continue
        k = plain(root/'koreader')
        if not (plain(k/'git-rev').is_file() and plain(k/'koreader.sh').is_file()
                and plain(k/'reader.lua').is_file() and plain(root/'documents').is_dir()):
            continue
        label = ctypes.create_unicode_buffer(261)
        serial = ctypes.c_uint32()
        if not kernel.GetVolumeInformationW(str(root),label,len(label),ctypes.byref(serial),None,None,None,0):
            continue
        if label.value.lower()!='kindle' and not plain(plain(root/'system')/'version.txt').is_file():
            continue
        key = hashlib.sha256(str(serial.value).encode()).hexdigest()[:20]
        yield k,key


def model(k):
    log = plain(k/'crash.log')
    if log.is_file():
        with log.open('rb') as f:
            f.seek(max(0,log.stat().st_size-524288))
            matches = re.findall(rb'initializing for device (Kindle[A-Za-z0-9]+)\b',f.read())
        if matches:
            return matches[-1].decode()
    return 'Kindle'


def font_files(k):
    result = {}
    names = {name.lower().replace(' ',''):name for names in FONTS.values() for name in names if name}
    for directory in (k/'fonts',k.parent/'fonts'):
        if not plain(directory).is_dir():
            continue
        for folder,dirs,files in directory.walk():
            dirs[:] = [d for d in dirs if plain(folder/d).is_dir()]
            for filename in files:
                f = folder/filename
                if f.suffix.lower() not in ('.ttf','.otf','.ttc'):
                    continue
                stem = re.sub('[^a-z0-9]','',f.stem.lower()).removesuffix('regular')
                if stem in names and plain(f).is_file():
                    result.setdefault(names[stem], f)
    return result


def preview_font(name):
    # Browser requests supply only a family name, never a filename or path.
    if not any(name in choices and name for choices in FONTS.values()):
        return
    found = list(volumes())
    if len(found)==1:
        f = font_files(found[0][0]).get(name)
        if f and f.stat().st_size <= 32*1024*1024:
            with f.open('rb') as stream:
                head = stream.read(4)
                if head in (b'\0\1\0\0',b'OTTO',b'ttcf'):
                    return head+stream.read(32*1024*1024)


def current(files):
    if not files:
        return None
    # Never evaluate Lua from a device, including our own earlier versions.
    known = {USB:(b'function Device:usbPlugIn',b'KindlePaperWhite5',b'/sys/class/udc',b'ui/widget/confirmbox'),
             START:(b'/tmp/folio-koreader-return',), END:(b'folio.usb.return',)}
    if any(n in files and not all(h in files[n] for h in hints) for n,hints in known.items()):
        raise ValueError('设备上有同名的其他 USB 补丁，已保护原文件。请先手动备份并移开冲突文件。')
    data = files.get(TYPE,b'')
    pair = DEFAULTS
    if data.startswith(b'-- Folio reading 1 '):
        pair = profile(json.loads(data.split(b'\n',1)[0][len(b'-- Folio reading 1 '):]))
    elif data and not (b'reading_type_v1' in data and b'ReaderFont:onPreRenderDocument' in data):
        raise ValueError('设备上有同名的其他排版补丁，已停止写入。请先手动备份并移开冲突文件。')
    return dict(pair,usbAuto=USB in files,resume=all(n in files for n in (USB,START,END)))


def inspect():
    found = list(volumes())
    if len(found)!=1:
        raise ValueError('请只连接一台 Kindle' if found else '请通过 USB 连接安装 KOReader 的 Kindle，等待 Windows 显示盘符。')
    k,key = found[0]
    files = snapshot(k/'patches')
    ident = fingerprint(key,files)
    kind = model(k)
    history = DATA/'reading-backups'/key
    undo = history/'last.json'
    info = dict(id=ident,model=kind,drive=k.drive,fonts=list(font_files(k)),current=current(files),
                usbSupported=kind=='KindlePaperWhite5',
                canRestore=undo.is_file() and json.loads(undo.read_text('utf8'))['after']==ident)
    return k,history,files,info


def write_json(path, obj):
    tmp = path.with_suffix('.part')
    tmp.write_text(json.dumps(obj,ensure_ascii=False),'utf8')
    tmp.replace(path)


def replace(folder, files):
    """Replace only reserved names, with same-volume staging and read-back."""
    plain(folder).mkdir(exist_ok=True)
    for name,data in files.items():
        path = plain(folder/name)
        if path.is_file() and path.read_bytes()==data:
            continue
        stream = tempfile.NamedTemporaryFile(dir=folder,suffix='.folio-part',delete=False)
        tmp = Path(stream.name)
        try:
            with stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            if tmp.read_bytes()!=data:
                raise OSError('USB write verification failed')
            tmp.replace(path)
        except OSError:
            tmp.unlink(missing_ok=True)
            raise
    for name in FILES:
        if name not in files:
            plain(folder/name).unlink(missing_ok=True)
    if snapshot(folder)!=files:
        raise OSError('USB verification failed')


def apply(params, restore):
    k,history,old,device = inspect()
    if params.get('id')!=device['id']:
        raise ValueError('设备或补丁已变化，请刷新后重新确认')
    if restore:
        if not device['canRestore']:
            raise ValueError('没有匹配当前设备的备份')
        meta = json.loads((history/'last.json').read_text('utf8'))
        if not re.fullmatch(r'[0-9]+',meta['folder']):
            raise ValueError('备份记录无效')
        new = snapshot(history/meta['folder'])
        if fingerprint(history.name,new)!=meta['before']:
            raise ValueError('备份不完整，未恢复')
    else:
        auto,resume = params.get('usbAuto'),params.get('resume')
        if type(auto)!=bool or type(resume)!=bool or (resume and not auto):
            raise ValueError('请先启用 USB 自动连接')
        if not device['usbSupported'] and (auto or any(n in old for n in (START,END,USB))):
            raise ValueError('未确认是 Paperwhite 5，未改动已有补丁。请先运行一次 KOReader 后再检测。')
        new = {TYPE:render(params)}
        if auto:new[USB]=(TEMPLATES/USB).read_bytes()
        if resume:
            for name in (START,END):
                new[name]=(TEMPLATES/name).read_bytes()
    if old==new:
        return
    backup = history/str(time.time_ns())
    backup.mkdir(parents=True)
    for name,data in old.items():
        (backup/name).write_bytes(data)
    if snapshot(backup)!=old:
        raise ValueError('备份未通过校验，未写入设备')
    if list(volumes())!=[(k,history.name)] or snapshot(k/'patches')!=old:
        raise ValueError('写入前设备已变化，请重新连接')
    try:
        replace(k/'patches',new)
    except OSError as exc:
        if list(volumes())==[(k,history.name)]:
            try:
                replace(k/'patches',old)
            except OSError:
                pass
        raise ValueError('写入未完成，请检查连接。原补丁备份在 '+str(backup)) from exc
    write_json(history/'last.json',dict(before=device['id'],after=fingerprint(history.name,new),folder=backup.name))


def handle(route, params):
    with LOCK:
        path = DATA/'reading-favorites.json'
        favorites = json.loads(path.read_text('utf8')) if path.is_file() else []
        if route in ('/reading/save','/reading/delete'):
            name = params.get('name')
            if not isinstance(name,str) or not 1<=len(name.strip())<=36:
                raise ValueError('请填写 1 至 36 字的模板名')
            name = name.strip()
            favorites = [item for item in favorites if item['name']!=name]
            if route=='/reading/save':
                favorites.insert(0,dict(name=name,**profile(params)))
            write_json(path,favorites)
        elif route in ('/reading/apply','/reading/restore'):
            apply(params,route=='/reading/restore')
        result = dict(defaults=DEFAULTS,favorites=favorites,fonts=FONTS,device=None,message='')
        try:
            result['device']=inspect()[-1]
        except ValueError as exc:
            result['message']=str(exc)
        except OSError:
            result['message']='暂时无法读取 Kindle，请重新连接。'
        return result
