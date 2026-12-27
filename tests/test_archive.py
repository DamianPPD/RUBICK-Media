# SPDX-License-Identifier: GPL-3.0-or-later
from engine import *
import tempfile,unittest,hashlib
from PIL import Image
class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.t=Path(self.temp.name)
        self.root=self.t/'Cel';self.root.mkdir()
        self.src=self.t/'Demo 01';self.src.mkdir()
        self.c=connect(self.root,True)
        self.e=Engine(self.root,self.c)
    def tearDown(self):
        self.c.close(); self.temp.cleanup()
    def photo(self,name='a.jpg',color='red',stamp='2024:04:14 10:11:12'):
        p=self.src/name;p.parent.mkdir(exist_ok=True,parents=True)
        im=Image.new('RGB',(140,120),color)
        ex=Image.Exif()
        if stamp:ex[36867]=stamp
        im.save(p,exif=ex)
        return p
    def scan(self,*paths):
        j=newjob(self.c,paths or [self.src])
        self.e.scan(j);return j
    def test_duplicates(self):
        a=self.photo()
        j=self.scan()
        self.assertFalse(any(self.root.rglob('*.jpg')))
        self.assertEqual(self.e.process('copy',j),(1,0))
        b=self.src/'Słoneczny dzień.jpg';shutil.copyfile(a,b)
        self.c.close();self.c=connect(self.root);self.e=Engine(self.root,self.c)
        j=self.scan();self.assertEqual(sum(r['duplicate'] for r in overview(self.c,j)),2)
        self.assertEqual(self.e.process('copy',j),(0,0))
        self.assertEqual(len(overview(self.c,None)),1)
        self.assertEqual(self.e.process('verify'),(1,0))
        self.assertEqual(a.read_bytes(),b.read_bytes())
        self.assertEqual((self.root/self.src.name/'2024-04-14'/'a.jpg').read_bytes(),a.read_bytes())
        self.assertEqual(len(report(self.c,self.root,None).read_text(encoding='utf-8-sig').splitlines()),4)
    def test_rename(self):
        self.photo()
        self.scan()
        self.e.process('copy')
        p=self.root/self.src.name/'2024-04-14';p.rename(p.with_name(p.name+' Jezioro'))
        self.photo('b.jpg','blue')
        self.scan();self.assertEqual(self.e.process('copy'),(1,0))
        self.assertEqual(self.e.process('verify'),(2,0));self.assertFalse(p.exists())
        self.assertTrue(all('Jezioro' in x['dest'] for x in overview(self.c,None)))
    def test_collision(self):
        f1=self.photo();f2=self.photo('D/a.jpg','green');j=self.scan()
        self.assertEqual(self.e.process('copy',j),(2,0))
        self.assertEqual({x.read_bytes() for x in self.root.rglob('*.jpg')},{f1.read_bytes(),f2.read_bytes()})
    def test_changed_source(self):
        self.photo()
        self.scan();self.photo(color='blue');self.assertEqual(self.e.process('copy'),(0,1))
        self.assertFalse(list(self.root.rglob('*.part')));self.assertFalse(list(self.root.rglob('*.jpg')))
    def test_missing_and_changed(self):
        self.photo();self.photo('B.jpg','blue');self.scan();self.e.process('copy')
        a,b=self.root.rglob('*.jpg')
        a.unlink();b.write_bytes(b'changed')
        self.assertEqual(self.e.process('verify'),(0,2))
        self.scan();self.assertEqual(self.e.process('copy'),(0,0))
        self.assertFalse(a.exists());self.assertEqual(b.read_bytes(),b'changed')
    def test_interruption(self):
        self.photo();self.photo('b.jpg','blue')
        j=newjob(self.c,[self.src])
        self.e.stop=lambda:self.c.execute('select count(*) from seen').fetchone()[0]==1
        with self.assertRaises(Stop):self.e.scan(j)
        self.assertEqual(self.c.execute('select state from jobs').fetchone()[0],'Wstrzymano')
        self.e.stop=lambda:False;self.e.scan(j);self.assertEqual(len(overview(self.c,j)),2)
        self.e.stop=lambda:bool(list(self.root.rglob('*.part')))
        with self.assertRaises(Stop):self.e.process('copy')
        self.assertFalse(list(self.root.rglob('*.part')))
        self.e.stop=lambda:False;self.assertEqual(self.e.process('copy'),(2,0))
    def test_bad_path(self):
        with self.assertRaises(ValueError):connect(self.src if self.photo() else self.src,True)
        self.scan();self.e.process('copy')
        j=self.scan(self.root)
        self.assertEqual(overview(self.c,j),[])
        for p in ('../poza/',str(self.t/'outside')):
            with self.assertRaises(ValueError):archive_path(self.root,p)
    def test_dates(self):
        self.photo('unknown.jpg',stamp='')
        self.photo('DJI_20260626194010_0002_D.JPG','blue','')
        self.photo('DJI_20260626194011_0003_D.JPG','green')
        self.scan();self.e.process('copy')
        self.assertTrue((self.root/self.src.name/'Do sprawdzenia'/'unknown.jpg').is_file())
        self.assertEqual({r['day'] for r in overview(self.c,None)},{'2026-06-26','2024-04-14',''})
    def test_backup(self):
        self.photo();self.scan()
        for i in range(5):backup(self.c,self.root)
        bks=list(self.root.rglob('indeks-*.db'));self.assertEqual(len(bks),3)
        with closing(sqlite3.connect(bks[0])) as db:self.assertEqual(db.execute('pragma integrity_check').fetchone()[0],'ok')
    def test_video(self):
        p=self.src/'Klip Łódź.MP4'
        subprocess.run(['ffmpeg','-loglevel','error','-f','lavfi','-i','color=blue:s=320x240:d=3','-metadata','creation_time=2025-03-20T08:13:59Z',str(p)],check=True)
        p.with_suffix('.SRT').write_bytes(b'00:02.03')
        self.scan()
        a=overview(self.c,None)
        self.assertEqual({x['day'] for x in a},{'2025-03-20'})
        self.assertEqual(sum(r['short'] for r in a),1)
        self.assertEqual(self.e.process('copy'),(0,0))
        self.assertEqual(self.e.process('copy',None,('Filmy','Pomocnicze')),(2,0))
        self.assertEqual(self.e.process('verify'),(2,0))
    def test_gopro(self):
        p=self.src/'CAM_0001.LRV'
        subprocess.run(['ffmpeg','-loglevel','error','-f','lavfi','-i','color=blue:s=320x240:d=3','-metadata','creation_time=2024-04-14T08:13:59Z','-f','mp4',str(p)],check=True)
        orig=digest(p)[0]
        self.scan(p);x=overview(self.c,None)[0]
        self.assertEqual((x['day'],x['duration'],x['kind']),('2024-04-14',3,'Pomocnicze'))
        self.assertEqual(self.e.process('copy',None,['Pomocnicze']),(1,0))
        self.assertEqual(self.e.process('verify'),(1,0))
        self.assertEqual(orig,digest(p)[0])
    def test_offline(self):
        a=self.photo();self.scan()
        b=self.t/'inny.jpg';shutil.copyfile(a,b)
        self.scan(b);b.unlink()
        self.assertEqual(self.e.process('copy'),(1,0))
if __name__=='__main__':unittest.main(verbosity=2)
