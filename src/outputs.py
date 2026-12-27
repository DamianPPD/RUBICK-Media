# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DamianPPD
"""Names, per-item export choices and session accounting."""
from pathlib import Path
import os,re,shutil
import workflow,trips
from engine import archive_path,link,human

def setup(c):
    with c:
        c.execute("create table if not exists exports17(hash text primary key,short integer,clip text default '',original text default '')")
        c.execute("create table if not exists contents18(dest text, source text, checksum text, primary key(dest,source))")
        c.execute("create table if not exists combined17(dest text primary key,title text,size integer)")
        c.execute("""insert or ignore into exports17(hash,short)
        select i.hash,case when r.decision='keep' then 1 else 0 end from items i left join review13 r using(hash) where i.kind='Filmy'""")
        c.execute("""update review13 set decision='keep' where decision='' and hash in (select hash from choices15 where original=1)""")
        c.execute("""insert or ignore into review13 select hash,'keep',0 from choices15 where original=1""")
    return {h:(bool(s),p,q) for h,s,p,q in c.execute('select * from exports17')}

def save(c,x):
    h=x['hash']
    c.execute("insert or replace into exports17 values(?,?,?,?)",(h,int(x.get('want',False)),x.get('outclip',''),x.get('outcopy','')))
    c.execute('insert or replace into review13 values(?,?,?)',(h,x['review'],x['fav']))
    workflow.put(c,h,original=int(x.get('original',False)),title=x.get('title',''))

def relative(root,p):
    return str(p.relative_to(root)) if p.is_relative_to(root) else str(p)

def validpart(name):
    if (not name or name in ('.','..') or name.endswith(('.',' ')) or
        re.search(r'[<>:"/\\|?*\x00-\x1f]',name) or len(name.encode('utf-16-le'))>510 or
        re.fullmatch(r'(?:con|nul|prn|aux|com[0-9]|lpt[0-9])(?:\..*)?',name,re.I)):
        raise ValueError('Nieprawidłowa nazwa w Windows. Usuń znaki specjalne lub końcową kropkę.')
    return name

def destination(root,path,ext,create=False,existing=None):
    q=Path(path)
    if not q.is_absolute() or '..' in q.parts or q.suffix.lower()!=ext.lower():
        raise ValueError('Podaj pełną ścieżkę z rozszerzeniem '+ext)
    for part in q.parts[1:]:validpart(part)
    if any(s.casefold()=='_system' for s in q.parts):raise ValueError('Wybierz folder poza _SYSTEM.')
    for d in reversed(q.parents):
        if d==Path(q.anchor):continue
        if os.path.lexists(d) and (link(d) or not d.is_dir()):raise ValueError('Wybierz zwykły folder bez dowiązań.')
    if os.path.lexists(q) and (q!=existing or link(q) or not q.is_file()):
        raise ValueError('Nazwa zajęta. Zmień ją lub wybierz inny folder.')
    if create:q.parent.mkdir(parents=True,exist_ok=True)
    return q

def folder(w,x):
    day=x['day'];group,title=w.groups.get(x['hash'],(Path(x['path']).parent,x['trip']))
    top=archive_path(w.root,trips.valid(title))
    if day:
        candidates=[p for p in top.glob(day+'*') if p.is_dir() and (len(p.name)==10 or p.name[10] in ' _-–.')]
        if len(candidates)==1:return candidates[0]
    return top/workflow.daypath(w.c,group,day)

def target(w,x,copy=False,new=False):
    key='outcopy' if copy else 'outclip'
    done=x.get('dest') if copy else x['clip'].get('dest')
    path=x.get(key)
    if done and not new:return w.root/done
    if path and not done:return w.root/path
    base=(w.root/done).parent if done else folder(w,x)
    name=Path(x['path']).name if copy else workflow.filename(x,x.get('title',''))
    return workflow.vacant(base/name)

def revise(c,root,p,q):
    for table,col in [('exports17','clip'),('exports17','original'),('combined17','dest'),('contents18','dest'),('stills20','dest')]:
        if not c.execute("select 1 from sqlite_master where type='table' and name=?",(table,)).fetchone():continue
        for row,d in c.execute('select rowid,'+col+' from '+table+" where "+col+"!=''").fetchall():
            f=root/d
            if f.is_relative_to(p):c.execute('update '+table+' set '+col+'=? where rowid=?',(relative(root,q/f.relative_to(p)),row))

def rename(e,x,title,target):
    # Move only a verified output. Cross-volume copies are verified before switching the index.
    from engine import digest
    z=x['clip'];p=e.locate(dict(z,day=x['day'])) if z.get('dest') else None
    q=destination(e.root,target,'.mp4',False,p)
    if p and p!=q:
        if p.suffix.lower()!='.mp4' or link(p) or digest(p,lambda a,b:e.tick('Sprawdzam skrót',a,b))[0]!=z['checksum']:
            raise ValueError('Skrót na dysku uległ zmianie.')
        if e.c.execute('select 1 from seen where path=?',(str(p),)).fetchone():raise ValueError('Plik jest również źródłem. Pozostaw go na miejscu.')
        destination(e.root,q,'.mp4',True)
        if p.parent==q.parent:
            if os.name=='nt':p.rename(q)
            else:os.link(p,q);p.unlink()
        else:
            with q.open('xb') as f:
                try:
                    if digest(p,lambda a,b:e.tick('Kopiuję skrót',a,b),f)[0]!=z['checksum']:raise ValueError('Zmieniony plik.')
                    f.flush();os.fsync(f.fileno())
                except BaseException:
                    f.close();q.unlink(missing_ok=True);raise
            if digest(q)[0]!=z['checksum']:raise ValueError('Sprawdź nowy plik. Nie udało się potwierdzić zgodności.')
    try:
        with e.c:
            if p:e.c.execute('update highlights1 set dest=? where hash=?',(relative(e.root,q),x['hash']))
            save(e.c,dict(x,title=workflow.clean(title),outclip=relative(e.root,q)))
    except Exception:
        if p and p!=q and not p.exists() and q.exists():q.rename(p)
        raise
    return bool(p and p.parent!=q.parent)

class Session:
    def __init__(self):
        self.added=set();self.reviewed=set();self.inputs={};self.files={};self.before={}
    def snapshot(self,w):
        self.before={x['hash']:(x['dest'],x['clip'].get('checksum')) for x in w.records}
    def note(self,w,worker):
        op=worker.op
        if op=='scan':
            self.added.update(h for h, in w.c.execute("select distinct hash from seen join items using(hash) where job=? and kind='Filmy'",(worker.j,)))
        if op=='join' and getattr(worker,'result',None):
            f=worker.result;self.files[('join',str(f))]=f.stat().st_size
            for x in worker.kinds[0]:self.inputs[x['hash']]=x['n']
        if op not in ('clips','edit','copy'):return
        for x in w.records:
            if x['kind']!='Filmy':continue
            h=x['hash'];prev,cs=self.before.get(h,(None,None));z=x['clip']
            if x['dest'] and not prev and x['status']=='Sprawdzono':
                self.files[('copy',h)]=x['n'];self.inputs[h]=x['n']
            if op=='edit' and not worker.paused and worker.kinds[0]['hash']==h and worker.kinds[0].get('replace18'):
                self.files.pop(('clip',cs,str(z.get('dest'))),None)
                cs=None
            if z.get('dest') and z.get('checksum')!=cs:
                self.files[('clip',z['checksum'],str(z['dest']))]=z['size'];self.inputs[h]=x['n']

def movie_changes(root,c,clipmap):
    changed={}
    known=set()
    for dest,h,checksum in c.execute('select dest,source,checksum from contents18'):
        path=root/dest;known.add(path)
        if clipmap.get(h,{}).get('checksum') not in (None,checksum):
            changed.setdefault(path,set()).add(h)
    return known,changed
