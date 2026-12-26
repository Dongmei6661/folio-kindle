"""Local catalogue and bounded, read-only EPUB inspection."""
from pathlib import Path
import csv, gzip, hashlib, io, json, posixpath, re, unicodedata, zipfile
from urllib.parse import unquote, urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
import edition

from config import ROOT, DATA
MAX = 36 * 1024 * 1024
CACHE = DATA / 'library'
CACHE.mkdir(exist_ok=True)
pairs = [line.split() for line in (DATA/'TSCharacters.txt').read_text('utf8').splitlines() if line and not line.startswith('#')] if (DATA/'TSCharacters.txt').is_file() else []
trans = str.maketrans({a[0]:a[1] for a in pairs if len(a)>1 and len(a[0])==1})
def norm(s):
    return re.sub(r'[\W_]+','',unicodedata.normalize('NFKC',s).casefold().translate(trans))

catalog = {}
def work(title):
    return norm(re.split('[:：]',title,1)[0])

def add(key,title,author,lang,url,site):
    catalog[key] = (norm(title),norm(author),dict(id=key,title=title,work=work(title),author=author,lang=lang,url=url,site=site))

if (DATA/'pg_catalog.csv.gz').is_file():
    with gzip.open(DATA/'pg_catalog.csv.gz','rt',encoding='utf-8-sig') as stream:
        for row in csv.DictReader(stream):
            i=row['Text#']
            if row['Type']!='Text' or row['Language'] not in ('en','zh') or not i.isdigit():continue
            title=' '.join(row['Title'].split())
            add('g'+i,title,row['Authors'].split(';')[0],row['Language'],
                f'https://www.gutenberg.org/cache/epub/{i}/pg{i}-images-3.epub',f'https://www.gutenberg.org/ebooks/{i}')
            catalog['g'+i][2]['kind']=edition.kind(title,row['Subjects'])

aliases={'傲慢与偏见':'pride and prejudice','简爱':'jane eyre','小妇人':'little women','了不起的盖茨比':'the great gatsby',
         '呼啸山庄':'wuthering heights','白鲸':'moby dick','双城记':'a tale of two cities','爱丽丝梦游仙境':'alice’s adventures in wonderland',
         '福尔摩斯探案集':'the adventures of sherlock holmes','道林格雷的画像':'the picture of dorian gray','远大前程':'great expectations',
         '罪与罚':'crime and punishment','战争与和平':'war and peace','理智与情感':'sense and sensibility','雾都孤儿':'oliver twist'}
def search(q):
    k=norm(aliases.get(norm(q.strip('《》')),q))
    if not k:return []
    matches=[]
    for title,author,b in catalog.values():
        if k in title or k in author:
            risk=b.get('kind') in ('改编或戏剧','节选或简写','导读或研究')
            rank=(int(risk),0 if title==k else 1 if title.startswith(k) else 2 if k in title else 3,
                  len(title),int(b['id'][1:]))
            matches.append((rank,b))
    matches.sort(key=lambda it:it[0])
    return [{a:v for a,v in b.items() if a!='url'} for _,b in matches[:36]]

def fetch(url,limit=MAX):
    with urlopen(Request(url,headers={'User-Agent':'BookShelfPersonal/1.0'}),timeout=22) as r:
        if not r.url.startswith('https://'):raise ValueError('下载地址异常')
        data=r.read(limit+1)
        if len(data)>limit:raise ValueError('文件超过处理上限')
        return data

def discover(q):
    params=urlencode(dict(title=q,limit=10,fields='key,title,author_name,first_publish_year,edition_count'))
    result=json.loads(fetch('https://openlibrary.org/search.json?'+params,1500000))
    return [dict(title=d['title'],author=' · '.join(d.get('author_name',[])[:2]),
                 site='https://openlibrary.org'+d['key'],year=d.get('first_publish_year'),
                 editions=d.get('edition_count')) for d in result['docs'] if re.fullmatch(r'/works/OL\d+W',d.get('key',''))]

def inspect(data):
    if len(data)>MAX:raise ValueError('EPUB 超过 36 MB')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        entries=z.infolist()
        if len(entries)>5500 or sum(e.file_size for e in entries)>160*1024**2:raise ValueError('解压后过大，暂不传送')
        names=set(z.namelist())
        if len(names)!=len(entries) or any('..' in n.split('/') or n.startswith('/') or '\\' in n for n in names):
            raise ValueError('EPUB 内部路径不规范')
        if 'META-INF/rights.xml' in names or any(e.flag_bits & 1 for e in entries):raise ValueError('此版本受保护，请在授权阅读器内打开')
        if 'META-INF/encryption.xml' in names:
            enc=z.read('META-INF/encryption.xml')
            if any(b'obfuscation' not in algo and b'font' not in algo for algo in re.findall(rb'Algorithm=["\']([^"\']+)',enc)):
                raise ValueError('此版本包含加密资源，请换用可直接阅读的 EPUB')
        if z.read('mimetype').strip()!=b'application/epub+zip' or z.testzip():raise ValueError('文件损坏或不是 EPUB')
        def xml(n):
            raw=z.read(n)
            if len(raw)>6*1024**2 or b'<!ENTITY' in raw.upper():raise ValueError('文档结构异常')
            return ET.fromstring(raw)
        opf=xml('META-INF/container.xml').find('.//{*}rootfile').get('full-path')
        root=xml(opf)
        def field(name):return (root.findtext('.//{*}metadata/{*}'+name) or '').strip()
        def resolve(href):return posixpath.normpath(posixpath.join(posixpath.dirname(opf),unquote(href.split('#')[0])))
        manifest={e.get('id'):resolve(e.get('href','')) for e in root.findall('.//{*}manifest/{*}item')}
        spine=[manifest[e.get('idref')] for e in root.findall('.//{*}spine/{*}itemref') if e.get('linear')!='no']
        if not spine or any(n not in names for n in spine):raise ValueError('正文缺页，未加入队列')
        nav=any(('nav' in e.get('properties','').split() or 'ncx' in e.get('media-type','')) and manifest[e.get('id')] in names for e in root.findall('.//{*}item'))
        cover=any('cover' in n.lower() and n.lower().endswith(('.jpg','.jpeg','.png','.svg','.webp')) for n in names)
        if any(e.get('property')=='rendition:layout' and e.text=='pre-paginated' for e in root.findall('.//{*}meta')):
            raise ValueError('固定版式，不适合当前重排方案')
        text=''
        paragraphs=[]
        for n in spine[:28]:
            if re.search(r'/(notices?|copyright|epub3toc|toc|coverpage)\.', '/'+n, re.I):continue
            page=z.open(n).read(300000)
            if re.search(rb'<(?:\w+:)?script\b',page,re.I):raise ValueError('正文带有脚本，已停止传送')
            plain=re.sub(rb'<(head|style)\b.*?</\1>',b'',page,flags=re.S|re.I)
            front = re.search(rb'Project\s+Gutenberg|Release date:|\*\*\* START OF',plain[:30000],re.I)
            if len(paragraphs)<2 and not (len(spine)>2 and front):
                import html
                for para in re.findall(rb'<p\b[^>]*>(.*?)</p>',plain,re.I|re.S):
                    s=' '.join(html.unescape(re.sub(rb'<[^>]*>',b'',para).decode('utf8','ignore')).split())
                    if len(s)>=42 and not re.search('Gutenberg|copyright|license|www[.]|https?://',s,re.I):
                        paragraphs.append(s[:210]+('…' if len(s)>210 else ''))
                        if len(paragraphs)==2:break
            text+=re.sub(rb'<[^>]+>',b' ',plain).decode('utf8','ignore')
            if len(text)>12000 and paragraphs:break
        cn=len(re.findall('[\u3400-\u9fff]',text))
        en=len(re.findall('[A-Za-z]',text))
        if max(cn,en)<80:raise ValueError('正文太少或为扫描版，暂不发送')
        lang=field('language').lower().split('-')[0].split('_')[0]
        note=''
        if cn>en and lang!='zh':note='疑似中文，语言标签不一致'
        evidence=edition.analyze(z,root,spine,manifest,cover,lang)
        if note:evidence['warnings'].append(note)
        return dict(title=field('title')[:150] or '未命名',author=field('creator')[:100],lang=lang,
                    parts=len(spine),size=round(len(data)/1048576,2),note=note,preview=paragraphs,**evidence,
                    digest=hashlib.sha256(data).hexdigest())

def prepare(key,upload=None):
    if upload is not None:key='u'+hashlib.sha256(upload).hexdigest()
    elif key not in catalog and not re.fullmatch('u[0-9a-f]{64}',key):raise ValueError('请重新选择书目')
    path=CACHE/(key+'.epub')
    if path.exists():data=path.read_bytes()
    elif upload is not None:data=upload
    else:
        if key not in catalog:raise ValueError('本地版本不在缓存，请重新导入')
        url=catalog[key][2]['url']
        try:data=fetch(url)
        except OSError:
            if key[0]!='g':raise
            data=fetch(url.replace('-images-3.epub','-images.epub'))
    try:info=inspect(data)
    except (zipfile.BadZipFile,ET.ParseError,KeyError,AttributeError,RuntimeError,NotImplementedError) as e:
        raise ValueError('无法解析这个 EPUB，请换一个版本') from e
    if not path.exists():
        tmp=path.with_suffix('.part')
        tmp.write_bytes(data)
        tmp.replace(path)
    return dict(id=key,work=work(info['title']),**info)
