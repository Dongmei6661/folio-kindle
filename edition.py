"""EPUB file evidence. No model, executable markup or remote content in the preview."""
import re, posixpath, hashlib
from urllib.parse import unquote, urldefrag
from xml.etree import ElementTree as ET

def kind(title,subjects):
    if re.search(r'改编|戏剧|剧本|adaptations?\b|a play\b|a drama\b|-- drama\b',title+' '+subjects,re.I):return '改编或戏剧'
    if re.search(r'导读|解读|赏析|研究|study guide|the key to|a commentary on',title,re.I):return '导读或研究'
    if re.search(r'节选|节译|缩写|简写|精简版|\babridged\b|selections from',title,re.I):return '节选或简写'
    if re.search(r'小说|-- fiction\b',subjects,re.I):return '小说'
    return '版本待核'

def analyze(z,root,spine,manifest,cover,lang):
    names=set(z.namelist())
    ids,links,notes,images,sections={ },[],[],[],[]
    warnings=[]
    empty=dupe=bad=chars=paras=short=malformed=0
    hashes=set()
    navs=[]
    for item in root.findall('.//{*}manifest/{*}item'):
        path=manifest[item.get('id')]
        if path not in names:continue
        if 'nav' in item.get('properties','').split():navs.insert(0,path)
        elif 'ncx' in item.get('media-type',''):navs.append(path)
        if 'cover-image' in item.get('properties',''):cover=True
    def resolve(path,href):
        name,anchor=urldefrag(href)
        return (posixpath.normpath(posixpath.join(posixpath.dirname(path),unquote(name))) if name else path,unquote(anchor))
    def xml(n):
        if z.getinfo(n).file_size>12*1024**2:raise ValueError('单节文件过大，无法安全分析')
        raw=z.read(n)
        if b'<!ENTITY' in raw.upper() or re.search(rb'<(?:\w+:)?script\b',raw,re.I):raise ValueError('含脚本或实体声明，已停止检查')
        return ET.fromstring(raw)
    def tag(e):return e.tag.rsplit('}',1)[-1]
    def text(e):return ' '.join(''.join(e.itertext()).split())
    for n in navs:
        try:tree=xml(n)
        except ET.ParseError:continue
        toc=next((e for e in tree.iter() if tag(e)=='navMap' or
                  (tag(e)=='nav' and ('toc' in e.get('{http://www.idpf.org/2007/ops}type','').split() or e.get('role')=='doc-toc'))),None)
        if toc is None:continue
        for e in toc.iter():
            href=e.get('href') if tag(e)=='a' else e.get('src') if tag(e)=='content' else ''
            if href:links.append(resolve(n,href))
        if links:break
    for n in dict.fromkeys(spine+navs):
        try:tree=xml(n)
        except ET.ParseError:
            malformed+=1
            continue
        ids[n]={e.get('id') or e.get('name') for e in tree.iter() if e.get('id') or e.get('name')}
        if n not in spine:continue
        body=tree.find('.//{*}body')
        if body is None:continue
        lines=[]
        for e in body.iter():
            t=tag(e)
            if t in ('img','image'):
                src=e.get('src') or e.get('{http://www.w3.org/1999/xlink}href') or e.get('href')
                if src and not src.startswith('data:'):images.append(resolve(n,src)[0])
            if t=='a' and e.get('href') and ('noteref' in e.get('{http://www.idpf.org/2007/ops}type','') or
                    e.get('role')=='doc-noteref' or re.search(r'#(?:fn|note|footnote)',e.get('href'),re.I)):
                notes.append(resolve(n,e.get('href')))
            if t=='p':
                s=text(e)
                if s:lines.append(s)
        full=text(body)
        if not full and not any(tag(e) in ('img','image','svg') for e in body.iter()):empty+=1
        if len(full)>500:
            h=hashlib.sha256(full.encode()).digest()
            if h in hashes:dupe+=1
            hashes.add(h)
        bad+=full.count('\ufffd')+full.count('锟斤拷')
        chars+=len(full)
        paras+=len(lines)
        short+=sum(len(s)<10 for s in lines)
        if re.search(r'(^|/)(?:notices?|copyright|cover|toc|nav|epub3toc|index|credits)\b',n,re.I):continue
        if len(spine)>2 and len(full)<8000 and re.search(r'Release date:|\*\*\* START OF',full[:4000],re.I):continue
        prose=[s for s in lines if len(s)>36 and not re.search(r'公版书|著作权|Project Gutenberg|license|Release date:|www\.|http[s]?://|copyright|PREFACE\. List|^Original publication:|^Credits:|^London: PRINTED|^by .+with a Preface',s,re.I)]
        # Split long chapter files into readable sample windows.
        for i in range(0,len(prose),8):
            sections.append([s[:340]+('…' if len(s)>340 else '') for s in prose[i:i+3]])
    def broken(targets):
        count=0
        for n,a in targets:
            if n not in names:count+=1;continue
            if a and n not in ids:
                try:ids[n]={e.get('id') for e in xml(n).iter()}
                except ET.ParseError:ids[n]=set()
            if a and a not in ids[n]:count+=1
        return count
    missing=broken(links)
    foot=broken(notes)
    pics=sum(n not in names for n in images)
    css=' '.join(z.open(n).read(128000).decode('utf8','ignore') for n in names if n.endswith('.css'))
    fixed=bool(re.search(r'font-(?:size|family)\s*:[^;}]+!important',css,re.I))
    absolute=bool(re.search(r'(?:^|[},])\s*(?:p|body)\s*\{[^}]*font-size\s*:\s*[\d.]+(?:px|pt)',css,re.I))
    if absolute:warnings.append('正文含固定字号，实机字号可能受影响')
    if not links:warnings.append('缺少可解析的导航目录')
    sparse=chars>30000 and 0<len(set(links))<3
    if sparse:warnings.append(f'长篇正文仅有 {len(set(links))} 个不同目录目标，可能缺少分章导航')
    if not cover:warnings.append('未识别到封面标记')
    if missing:warnings.append(f'{missing} 个目录目标未解析')
    if malformed:warnings.append(f'{malformed} 个文件无法按 XML 解析')
    if dupe:warnings.append(f'{dupe} 个重复长章节文件')
    if empty:warnings.append(f'{empty} 个空白正文文件')
    if pics:warnings.append(f'{pics} 处图片资源缺失')
    if foot:warnings.append(f'{foot} 处脚注跳转异常')
    if bad:warnings.append(f'疑似乱码 {bad} 处')
    if fixed:warnings.append('样式表强制指定字体或字号')
    tiny=paras>80 and short/paras>.6
    if tiny:warnings.append('短段密集，可能是诗歌、对话或断行异常')
    if not sections:warnings.append('未抽取到足够的段落，建议核对')
    if lang not in ('zh','en'):warnings.append('语言标记无法匹配中英文预设')
    score=[
      ['正文结构',max(0,25-min(18,dupe*5+empty*2+malformed*5)-(0 if sections else 7)),25],
      ['目录跳转',round((4 if sparse else 20)*(1-missing/len(links))) if links else 0,20],
      ['段落排版',20-5*fixed-5*tiny-8*(paras<3),20],
      ['文字异常',max(0,15-min(15,bad*2)) if chars else 0,15],
      ['阅读适配',10-4*(lang not in ('zh','en'))-2*fixed-3*absolute,10],
      ['插图脚注',max(0,5-2*(pics+foot)),5],
      ['版本信息',int(cover)*2+int(bool(root.findtext('.//{*}title')))+int(bool(root.findtext('.//{*}creator')))+int(bool(lang)),5]]
    preview={}
    if sections:
        for label,index in [('开篇',0),('中段',len(sections)//2),('后段',max(0,len(sections)-2))]:
            if sections[index] not in preview.values():preview[label]=sections[index]
    meta=root.find('.//{*}metadata')
    authors=[];translators=[]
    if meta is not None:
        roles={e.get('refines','').lstrip('#'):text(e) for e in meta if e.get('property')=='role'}
        for e in meta:
            if tag(e) not in ('creator','contributor'):continue
            role=e.get('{http://www.idpf.org/2007/opf}role') or roles.get(e.get('id'))
            if role=='trl':translators.append(text(e))
            elif tag(e)=='creator':authors.append(text(e))
    subjects=' '.join(text(e) for e in root.findall('.//{*}subject'))
    return dict(score=sum(i[1] for i in score),details=score,warnings=warnings,samples=preview,
        cover=cover,toc=bool(links),sparse=sparse,targets=len(links),broken=missing,footnotes=len(notes),images=len(images),
        publisher=(root.findtext('.//{*}publisher') or '')[:80],translator='、'.join(translators)[:100],
        date=(root.findtext('.//{*}date') or '')[:10],kind=kind(root.findtext('.//{*}title') or '',subjects))
