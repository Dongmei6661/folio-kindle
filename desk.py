"""Local desk. Only signed receiver requests and paired browser sessions may read data."""
import sys, socket, ipaddress, hmac, secrets, json, os, threading, time, re, webbrowser, io
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
import books, daily_sync, pairing, shelf, inbox, reading
from books import CACHE
from config import ROOT, DATA, PORT, load_pair
import segno

LOCK=threading.Lock()
WORK=threading.Lock()
SESSION=secrets.token_hex(24)
STATE=DATA/'queue.json'
KEY=''
LAST=0
def write(path,obj):
    tmp=path.with_suffix('.part')
    tmp.write_text(json.dumps(obj,ensure_ascii=False),'utf8')
    tmp.replace(path)
def readq():
    return json.loads(STATE.read_text('utf8')) if STATE.exists() else []
def sign(data):
    return hmac.digest(KEY.encode(),data,'sha256').hex()
def queue_row(info):
    return dict({k:v for k,v in info.items() if k not in ('preview','samples','details','warnings')},sent=False)
def submit(key,data,send):
    with WORK:
        info=books.prepare(key,data)
    if not send:return info
    with LOCK:
        queue=readq()
        old=next((row for row in queue if row['digest']==info['digest']),None)
        if old:return dict(old,duplicate=True)
        row=queue_row(info)
        write(STATE,queue+[row])
        return row

def prepare_inbox(data):
    return submit('',data,False)

def commit_inbox(batch):
    with LOCK:
        queue=readq()
        old=inbox.records()
        inbox.classify(batch,old,queue)
        additions=[]
        for r in batch:
            info=r.pop('_book',None)
            if r['status']=='queued':additions.append(queue_row(info))
        if additions:write(STATE,queue+additions)
        write(inbox.STATE,old+batch)

class Server(ThreadingHTTPServer):
    allow_reuse_address=False
    daemon_threads=True

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def setup(self):
        super().setup()
        self.connection.settimeout(40)
    def reply(self,data,status=200,mime=None,nonce=None,cookie=None):
        if not mime:
            data=json.dumps(data,ensure_ascii=False).encode()
            mime='application/json'
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        if cookie:self.send_header('Set-Cookie',cookie)
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        if nonce:self.send_header('X-Signature',sign(nonce.encode()+b':'+data))
        self.end_headers()
        self.wfile.write(data)
    def receiver(self,path):
        global LAST
        stamp=self.headers.get('X-Nonce','')
        if not KEY or not re.fullmatch('[0-9a-f]{32}',stamp) or not hmac.compare_digest(
              sign((stamp+':'+path).encode()), self.headers.get('X-Signature','')):
            return self.reply({},403)
        if path=='/highlight':
            try:
                n=int(self.headers.get('Content-Length','0'))
                if n<1 or n>524288:raise ValueError()
                daily_sync.accept(self.rfile.read(n),KEY)
            except (OSError,ValueError,KeyError,TypeError):
                return self.reply({},409)
            return self.reply({'ok':True},nonce=stamp)
        with LOCK:
            LAST=time.time()
            q=readq()
            row=next((r for r in q if not r['sent']),None)
            if path=='/next':
                payload={k:row[k] for k in ('digest','title')} if row else {}
            elif row and path=='/epub/'+row['digest']:
                payload=(CACHE/(row['id']+'.epub')).read_bytes()
            elif row and path=='/ack/'+row['digest']:
                row['sent']=True
                write(STATE,q)
                payload={'ok':True}
            else:return self.reply({},409)
        self.reply(payload,mime='application/epub+zip' if isinstance(payload,bytes) else None,nonce=stamp)
    def do_GET(self):
        static={'/sw.js':'text/javascript','/manifest.webmanifest':'application/manifest+json',
                '/reading.js':'text/javascript; charset=utf-8','/reading.css':'text/css; charset=utf-8',
                '/app.js':'text/javascript','/icon-192.png':'image/png','/icon-512.png':'image/png','/icon-180.png':'image/png'}
        if self.path in static:return self.reply((ROOT/self.path[1:]).read_bytes(),mime=static[self.path])
        if self.path=='/':return self.reply((ROOT/'index.html').read_bytes(),mime='text/html; charset=utf-8')
        if self.path=='/review.js':return self.reply((ROOT/'review.js').read_bytes(),mime='text/javascript; charset=utf-8')
        if self.path=='/folio.css':return self.reply((ROOT/'folio.css').read_bytes(),mime='text/css; charset=utf-8')
        self.reply({},404)
    def do_POST(self):
        host=self.headers.get('Host','')
        if host!=f'{self.server.server_address[0]}:{self.server.server_port}':return self.reply({},403)
        path=self.path
        if path in ('/next','/highlight') or path.startswith(('/epub/','/ack/')):return self.receiver(path)
        desktop=self.client_address[0]=='127.0.0.1' and self.server.server_address[0]=='127.0.0.1'
        if self.headers.get('Origin') not in (None,'http://'+host):return self.reply({},403)
        launcher=desktop and secrets.compare_digest(self.headers.get('Authorization','').encode(), ('Bearer '+SESSION).encode())
        device=pairing.identify(self.headers,desktop) if self.headers.get('X-Folio')=='1' else None
        if not launcher and not device and not (path=='/pair' and not desktop and self.headers.get('X-Folio')=='1'):
            return self.reply({'error':'请从电脑运行 desk.py 启动页间，或重新扫码配对'},403)
        try:
            size=int(self.headers.get('Content-Length','0'))
            if size<0 or size>(books.MAX if path in ('/upload','/inspect') else 16384 if path=='/reflection' else 2048):raise ValueError('请求过大')
            data=self.rfile.read(size)
            params={} if path in ('/upload','/inspect') else json.loads(data or '{}')
            query=str(params.get('q','')).strip()[:100]
            key=str(params.get('id',''))
            if path=='/pair':
                if desktop and not launcher:return self.reply({},403)
                if desktop and device:return self.reply({'ok':True})
                cookie=pairing.register(params.get('code'),desktop,self.headers.get('User-Agent',''),device)
                return self.reply({'ok':True},cookie=cookie)
            elif path=='/logout':
                if device:pairing.revoke(device['id'])
                return self.reply({},cookie='folio=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0')
            elif path=='/reading/font' and desktop:
                font=reading.preview_font(params.get('font'))
                if not font:return self.reply({},404)
                return self.reply(font,mime='application/octet-stream')
            elif path in reading.ROUTES and desktop:
                out=reading.handle(path,params)
            elif path=='/devices' and desktop:out=pairing.phones()
            elif path=='/revoke' and desktop:
                pairing.revoke(key)
                out=pairing.phones()
            elif path=='/shelf':
                out=shelf.load()
                out['usb']=shelf.connected
            elif path=='/inbox':
                with LOCK:out=inbox.listing(readq())
                if desktop:out['folder']=str(inbox.FOLDER)
            elif path=='/inbox/open' and desktop:
                if not inbox.FOLDER.is_dir() or inbox.FOLDER.is_junction() or inbox.FOLDER.is_symlink():
                    raise ValueError('请检查页间收件箱文件夹')
                os.startfile(str(inbox.FOLDER))
                out={}
            elif path=='/inbox/ignore':
                with LOCK:
                    rows=inbox.records()
                    row=next((r for r in rows if r['key']==key),None)
                    if not row or row['status'] not in ('review','error') or any(
                        b['digest']==row.get('digest') for b in readq()):raise ValueError('状态已改变，请刷新收件箱')
                    row['status']='ignored'
                    write(inbox.STATE,rows)
                    out={}
            elif path=='/status':
                with LOCK:
                    out={'online':time.time()-LAST<125,'queue':readq()[-60:][::-1],'count':len(books.catalog),
                        'desktop':desktop,'wifi':self.server.lan,'usb':shelf.connected,
                        'installed':getattr(sys,'frozen',False)}
            elif path=='/settings' and desktop and getattr(sys,'frozen',False):
                import subprocess
                subprocess.Popen([sys.executable,'--settings'])
                out={}
            elif path=='/qr' and desktop and self.server.lan:
                buf=io.BytesIO()
                segno.make('http://'+self.server.lan+':'+str(PORT)+'/#pair='+pairing.issue(),micro=False).save(buf,kind='svg',scale=6)
                return self.reply(buf.getvalue(),mime='image/svg+xml')
            elif path=='/search':out=books.search(query)
            elif path in ('/font-zh','/font-en'):
                name='LXGWNeoZhiSongPlus.ttf' if path=='/font-zh' else 'Bookerly-Regular.ttf'
                font=DATA/'fonts'/name
                if not font.is_file():return self.reply({},404)
                return self.reply(font.read_bytes(),mime='font/ttf')
            elif path=='/reflection':
                out=daily_sync.reflect(params.get('text'),params.get('day'))
            elif path=='/daily':
                import datetime
                day=datetime.date.today().isoformat()
                file=daily_sync.DAILY/(day+'.md')
                text=file.read_text('utf-8-sig') if file.is_file() else ''
                out={'day':day,'total':len(re.findall(r'(?m)^\^kindle-[a-f0-9]{24}$',text)),'exists':file.is_file(),
                     'ready':daily_sync.DAILY.is_dir(),'last':daily_sync.last_import}
                if desktop:out['file']=str(file)
            elif path=='/online' and query:out=books.discover(query)
            elif path in ('/check','/send','/upload','/inspect'):
                out=submit(key,data if path in ('/upload','/inspect') else None,path in ('/upload','/send'))
            elif path=='/cancel':
                with LOCK:write(STATE,[r for r in readq() if r['digest']!=key or r['sent']])
                out={}
            elif path=='/stop' and desktop:
                self.reply({})
                threading.Thread(target=self.server.shutdown,daemon=True).start()
                return
            else:return self.reply({},404)
            self.reply(out)
        except (ConnectionResetError,BrokenPipeError):pass
        except ValueError as e:self.reply({'error':str(e)},400)
        except Exception as exc:
            if self.client_address[0]=='127.0.0.1':
                import traceback
                (DATA/'last-error.log').write_text(traceback.format_exc(),'utf8')
            self.reply({'error':'网络或文件读取失败，请换一个版本重试（'+type(exc).__name__+'）'},502)

def run():
    global KEY
    addr,KEY=load_pair()
    desk=Server(('127.0.0.1',PORT),Handler)
    if os.name=='nt' and KEY:
        threading.Thread(target=daily_sync.watch,args=(KEY,),daemon=True).start()
        threading.Thread(target=shelf.watch,daemon=True).start()
    threading.Thread(target=inbox.watch,args=(prepare_inbox,commit_inbox),daemon=True).start()
    desk.lan=''
    def connect_home():
        # Windows login can precede the Wi-Fi connection. Never bind to all interfaces.
        while ipaddress.ip_address(addr).is_private:
            try: wifi=Server((addr,PORT),Handler)
            except OSError:
                time.sleep(15)
                continue
            wifi.lan=desk.lan=addr
            wifi.serve_forever()
            break
    if addr:threading.Thread(target=connect_home,daemon=True).start()
    url=f'http://127.0.0.1:{PORT}/#'+SESSION
    (DATA/'desk.url').write_text('[InternetShortcut]\nURL='+url+'\n',encoding='ascii')
    if '--quiet' not in sys.argv:webbrowser.open(url)
    try:desk.serve_forever()
    finally:
        (DATA/'desk.url').unlink(missing_ok=True)
def launch():
    try:run()
    except OSError:
        if (DATA/'desk.url').exists() and '--quiet' not in sys.argv:
            old=(DATA/'desk.url').read_text('ascii').split('URL=')[-1].strip()
            if not re.fullmatch(r'http://127\.0\.0\.1:'+str(PORT)+r'/#[a-f0-9]{48}',old):raise
            webbrowser.open(old)
        else:raise

if __name__=='__main__':
    launch()
