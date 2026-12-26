"""Local EPUB inbox. Only read regular files directly inside the user's folder."""
from pathlib import Path
import hashlib, json, re, stat, time
import books, shelf

FOLDER=books.DATA/'Inbox'
FOLDER.mkdir(exist_ok=True)
STATE=books.DATA/'inbox.json'
error=''
waiting=0

def records():
    return json.loads(STATE.read_text('utf8')) if STATE.exists() else []

def signature(p):
    s=p.lstat()
    if not stat.S_ISREG(s.st_mode) or getattr(s,'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT:return None
    return [s.st_size,s.st_mtime_ns,s.st_ctime_ns]

def hold(info):
    reasons=[]
    if info['score']<90:reasons.append('文件评分低于 90')
    if not info['work'] or info['title']=='未命名' or not info['author']:reasons.append('缺少书名或作者')
    if info['kind'] in ('改编或戏剧','导读或研究','节选或简写'):reasons.append(info['kind'])
    if not info['toc'] or info['broken'] or info['sparse']:reasons.append('目录缺失、失效或分章不足')
    if not info['samples']:reasons.append('无法抽取正文')
    if info['lang'] not in ('zh','en') or info['note']:reasons.append('请核对语言')
    reasons.extend(w for w in info['warnings'] if re.search('乱码|重复|XML|空白正文|资源缺失|跳转异常|短段密集',w))
    return reasons

def scan(previous,prepare,commit):
    global waiting
    if not FOLDER.is_dir() or FOLDER.is_junction() or FOLDER.is_symlink():
        raise OSError('Inbox unavailable')
    known={r['name']:r['sig'] for r in records()}
    fresh={}
    for p in FOLDER.iterdir():
        if p.suffix.lower()!='.epub' or p.name.startswith(('.','~')):continue
        sig=signature(p)
        if sig and known.get(p.name)!=sig:fresh[p.name]=sig
    waiting=len(fresh)
    if not fresh or fresh!=previous:return fresh
    # Wait for the whole batch to settle, then compare same-title editions together.
    batch=[]
    for name,sig in fresh.items():
        p=FOLDER/name
        row=dict(name=name,sig=sig,key=hashlib.sha256(json.dumps([name,sig]).encode()).hexdigest())
        try:
            if sig[0]>books.MAX:raise ValueError('EPUB 超过 36 MB')
            if signature(p)!=sig:return {}
            with p.open('rb') as f:data=f.read(books.MAX+1)
            if len(data)!=sig[0] or signature(p)!=sig:return {}
            info=prepare(data)
            row['_book']=info
            row.update({k:info[k] for k in ('title','author','id','digest','work','score','lang','targets','translator','publisher')})
            row['reasons']=hold(info)
        except PermissionError:
            return fresh
        except ValueError as e:
            row.update(status='error',reasons=[str(e)[:140]])
        except (KeyError,IndexError,TypeError,RecursionError,OverflowError):
            row.update(status='error',reasons=['EPUB 结构异常，请更换文件'])
        batch.append(row)
    if batch:commit(batch)
    waiting=len(fresh)-len(batch)
    return {}

def classify(batch,old,queue):
    shelf_titles={books.work(b['title']) for b in shelf.load()['items']}
    previous={r['work'] for r in old if 'work' in r and r['status']!='ignored'}
    queued_titles={books.work(b['title']) for b in queue}
    seen={r['digest'] for r in old+queue if 'digest' in r}
    works={}
    for r in batch:
        if 'digest' in r:works.setdefault(r['work'],set()).add(r['digest'])
    for r in batch:
        if 'digest' not in r:continue
        if r['digest'] in seen:
            r.update(status='duplicate',reasons=['与已处理或已排队文件完全相同，未重复发送'])
            continue
        seen.add(r['digest'])
        title=r['work']
        if title in shelf_titles:r['reasons'].append('Kindle 书架已有同名书')
        if title in queued_titles:r['reasons'].append('传书记录中已有同名书')
        elif title in previous:r['reasons'].append('收件箱曾收到同名书')
        if len(works[title])>1:r['reasons'].append('同批收到多个同名版本，请对比后选择')
        r['status']='review' if r['reasons'] else 'queued'

def listing(queue):
    sent={r['digest']:r['sent'] for r in queue}
    rows=records()[::-1]
    for r in rows:
        if r['status'] not in ('queued','review','ignored') or 'digest' not in r:continue
        if r['digest'] in sent:r['status']='delivered' if sent[r['digest']] else 'queued'
        elif r['status']=='queued':r['status']='cancelled'
    return dict(rows=rows,waiting=waiting,error=error)

def watch(prepare,commit):
    global error
    previous={}
    while True:
        try:
            previous=scan(previous,prepare,commit)
            error=''
        except OSError:
            error='暂时无法读取收件箱或写入缓存，请检查目录和磁盘空间。稍后会自动重试。'
        except Exception:
            error='本次检查未完成，请核对收件箱中的文件。稍后会重试。'
        time.sleep(5)
