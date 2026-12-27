# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DamianPPD
"""RUBICK Media 2.0. Local catalogue and explicit export destinations."""
from pathlib import Path
import os, stat, sys, re, csv, sqlite3, hashlib, subprocess, json, shutil, uuid
from datetime import datetime
from contextlib import closing

PHOTOS=set('jpg jpeg jpe png webp heif heic avif dng arw raw cr2 cr3 nef raf orf rw2 pef srw tif tiff bmp gif'.split())
VIDEO=set('mp4 mov m4v avi mkv mts m2ts 3gp webm insv mpg mpeg'.split())
SIDE=set('srt m4a lrv thm wav xmp gpx sss lrf aac'.split())
EXTS=PHOTOS|VIDEO|SIDE
ROOT=Path(__file__).resolve().parents[1]
EXE=ROOT/'exiftool'/'exiftool.exe' if os.name=='nt' else 'exiftool'
SCHEMA="""
create table if not exists info(key text primary key, val text);
create table if not exists jobs(id integer primary key, started text, state text, skipped integer default 0);
create table if not exists roots(job integer,path text, primary key(job,path));
create table if not exists items(hash text primary key, n integer, kind text, day text, origin text, duration real, firstjob integer, dest text, status text default '', checked text, err text default '');
create table if not exists seen(job integer,path text, mt integer, hash text, duplicate integer, primary key(job,path));
create index if not exists byhash on seen(hash,job);
create table if not exists issues(job integer,path text, reason text, primary key(job,path));
"""
def now():return datetime.now().isoformat(' ',timespec='seconds')
def kind(p):
    e=p.suffix[1:].lower()
    return 'Zdjęcia' if e in PHOTOS else 'Filmy' if e in VIDEO else 'Pomocnicze'
def human(n):
    n=float(n or 0)
    for u in ['B','KB','MB','GB','TB']:
        if n<1024 or u=='TB':return (f'{n:.1f}' if u!='B' else str(int(n))).replace('.',',')+' '+u
        n/=1024
def date(s):
    m=re.match(r'(\d{4})[:\-]?(\d{2})[:\-]?(\d{2})',str(s))
    if m:
        try:
            d=datetime(*map(int,m.groups()))
            if 1970<d.year<=datetime.now().year+1:return d.date().isoformat()
        except ValueError:pass
    return ''
def metadata(p,t):
    # No filesystem timestamps. Preserve camera time as written.
    day=origin=''
    for tag in ('DateTimeOriginal','CreationDate','CreateDate','MediaCreateDate','TrackCreateDate','DateCreated'):
        day=date(t.get(tag,''))
        if day:
            origin=tag
            break
    if not day:
        m=re.match(r'(?i)^(DJI_|IMG_|VID_|PXL_)(\d{8})',p.stem)
        if m and (day:=date(m[2])):origin='Nazwa pliku'
    dur=t.get('Duration')
    return day,origin or 'Brak daty',float(dur) if isinstance(dur,(float,int)) else None

def recorded_time(p,t,day=None):
    if day is None:day=metadata(p,t)[0]
    if not day:return ''
    for key in ('DateTimeOriginal','CreationDate','CreateDate','MediaCreateDate','TrackCreateDate','DateCreated'):
        raw=str(t.get(key,''))
        if date(raw)==day:
            match=re.search(r'[ T](\d\d):(\d\d):(\d\d)',raw)
            if match:
                try:return datetime(2000,1,1,*map(int,match.groups())).strftime('%H:%M:%S')
                except ValueError:pass
    m=re.match(r'(?i)^(?:DJI|IMG|VID|PXL)_(\d{8})[_-]?(\d{2})(\d{2})(\d{2})',p.stem)
    if m and date(m[1])==day:
        try:return datetime(2000,1,1,*map(int,m.groups()[1:])).strftime('%H:%M:%S')
        except ValueError:pass
    return ''

def readtags(paths):
    if not paths:return {}
    if any('\n' in str(p) or '\r' in str(p) or not Path(p).is_absolute() for p in paths):
        raise ValueError('Nieprawidłowa ścieżka do odczytu metadanych.')
    args=[str(EXE),'-config','','-charset','filename=utf8','-j','-n','-api','QuickTimeUTC=0','-DateTimeOriginal','-CreationDate','-CreateDate','-MediaCreateDate','-TrackCreateDate','-DateCreated','-Duration','-@','-']
    try:
        r=subprocess.run(args,input=('\n'.join(map(str,paths))+'\n').encode(),capture_output=True,timeout=90,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        data=json.loads(r.stdout)
        return {Path(row['SourceFile']):row for row in data}
    except (ValueError,subprocess.TimeoutExpired):
        if len(paths)>1:
            i=len(paths)//2
            return {**readtags(paths[:i]),**readtags(paths[i:])}
        return {paths[0]:{'Error':'Błąd odczytu metadanych'}}
class Stop(Exception):pass

def link(p):
    s=p.lstat()
    return stat.S_ISLNK(s.st_mode) or bool(getattr(s,'st_file_attributes',0)&0x400)
def archive_path(root,relative,create=False):
    rp=Path(relative)
    if rp.anchor or '..' in rp.parts:raise ValueError('Niedozwolona ścieżka w indeksie')
    p=root
    for part in rp.parts:
        p=p/part
        if os.path.lexists(p) and link(p):raise ValueError('Pominięto dowiązanie w archiwum')
    if not p.resolve().is_relative_to(root):raise ValueError('Ścieżka poza archiwum')
    if create:p.mkdir(parents=True,exist_ok=True)
    return p

def connect(folder,init=False):
    root=Path(folder).resolve(strict=True)
    if not root.is_dir() or root==root.parent:raise ValueError('Wybierz osobny katalog, np. E:\\ARCHIWUM.')
    sysdir=archive_path(root,'_SYSTEM')
    db=archive_path(root,'_SYSTEM/indeks.db')
    if init and not db.exists():
        if any(root.iterdir()):raise ValueError('Wybierz pusty folder lub istniejące archiwum RUBICK. Możesz utworzyć nowy folder w oknie wyboru.')
    if not db.exists() and not init:raise ValueError('Archiwum niedostępne')
    if init:sysdir.mkdir(exist_ok=True)
    if db.exists() and db.stat().st_size==0:raise ValueError('Pusta baza. Sprawdź kopię indeksu.')
    new=not db.exists()
    c=sqlite3.connect(db,timeout=8)
    c.row_factory=sqlite3.Row
    try:
        if new:
            c.executescript(SCHEMA)
            c.execute('insert into info values(?,?)',('RUBICK-1',uuid.uuid4().hex))
            c.commit()
        if not c.execute("select val from info where key='RUBICK-1'").fetchone():raise ValueError('Inny format bazy')
        return c
    except Exception:c.close();raise
def ident(c):return c.execute("select val from info where key='RUBICK-1'").fetchone()[0]
def backup(c,root):
    d=archive_path(root,'_SYSTEM/Kopie_bazy',True)
    p=archive_path(root,d.relative_to(root)/('indeks-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.db'))
    c.commit()
    with closing(sqlite3.connect(p)) as b:c.backup(b)
    for old in sorted(d.glob('indeks-????????-??????-??????.db'))[:-3]:
        if not link(old) and re.fullmatch('indeks-[0-9]{8}-[0-9]{6}-[0-9]{6}.db',old.name):old.unlink()
def newjob(c,paths):
    with c:
        j=c.execute('insert into jobs(started,state) values(?,?)',(now(),'Czeka')).lastrowid
        c.executemany('insert or ignore into roots values(?,?)',[(j,str(p)) for p in paths])
        return j

def digest(p,tick=lambda *a:None,out=None):
    h=hashlib.sha256()
    n=0
    before=p.stat()
    if not stat.S_ISREG(before.st_mode) or not before.st_size:raise ValueError('Pusty plik lub nie jest zwykłym plikiem')
    with p.open('rb') as f:
        while b:=f.read(2**20*4):
            h.update(b)
            if out is not None:out.write(b)
            n+=len(b)
            tick(n,before.st_size)
    after=p.stat()
    if n!=before.st_size or (before.st_size,before.st_mtime_ns,before.st_ino)!=(after.st_size,after.st_mtime_ns,after.st_ino):
        raise ValueError('Plik zmienił się podczas odczytu')
    return h.hexdigest(),after

class Engine:
    def __init__(self,root,c,notify=lambda *a:None,stop=lambda:False):
        self.root,self.c,self.notify,self.stop=root,c,notify,stop
    def tick(self,msg='',n=0,total=0):
        if self.stop():raise Stop()
        if msg:self.notify(msg,n,total)
    def issue(self,j,p,e):
        self.c.execute('insert or replace into issues values(?,?,?)',(j,str(p),str(e)))
    def files(self,j):
        visited=set()
        self.skipped=0
        stack=[Path(x[0]) for x in self.c.execute('select path from roots where job=?',(j,))]
        while stack:
            self.tick()
            p=stack.pop()
            try:
                if p in visited:continue
                visited.add(p)
                if link(p):
                    self.skipped+=1
                    continue
                q=p.resolve(strict=True)
                if q.is_relative_to(self.root) or q.is_relative_to(ROOT/'runtime') or q.is_relative_to(ROOT/'exiftool'):
                    self.skipped+=1
                    continue
                if q.is_dir():
                    if (q/'_SYSTEM'/'indeks.db').is_file() or q.name.lower() in ('$recycle.bin','system volume information'):
                        self.skipped+=1
                        continue
                    self.tick('Przeglądam  ·  '+str(q))
                    stack.extend(sorted(q.iterdir(),reverse=True))
                elif q.suffix[1:].lower() in EXTS and not any(ch in str(q) for ch in '\r\n'):yield q
                else:self.skipped+=1
            except (OSError,ValueError,RuntimeError) as e:self.issue(j,p,e)
    def scan(self,j):
        c=self.c
        c.execute('create table if not exists camera16(hash text primary key,clock text)')
        c.execute('delete from issues where job=?',(j,))
        c.execute("update jobs set state='Skanowanie' where id=?",(j,))
        c.commit()
        try:
            todo=[]
            self.tick('Wyszukiwanie materiałów')
            for p in self.files(j):
                old=c.execute('select s.mt,i.n from seen s join items i on s.hash=i.hash where job=? and path=?',(j,str(p))).fetchone()
                try:
                    if old:
                        st=p.stat()
                        if (st.st_mtime_ns,st.st_size)==tuple(old):continue
                    todo.append(p)
                except OSError as e:self.issue(j,p,e)
            c.execute('update jobs set skipped=? where id=?',(self.skipped,j))
            c.commit()
            todo.sort(key=lambda t:kind(t)=='Pomocnicze')
            for a in range(0,len(todo),40):
                part=todo[a:a+40]
                self.tick('Odczyt dat z plików',a,len(todo))
                tags=readtags([p for p in part if kind(p)!='Pomocnicze' or p.suffix.lower() in ('.lrv','.m4a','.lrf')])
                for i,p in enumerate(part,a):
                    def progress(n=0,size=1):self.tick(f'{i+1}/{len(todo)}   ·   {p.name}   ·   {int(100*n/size)}%',i+n/size,len(todo))
                    progress()
                    try:
                        h,s=digest(p,progress)
                        d,o,dur=metadata(p,tags.get(p,{}))
                        if 'Error' in tags.get(p,{}):self.issue(j,p,'Metadane: '+str(tags[p]['Error']))
                        if kind(p)=='Pomocnicze' and (not d or o=='Nazwa pliku'):
                            for x in ('.MP4','.mp4','.MOV','.mov','.DNG','.JPG','.jpg'):
                                match=c.execute('select day from items join seen using(hash) where path=? and job=?',(str(p.with_suffix(x)),j)).fetchone()
                                if match and match[0]:d,o=match[0],'Plik powiązany';break
                        r=c.execute('insert or ignore into items(hash,n,kind,day,origin,duration,firstjob) values(?,?,?,?,?,?,?)',(h,s.st_size,kind(p),d,o,dur,j))
                        clock=recorded_time(p,tags.get(p,{}),d)
                        c.execute('insert or ignore into camera16 values(?,?)',(h,clock))
                        if clock:c.execute("update camera16 set clock=? where hash=? and clock=''",(clock,h))
                        dup=int(not r.rowcount)
                        if dup and d:
                            c.execute("update items set day=?,origin=? where hash=? and day='' and dest is null",(d,o,h))
                        c.execute('insert or replace into seen values(?,?,?,?,?)',(j,str(p),s.st_mtime_ns,h,dup))
                    except (OSError,ValueError) as e:self.issue(j,p,e)
                    if i%10==0:c.commit()
            c.execute("update jobs set state='Zakończono' where id=?",(j,))
        finally:
            link_previous(c)
            c.execute("update jobs set state='Wstrzymano' where id=? and state='Skanowanie'",(j,))
            c.commit()
    def folder(self,x):
        day=x['day']
        if 'hash' in x.keys():
            import trips
            if not hasattr(self,'groups'):self.groups=trips.mapping(self.c)
            if x['hash'] in self.groups:
                group,title=self.groups[x['hash']]
                rel=trips.relative(title,day)
                if day:
                    from workflow import daypath
                    rel=rel.parent/daypath(self.c,group,day)
                if day:
                    base=archive_path(self.root,rel.parent)
                    possible=[y for y in base.glob(day+'*') if y.is_dir() and (len(y.name)==10 or y.name[10] in ' _-–.')]
                    if len(possible)>1:raise ValueError('Kilka folderów z tą samą datą w obrębie wyprawy.')
                    if possible:rel=possible[0].relative_to(self.root)
                return archive_path(self.root,rel,True)
        base=Path('Do sprawdzenia')
        if day:
            if date(day)!=day:raise ValueError('Nieprawidłowa data w bazie')
            y=archive_path(self.root,day[:4],True)
            possible=[p for p in y.glob(day+'*') if p.is_dir() and (len(p.name)==10 or p.name[10] in ' _-–.')]
            if len(possible)>1:raise ValueError('Kilka folderów z tą datą. Połącz je lub zmień nazwę jednego z nich.')
            base=(possible[0] if possible else y/day).relative_to(self.root)
        return archive_path(self.root,base/x['kind'],True)

    def locate(self,x):
        old=Path(x['dest'])
        if old.is_absolute():
            if old.is_file() and not link(old):return old
            raise FileNotFoundError('Brak pliku w wybranym folderze.')
        p=archive_path(self.root,old)
        if p.is_file():return p
        if x['day'] and len(old.parts)==3 and date(x['day'])==x['day']:
            base=archive_path(self.root,old.parts[0])
            paths=[archive_path(self.root,d.relative_to(self.root)/old.name) for d in base.glob(x['day']+'*')]
            found=[p for p in paths if p.is_file()]
            if len(found)==1:return found[0]
        if x['day'] and len(old.parts)==4 and date(x['day'])==x['day']:
            y=archive_path(self.root,x['day'][:4])
            pp=[archive_path(self.root,d.relative_to(self.root)/old.parent.name/old.name) for d in y.glob(x['day']+'*')]
            found=[p for p in pp if p.is_file()]
            if len(found)==1:return found[0]
        raise FileNotFoundError('Brak kopii. Sprawdź, czy plik został usunięty lub przeniesiony.')

    def copyone(self,x,src,progress):
        if src.resolve().is_relative_to(self.root):raise ValueError('Źródło wewnątrz archiwum')
        if not src.is_file() or src.stat().st_size!=x['n'] or link(src):raise ValueError('Brak źródła lub zmienił się rozmiar')
        explicit=getattr(self,'targets',{}).get(x['hash'])
        if explicit:
            from outputs import destination
            target=destination(self.root,self.root/explicit,src.suffix,True);d=target.parent
        else:
            d=self.folder(x)
            target=archive_path(self.root,d.relative_to(self.root)/src.name)
        suffix=0
        while target.exists():
            if explicit:raise FileExistsError('Nazwa jest już zajęta.')
            if target.is_file() and target.stat().st_size==x['n'] and digest(target,progress)[0]==x['hash']:return target
            suffix+=1
            if suffix>999:raise ValueError('Za dużo plików o tej nazwie')
            target=archive_path(self.root,d.relative_to(self.root)/(src.stem+'__'+x['hash'][:10]+('' if suffix==1 else f'_{suffix}')+src.suffix))
        if shutil.disk_usage(d).free<x['n']+64*1024**2:raise OSError('Za mało wolnego miejsca')
        tmp=d/('.rubick-'+uuid.uuid4().hex+'.part')
        with tmp.open('xb') as f:
            try:
                h,s=digest(src,progress,f)
                f.flush()
                os.fsync(f.fileno())
                if h!=x['hash']:raise ValueError('Zmienione źródło. Przeskanuj je ponownie.')
            except BaseException:
                f.close()
                tmp.unlink(missing_ok=True)
                raise
        try:
            if digest(tmp,progress)[0]!=h:raise ValueError('Błąd weryfikacji kopii')
            try:os.utime(tmp,ns=(s.st_atime_ns,s.st_mtime_ns))
            except OSError:pass
            if os.name=='nt':tmp.rename(target) # Windows fails if target already exists
            else:os.link(tmp,target)
        finally:tmp.unlink(missing_ok=True)
        return target

    def process(self,op,job=None,kinds=('Zdjęcia',),subset=None):
        c=self.c
        if hasattr(self,"groups"):del self.groups
        from outputs import relative
        self.targets=dict(c.execute("select hash,original from exports17 where original!=''")) if c.execute("select 1 from sqlite_master where name='exports17'").fetchone() else {}
        self.targets.update(getattr(self,'targets17',{}))
        rows=plan(c,job,kinds,subset) if op=='copy' else c.execute('select * from items where dest is not null').fetchall()
        total=len(rows)
        ok=failed=0
        for i,x in enumerate(rows):
            def progress(n=0,size=1):self.tick(f"{i+1}/{total}   ·   {label}   ·   {int(100*n/size)}%",i,total)
            label=x['dest'] or 'Szukanie oryginału'
            progress()
            try:
                if op=='verify':
                    p=self.locate(x)
                    if p.stat().st_size!=x['n'] or digest(p,progress)[0]!=x['hash']:raise ValueError('Zawartość kopii uległa zmianie')
                else:
                    errors=[]
                    paths=c.execute('select path,max(job) as last from seen where hash=? group by path order by last desc,min(rowid)',(x['hash'],)).fetchall()
                    for row in paths:
                        src=Path(row[0])
                        label=src.name
                        try:
                            p=self.copyone(x,src,progress)
                            break
                        except (OSError,ValueError) as e:errors.append(str(e))
                    else:raise ValueError(' / '.join(errors) or 'Brak dostępnego źródła')
                with c:c.execute("update items set dest=?,status='Sprawdzono',checked=?,err='' where hash=?",(relative(self.root,p),now(),x['hash']))
                ok+=1
            except (OSError,ValueError) as e:
                with c:c.execute("update items set status=?,err=?,checked=? where hash=?",('Sprawdź kopię' if x['dest'] else 'Błąd kopii',str(e),now(),x['hash']))
                failed+=1
        return ok,failed

def plan(c,j,kinds,subset=None):
    if not kinds:return []
    q="select * from items where dest is null and kind in ("+','.join('?'*len(kinds))+")"
    vals=list(kinds)
    if j:q+=' and hash in (select hash from seen where job=?)';vals.append(j)
    items=c.execute(q+' order by day,kind,hash',vals).fetchall()
    return items if subset is None else [x for x in items if x['hash'] in subset]

def overview(c,j):
    q='select i.*,s.path,s.duplicate,s.job from seen s join items i on s.hash=i.hash'
    if j:q+=' where s.job=?'
    else:q+=' where s.rowid=(select a.rowid from seen a where a.hash=s.hash order by job asc,rowid asc limit 1)'
    allrows=[]
    for r in c.execute(q+' order by s.job desc,s.path',(j,) if j else ()):
        d=dict(r)
        d['short']=d['kind']=='Filmy' and d['duration'] is not None and 0<d['duration']<10
        d['state']=d['status'] or ('Poniżej 10 s' if d['short'] else 'W indeksie')
        if d['duplicate']:d['state']='Znany · '+d['state'].lower()
        allrows.append(d)
    return allrows

def issues(c,j):
    return c.execute('select * from issues'+(' where job=?' if j else '')+' order by job desc',(j,) if j else ()).fetchall()

def report(c,root,j):
    from highlights import history
    clips=history(c)
    folder=archive_path(root,'_SYSTEM/Raporty',True)
    p=folder/('Raport-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.csv')
    def escape(v):
        if isinstance(v,str) and v.lstrip().startswith(('=','-','+','@')):return "'"+v
        return v
    with p.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f,delimiter=';')
        w.writerow(['Partia','Źródło','Typ','Data','Skąd data','Czas (s)','Bajty','SHA-256','Wcześniej w indeksie','Kopia względem archiwum','Stan kopii','Sprawdzenie / próba','Uwagi','Skrót MP4','Czas skrótu (s)','Bajty skrótu','SHA-256 skrótu','Ujęcia w sekundach','Analiza','Uwagi do skrótu'])
        for r in c.execute('select s.job,s.path,i.kind,i.day,i.origin,i.duration,i.n,i.hash,s.duplicate,i.dest,i.status,i.checked,i.err from seen s join items i using(hash)'+(' where job=?' if j else '')+' order by job,path',(j,) if j else ()):
            clip=clips.get(r[7],{})
            extra=[clip.get(k) for k in ('dest','seconds','size','checksum','segments','analysis','error')]
            w.writerow(map(escape,[*r,*extra]))
        for r in issues(c,j):w.writerow([r[0],escape(r[1])]+['']*10+[escape(r[2])]+['']*7)
    return p

def reset_index(root,c):
    """Empty the live catalogue only, after validating a standalone database backup."""
    import highlights
    c.commit()
    folder=archive_path(root,'_SYSTEM/Przed_resetem',True)
    p=folder/('indeks-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'-'+uuid.uuid4().hex[:6]+'.db')
    if p.exists():raise FileExistsError(str(p))
    with closing(sqlite3.connect(p)) as db:
        c.backup(db)
        if db.execute('pragma integrity_check').fetchone()[0]!='ok' or ident(db)!=ident(c):
            raise ValueError('Błąd kontroli kopii. Reset został przerwany.')
    stored=bool(highlights.table(c))
    with c:
        c.execute('begin immediate')
        # No source paths or scan history in these two tables. Only links to
        # files already produced, so that a rescan cannot recreate duplicates.
        c.execute('create table if not exists kept_files(hash text primary key, dest text)')
        c.execute('insert or replace into kept_files select hash,dest from items where dest is not null')
        if stored:
            c.execute('create table if not exists kept_clips as select * from highlights1 where 0')
            c.execute('create unique index if not exists retained_clip_hash on kept_clips(hash)')
            c.execute('insert or replace into kept_clips select * from highlights1 where dest is not null')
            c.execute('delete from highlights1')
        if c.execute("select 1 from sqlite_master where type='table' and name='review13'").fetchone():c.execute('delete from review13')
        if c.execute("select 1 from sqlite_master where type='table' and name='choices15'").fetchone():
            c.execute("update choices15 set original=0")
            c.execute("delete from choices15 where hash not in (select hash from kept_files)"+(" and hash not in (select hash from kept_clips)" if stored else ""))
        if c.execute("select 1 from sqlite_master where type='table' and name='camera16'").fetchone():c.execute('delete from camera16')
        if c.execute("select 1 from sqlite_master where name='exports17'").fetchone():c.execute('delete from exports17')
        for table_name in ('issues' ,'seen','roots','jobs','items'):
            c.execute('delete from '+table_name)
        if c.execute("select 1 from sqlite_master where type='table' and name='album_names'").fetchone():
            c.execute('delete from album_names')
    return p

def link_previous(c):
    names={r[0] for r in c.execute("select name from sqlite_master where type='table'")}
    if 'kept_files' in names:
        c.execute("""update items set dest=(select dest from kept_files f where f.hash=items.hash),
                     status='Do sprawdzenia' where dest is null and hash in (select hash from kept_files)""")
        c.execute("delete from kept_files where hash in (select hash from items)")
    if 'kept_clips' in names:
        c.execute('insert or ignore into highlights1 select * from kept_clips where hash in (select hash from items)')
        c.execute('delete from kept_clips where hash in (select hash from items)')
