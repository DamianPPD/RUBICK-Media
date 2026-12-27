# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DamianPPD
"""Install a verified manual edit, with rollback if the index cannot commit."""
import os
import uuid
from engine import digest,link,now
import outputs,workflow

def identity(p):
    stat=p.stat()
    return stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns

def previous(e,x,dest,source):
    z=x['clip']
    row=e.c.execute('select dest,checksum from highlights1 where hash=?',(x['hash'],)).fetchone()
    if not row or tuple(row)!=(z.get('dest'),z.get('checksum')) or not row[1]:
        raise ValueError('Skrót zmienił się w indeksie. Odśwież widok.')
    old=e.locate(dict(z,day=x['day']))
    outputs.destination(e.root,dest,'.mp4',existing=old)
    if dest!=old or link(old) or old.samefile(source) or row[1]==x['hash']:
        raise ValueError('Wybierz „Zapisz jako nowy”. Nie można zastąpić tego pliku.')
    for table,column in [('seen','path'),('items','dest'),('combined17','dest')]:
        if not e.c.execute("select 1 from sqlite_master where name=?",(table,)).fetchone():continue
        for name, in e.c.execute('select '+column+' from '+table+' where '+column+' is not null'):
            if e.root/name==old:raise ValueError('Ten plik jest także źródłem lub innym wynikiem. Zapisz jako nowy.')
    if any(e.root/name==old for name, in e.c.execute('select dest from highlights1 where hash!=? and dest is not null',(x['hash'],))):
        raise ValueError('Ten skrót ma więcej niż jeden wpis. Zapisz jako nowy.')
    key=identity(old)
    if digest(old,lambda a,b:e.tick('Sprawdzam poprzedni skrót',a,b))[0]!=row[1] or identity(old)!=key:
        raise ValueError('Poprzedni skrót zmieniono poza programem. Pozostawiono go na dysku. Zapisz jako nowy.')
    return key

def publish(e,x,source,tmp,dest,data,schema):
    replace=x.get('replace18',False)
    backup=None
    installed=False
    try:
        if replace:
            key=previous(e,x,dest,source)
            candidate=dest.with_name('.rubick-'+uuid.uuid4().hex+'.bak')
            try:os.link(dest,candidate)
            except OSError:
                # Removable volumes may not support hard links.
                with candidate.open('xb') as f:
                    backup=candidate
                    h,_=digest(dest,lambda a,b:e.tick('Zabezpieczam poprzedni skrót',a,b),f)
                    f.flush();os.fsync(f.fileno())
                if h!=x['clip']['checksum'] or digest(backup)[0]!=h:raise ValueError('Nie można zabezpieczyć poprzedniego skrótu.')
            backup=candidate
        with e.c:
            e.c.execute(schema)
            workflow.put(e.c,x['hash'],title=x['title'],mutes=x['mutes'])
            if 'review' in x and e.c.execute("select 1 from sqlite_master where name='exports17'").fetchone():
                outputs.save(e.c,dict(x,outclip=data[0]))
            e.c.execute('insert or replace into highlights1 values(?,?,?,?,?,?,?,?,?)',(x['hash'],*data,'',now()))
            e.tick('Zapisuję sprawdzony skrót',1,1)
            if replace:
                if link(dest) or identity(dest)!=key:raise ValueError('Plik zmienił się podczas zapisu.')
                os.replace(tmp,dest)
            elif os.name=='nt':tmp.rename(dest)
            else:os.link(tmp,dest)
            installed=True
    except BaseException:
        if installed:
            if backup:
                saved=backup;backup=None
                try:os.replace(saved,dest)
                except OSError as err:raise OSError('Poprzedni skrót zachowano w pliku '+str(saved)) from err
            elif dest.is_file() and digest(dest)[0]==data[1]:dest.unlink()
        raise
    finally:
        if backup:
            try:backup.unlink(missing_ok=True)
            except OSError:pass
