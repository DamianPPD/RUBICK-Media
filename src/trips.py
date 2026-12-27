# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DamianPPD
"""One destination group per selected source folder. Old archives need no rescan."""
from pathlib import Path
import os, re, sqlite3
from engine import archive_path, date, digest, link
import highlights as hl

def valid(title):
    title=title.strip()
    if (not title or title in ('.','..') or len(title)>90 or title.endswith('.') or
        re.search(r'[<>:"/\\|?*\x00-\x1f]',title) or
        title.casefold() in ('_system','do sprawdzenia') or
        re.fullmatch(r'(?:con|nul|prn|aux|com[0-9]|lpt[0-9])(?:\..*)?',title,re.I)):
        raise ValueError('Podaj nazwę folderu bez znaków specjalnych, do 90 znaków.')
    return title

def default(p):
    p=Path(p)
    name=p.name
    if name.upper() in ('DCIM','100GOPRO','100MEDIA','100DJI','100GOPR','MISC') and p.parent.name:
        name=p.parent.name
    try:return valid(name[:90])
    except ValueError:return 'Materiały'

def labels(c):
    if not c.execute("select 1 from sqlite_master where name='album_names' and type='table'").fetchone():return {}
    return {Path(r[0]):r[1] for r in c.execute('select * from album_names')}

def mapping(c):
    roots={}
    for j,path in c.execute('select job,path from roots'):
        roots.setdefault(j,set()).add(Path(path))
    stored=labels(c)
    results={}
    for h,j,p in c.execute('select hash,job,path from seen where duplicate=0 order by rowid'):
        if h in results:continue
        p=Path(p)
        group=roots.get(j,set())
        folder=p.parent if p in group else next((d for d in p.parents if d in group),p.parent)
        results[h]=(folder,stored.get(folder,default(folder)))
    return results

def set_label(c,folder,label):
    label=valid(label)
    with c:
        c.execute('create table if not exists album_names(source text primary key,title text not null)')
        c.execute('insert or replace into album_names values(?,?)',(str(folder),label))

def relative(title,day):
    if day and date(day)!=day:raise ValueError('Nieprawidłowa data nagrania.')
    return Path(valid(title))/(day or 'Do sprawdzenia')

def by_row(c,r):
    # Return an available indexed path with the same size and timestamp.
    paths=c.execute('select path,mt from seen where hash=? group by path,mt order by max(job) desc',(r['hash'],))
    for name,mt in sorted(paths,key=lambda v:v[0]!=r['path']):
        p=Path(name)
        try:
            if p.suffix.lower()!=Path(r['path']).suffix.lower() or not p.is_file() or link(p):continue
            st=p.stat()
            if st.st_size==r['n'] and st.st_mtime_ns==mt:
                return p
        except OSError:pass
    return None

def refile_plan(root,c,folder,title):
    # Return only registered files, never a whole directory. No source file
    # or unregistered output can be moved by this operation.
    info=mapping(c)
    todo=[]
    for table in (['items','highlights1'] if hl.table(c) else ['items']):
        rows=c.execute('select o.hash,o.dest,i.day,'+('o.checksum' if table=='highlights1' else 'o.hash')+
                       ' from '+table+' o join items i on o.hash=i.hash where o.dest is not null')
        for h,old,day,checksum in rows:
            if info.get(h,(None,))[0]!=folder:continue
            if Path(old).is_absolute():continue
            p=archive_path(root,old)
            if not p.is_file():continue
            q=archive_path(root,relative(title,day)/p.name)
            if p!=q:todo.append((table,h,p,q,checksum))
    return todo

def refile(engine,folder,title):
    root,c=engine.root,engine.c
    plan=refile_plan(root,c,folder,title)
    moved=bad=0
    for i,(table,h,p,q,checksum) in enumerate(plan):
        def step(n,m):engine.tick('Sprawdzam  ·  '+p.name,i+n/m,len(plan))
        step(0,1)
        try:
            if q.exists() or link(p) or digest(p,step)[0]!=checksum:
                bad+=1
                continue
            archive_path(root,q.parent.relative_to(root),True)
            if os.name=='nt':p.rename(q)
            else:os.link(p,q);p.unlink()
            try:
                with c:
                    op=c.execute('update '+table+' set dest=? where hash=? and dest=?',(str(q.relative_to(root)),h,str(p.relative_to(root))))
                    if op.rowcount!=1:raise ValueError('Ścieżka w indeksie uległa zmianie.')
            except Exception:
                if not p.exists():q.rename(p)
                raise
            moved+=1
        except OSError:bad+=1
    return moved,bad
