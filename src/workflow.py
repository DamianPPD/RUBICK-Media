# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DamianPPD
"""Per-file choices. Never promote old favorites to copy instructions."""
from pathlib import Path
import os,json,re
from engine import archive_path,digest,link
import trips

def setup(c):
    with c:
        c.execute("create table if not exists choices15(hash text primary key,title text default '',original integer default 0,mutes text default '[]')")
        c.execute("create table if not exists day_labels15(folder text,day text,title text,primary key(folder,day))")
    return {h:(t,bool(o),json.loads(m)) for h,t,o,m in c.execute('select * from choices15')}

def put(c,h,**values):
    c.execute("insert or ignore into choices15(hash) values(?)",(h,))
    for key,value in values.items():
        assert key in ('title','original','mutes')
        c.execute('update choices15 set '+key+'=? where hash=?',(json.dumps(value) if key=='mutes' else value,h))

def clean(s):
    s=s.strip()
    if len(s)>70 or re.search(r'[<>:"/\\|?*\x00-\x1f]',s) or s.endswith('.'):
        raise ValueError('Wpisz do 70 znaków bez znaków specjalnych Windows ani kropki na końcu.')
    return s

def named(x,title):
    return (x['day'] or 'Bez daty')+' '+clean(title)+' ['+Path(x['path']).stem[:60]+'].mp4'

def filename(x,title):
    return named(x,title) if title.strip() else Path(x['path']).stem[:90]+'_SELECT_'+x['hash'][:12]+'.mp4'

def vacant(p):
    for n in range(1,1000):
        q=p if n==1 else p.with_name(p.stem+f' ({n})'+p.suffix)
        if not os.path.lexists(q):return q
    raise ValueError('Brak wolnej nazwy pliku.')

def rename(engine,x,title):
    c=engine.c
    title=clean(title)
    z=x['clip']
    if not z.get('dest'):
        with c:put(c,x['hash'],title=title)
        return
    p=engine.locate(dict(z,day=x['day']))
    if p.suffix.lower()!='.mp4' or link(p) or digest(p,lambda a,b:engine.tick('Sprawdzam skrót',a,b))[0]!=z['checksum']:
        raise ValueError('Zmieniony skrót. Sprawdź archiwum.')
    q=archive_path(engine.root,p.parent.relative_to(engine.root)/filename(x,title))
    if os.path.lexists(q) and p!=q:raise ValueError('Ta nazwa jest już zajęta. Wybierz inny tytuł.')
    moved=str(p)!=str(q)
    if moved:
        if os.name=='nt':p.rename(q)
        else:os.link(p,q);p.unlink()
    try:
        with c:
            if c.execute('update highlights1 set dest=? where hash=? and dest=?',(str(q.relative_to(engine.root)),x['hash'],z['dest'])).rowcount!=1:
                raise ValueError('Zmieniono wpis w indeksie.')
            put(c,x['hash'],title=title)
    except Exception:
        if moved and not os.path.lexists(p):q.rename(p)
        raise

def daypath(c,folder,day):
    if not day:return 'Do sprawdzenia'
    if c.execute("select 1 from sqlite_master where type='table' and name='day_labels15'").fetchone():
        r=c.execute('select title from day_labels15 where folder=? and day=?',(str(folder),day)).fetchone()
        if r and r[0]:return day+' '+clean(r[0])
    return day

def setday(engine,folder,album,day,caption):
    from engine import date
    if not day or date(day)!=day:raise ValueError('Brak prawidłowej daty.')
    name=day+(' '+clean(caption) if clean(caption) else '')
    c,root=engine.c,engine.root
    base=archive_path(root,trips.valid(album))
    possible=[d for d in base.glob(day+'*') if d.is_dir() and (len(d.name)==10 or d.name[10] in ' _-–.')]
    if len(possible)>1:raise ValueError('Istnieje kilka folderów z tą datą.')
    q=archive_path(root,Path(album)/name)
    p=possible[0] if possible else q
    if (p.exists() and link(p)) or (q.exists() and link(q)):raise ValueError('Folder jest odnośnikiem.')
    if p!=q and os.path.lexists(q):raise ValueError('Folder docelowy już istnieje.')
    # Rename a whole day directory only after explicit confirmation.
    updates=[]
    moved=str(p)!=str(q)
    if moved:
        if not p.is_dir():raise ValueError('Brak folderu wynikowego.')
        for table in ('items','highlights1','kept_files','kept_clips'):
            if not c.execute("select 1 from sqlite_master where type='table' and name=?",(table,)).fetchone():continue
            for h,dest in c.execute('select hash,dest from '+table+' where dest is not null'):
                if Path(dest).is_relative_to(p.relative_to(root)):
                    updates.append((table,h,str(q.relative_to(root)/Path(dest).relative_to(p.relative_to(root)))))
        engine.tick('Zmieniam nazwę folderu',0,1)
        p.rename(q)
    try:
        with c:
            for table,h,dest in updates:c.execute('update '+table+' set dest=? where hash=?',(dest,h))
            if moved:
                from outputs import revise
                revise(c,root,p,q)
            c.execute('insert or replace into day_labels15 values(?,?,?)',(str(folder),day,clean(caption)))
    except Exception:
        if moved and not os.path.lexists(p):q.rename(p)
        raise

def pending(x):
    return x.get('original') and x['kind']=='Filmy' and not x['dest'] and x['review']!='reject'

def copy_requested(engine,rows):
    ids={x['hash'] for x in rows if pending(x)}
    if not ids:return '',0
    engine.targets17={x['hash']:x['outcopy'] for x in rows if x.get('outcopy')}
    good,bad=engine.process('copy',None,['Filmy'],ids)
    return f'    ·    Pełne kopie  {good}    ·    Błędy kopii  {bad}',bad

def sequence(x,stamp):
    match=re.search(r'(\d{2}:\d{2}:\d{2})',stamp or '')
    name=Path(x['path']).name
    dji=re.match(r'DJI_\d{8}(\d{6})',name)
    t=x['clock'].replace(':','') if x.get('clock') else match[1].replace(':','') if match else dji[1] if dji else '999999'
    return (x['day'] or '9999',t,name.casefold(),x['hash'])
