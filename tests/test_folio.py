"""Self-contained tests. Use synthetic documents, never an existing library."""
import hmac
import io
import json
import os
import secrets
import tempfile
import threading
import unittest
import zipfile
from http.client import HTTPConnection
from pathlib import Path

sandbox = tempfile.TemporaryDirectory()
os.environ['FOLIO_HOME'] = sandbox.name
import books, config, daily_sync, desk, inbox, pairing

def tearDownModule():
    sandbox.cleanup()

def epub(nav_target='body.xhtml'):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        z.writestr('mimetype', 'application/epub+zip')
        z.writestr('META-INF/container.xml','<container><rootfile full-path="book.opf"/></container>')
        z.writestr('book.opf','''<package><metadata><title>Test volume</title>
          <creator>Test author</creator><language>en</language></metadata><manifest>
          <item id="a" href="body.xhtml"/><item id="b" href="nav.xhtml" properties="nav"/>
          </manifest><spine><itemref idref="a"/></spine></package>''')
        z.writestr('nav.xhtml', f'<nav role="doc-toc"><a href="{nav_target}">A</a></nav>')
        z.writestr('body.xhtml','<html><body>'+''.join(
            f'<p>Sample paragraph {i} with enough letters to exercise the reading preview and text checks.</p>'
            for i in range(8))+'</body></html>')
    return buf.getvalue()

class FolioTest(unittest.TestCase):
    def test_inbox(self):
        data = epub()
        self.assertEqual(inbox.hold(desk.prepare_inbox(data)), [])
        self.assertTrue(inbox.hold(desk.prepare_inbox(epub('missing.xhtml'))))
        for name in ['first.epub','copy.epub','bad.epub']:
            (inbox.FOLDER/name).write_bytes(b'invalid' if name=='bad.epub' else data)
        pending = inbox.scan({},desk.prepare_inbox,desk.commit_inbox)
        self.assertFalse(desk.readq())
        inbox.scan(pending,desk.prepare_inbox,desk.commit_inbox)
        self.assertCountEqual([r['status'] for r in inbox.records()],['queued','duplicate','error'])
        self.assertEqual(len(desk.readq()),1)

    def test_daily(self):
        key = secrets.token_hex()
        body = json.dumps(dict(created='2000-01-02 03:04:05',title='Test',text='Example',
                               id=secrets.token_hex(32))).encode()
        blob = hmac.digest(key.encode(),b'daily:'+body,'sha256').hex().encode()+b'\n'+body
        with self.assertRaises(ValueError):
            daily_sync.accept(blob, 'wrong')
        self.assertTrue(daily_sync.accept(blob,key))
        self.assertFalse(daily_sync.accept(blob,key))
        self.assertEqual((config.DAILY/'2000-01-02.md').read_text('utf8').count('Example'),1)

    def test_device_export(self):
        self.assertEqual(config.load_pair(), ('',''))
        with self.assertRaises(ValueError):
            config.configure('0.0.0.0')
        config.configure('10.0.0.1')
        plugin = config.DATA/'device'/'bookdrop.koplugin'
        self.assertEqual(len(list(plugin.glob('*.lua'))),5)
        self.assertTrue(config.load_pair()[1] in (plugin/'pair.lua').read_text('ascii'))
        self.assertFalse((config.ROOT/'bookdrop.koplugin'/'pair.lua').exists())
        config.configure('')
        self.assertFalse(config.load_pair()[0])

    def test_mobile(self):
        code = pairing.issue()
        cookie = pairing.register(code,False,'Android',None).split(';')[0]
        with self.assertRaises(ValueError):
            pairing.register(code,False,'Android',None)
        headers = {'Cookie':cookie}
        self.assertIsNone(pairing.identify(headers,True))
        pairing.revoke(pairing.identify(headers,False)['id'])
        self.assertIsNone(pairing.identify(headers,False))

    def test_http(self):
        server = desk.Server(('127.0.0.1',0),desk.Handler)
        server.lan = ''
        threading.Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        def post(path, body=b'{}', headers=None):
            with_connection = HTTPConnection(*server.server_address,timeout=5)
            try:
                with_connection.request('POST',path,body,headers or {})
                res = with_connection.getresponse()
                return res.status,res.read()
            finally:
                with_connection.close()
        self.assertEqual(post('/status')[0],403)
        self.assertEqual(post('/next')[0],403)
        auth = {'Authorization':'Bearer '+desk.SESSION}
        self.assertEqual(post('/status',headers=auth)[0],200)
        self.assertEqual(post('/inspect',epub(),auth)[0],200)
        desk.KEY = secrets.token_hex()
        self.addCleanup(setattr,desk,'KEY','')
        def receive(path):
            stamp = secrets.token_hex(16)
            headers = {'X-Nonce':stamp,'X-Signature':desk.sign((stamp+':'+path).encode())}
            status, data = post(path,b'',headers)
            self.assertEqual(status,200)
            return data
        from unittest.mock import patch
        with patch.object(desk.reading,'volumes',return_value=[]):
            self.assertEqual(post('/reading')[0],403)
            self.assertEqual(post('/reading',headers=auth)[0],200)
        with patch.object(desk,'STATE',Path(sandbox.name)/'test-queue.json'):
            book = epub()
            self.assertEqual(post('/upload',book,auth)[0],200)
            digest = json.loads(receive('/next'))['digest']
            self.assertEqual(receive('/epub/'+digest),book)
            receive('/ack/'+digest)
            self.assertEqual(json.loads(receive('/next')), {})
