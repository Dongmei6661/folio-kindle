"""Temporary devices only: the test never enumerates real removable drives."""
from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch

with tempfile.TemporaryDirectory() as home, patch.dict(os.environ,FOLIO_HOME=home):
    import reading as r


class ReadingTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.k = root/'usb'/'koreader'
        self.folder = self.k/'patches'
        self.folder.mkdir(parents=True)
        self.home = root/'data'
        self.home.mkdir()
        self.enterContext(patch.object(r,'DATA',self.home))
        self.volumes = self.enterContext(patch.object(r,'volumes',return_value=[(self.k,'demo')]))
        (self.k/'crash.log').write_text('initializing for device KindlePaperWhite5 \n')
        self.pair = {lang:dict(d) for lang,d in r.DEFAULTS.items()}

    def device(self):
        return r.handle('/reading',{})['device']

    def send(self, auto=False, resume=False):
        return r.handle('/reading/apply',dict(self.pair,id=self.device()['id'],
                                                usbAuto=auto,resume=resume))['device']

    def test_presets(self):
        text = r.render(self.pair).decode()
        zh,en = [line for line in text.splitlines() if 'revision = "' in line]
        for s in ['height = "146%"','gamma = 28','gap = "0.65"','size = 24']:
            self.assertIn(s,zh)
        for s in ['height = "135%"','gamma = 21','words = 110','size = 23']:
            self.assertIn(s,en)
        self.pair['zh']['size'] = 26
        updated = r.render(self.pair).decode()
        self.assertNotIn(zh,updated)
        self.assertIn(en,updated)

    def test_offline_favorites(self):
        self.volumes.return_value=[]
        for size in (22,25):
            self.pair['en']['size']=size
            state=r.handle('/reading/save',dict(self.pair,name='夜读',usbAuto=True))
            self.assertIsNone(state['device'])
            self.assertEqual(state['favorites'],[dict(name='夜读',**self.pair)])
        self.assertEqual(r.handle('/reading/delete',{'name':'夜读'})['favorites'],[])

    def test_reject_invalid(self):
        for key,value in [('font','not a valid face'), ('line',float('nan')),('gamma',1.01),
                          ('gap',-1), ('size',True), ('size',22.5),('align','invalid')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                r.render(dict(self.pair,en=dict(self.pair['en'],**{key:value})))
        with self.assertRaises(ValueError):
            self.send(False,True)
        self.assertEqual(r.snapshot(self.folder),{})

    def test_switches_backup_restore(self):
        other=self.folder/'user.lua'
        other.write_text('untouched')
        d=self.send(True,True)
        self.assertCountEqual(r.snapshot(self.folder),r.FILES)
        self.assertTrue(d['current']['resume'] and d['canRestore'])
        self.assertEqual(d['current']['zh'],self.pair['zh'])
        self.send(True,False)
        self.assertCountEqual(r.snapshot(self.folder),[r.TYPE,r.USB])
        d=self.send()
        self.assertCountEqual(r.snapshot(self.folder),[r.TYPE])
        r.handle('/reading/restore',{'id':d['id']})
        self.assertCountEqual(r.snapshot(self.folder),[r.TYPE,r.USB])
        self.assertEqual(other.read_text(),'untouched')

    def test_initial_restore_and_stale_state(self):
        first=self.device()['id']
        self.send()
        with self.assertRaises(ValueError):
            r.apply(dict(self.pair,id=first,usbAuto=True,resume=True),False)
        r.handle('/reading/restore',{'id':self.device()['id']})
        self.assertEqual(r.snapshot(self.folder),{})

    def test_device_guards(self):
        self.send(True,True)
        before = r.snapshot(self.folder)
        (self.k/'crash.log').unlink()
        self.assertFalse(self.device()['usbSupported'])
        with self.assertRaises(ValueError):
            self.send()
        self.assertEqual(r.snapshot(self.folder),before)
        with self.assertRaises(ValueError):
            self.send(True)
        (self.folder/r.TYPE).write_text('custom user file')
        self.assertIsNone(self.device())
        self.volumes.return_value.append((self.k,'other'))
        self.assertIsNone(self.device())

    def test_staging_failure(self):
        with patch.object(r.os,'fsync',side_effect=OSError), self.assertRaises(ValueError):
            self.send()
        self.assertEqual(list(self.folder.iterdir()),[])
        self.assertTrue(self.send()['current'])

    def test_readback_failure(self):
        self.send()
        original = r.snapshot(self.folder)
        real = r.replace
        def fail_once(folder,files):
            real(folder,files)
            if r.USB in files:
                raise OSError('simulated error')
        with patch.object(r,'replace',side_effect=fail_once), self.assertRaises(ValueError):
            self.send(True,True)
        self.assertEqual(r.snapshot(self.folder),original)

    def test_font_source(self):
        fonts=self.k/'fonts'
        fonts.mkdir()
        f=fonts/'Bookerly-Regular.ttf'
        f.write_bytes(b'\x00\x01\x00\x00synthetic')
        self.assertEqual(self.device()['fonts'],['Bookerly'])
        self.assertEqual(r.preview_font('Bookerly'),f.read_bytes())
        self.assertIsNone(r.preview_font('../anything'))
        f.write_bytes(b'not a font')
        self.assertIsNone(r.preview_font('Bookerly'))
