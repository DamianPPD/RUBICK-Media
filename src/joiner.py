# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DamianPPD
"""Join compatible movies in camera order, verifying packets and decoded output."""
from engine import archive_path, digest, link
from pathlib import Path
import hashlib, uuid, os, shutil, re
from fractions import Fraction
import highlights as hl
import trips

def audio_config(a):
    # AAC LC. GoPro pads ASC with zeroes, libavcodec explicitly sets sbrPresentFlag=0.
    # Keep other extension bytes and audio object types distinct.
    data=a.codec_context.extradata or b''
    if len(data)>=2 and data[0]>>3==2 and (data[1]&7)==0 and a.channels in (1,2) and data[2:] in (b'',bytes(3),bytes.fromhex('56e500')):
        return data[:2]
    return data

def profile(c):
    v=hl.video(c)
    audio=list(c.streams.audio)
    if len(c.streams.video)!=1 or len(audio)>1 or (audio and audio[0].codec_context.name!='aac'):
        raise ValueError('Wybierz filmy z jedną ścieżką obrazu i opcjonalnie jedną AAC.')
    modes=[v]+audio
    sig=(v.width,v.height,v.codec_context.name,v.time_base,v.codec_context.extradata,v.guessed_rate,
         [(a.time_base,audio_config(a),a.rate,a.channels) for a in audio])
    return modes,sig

def join(e,rows,clips,title,output=None,caption='',convert=None):
    import av
    if len(rows)<2:raise ValueError('Potrzeba co najmniej dwóch filmów.')
    from outputs import destination,relative
    ext='.'+convert['container'] if convert else '.mp4'
    if convert and (not output or ext not in ('.mp4','.mkv','.mov')):raise ValueError('Nieprawidłowy format wyniku.')
    folder=destination(e.root,output,ext,True).parent if output else archive_path(e.root,trips.valid(title),True)
    items=[];size=0;ref=None
    for i,x in enumerate(rows):
        def step(n):e.tick('Sprawdzam pliki  ·  '+Path(x['path']).name,(i+n)*25/len(rows),100)
        step(0)
        if clips:
            z=x['clip']
            p=e.locate(dict(z,day=x['day']))
            if not p or not p.is_file() or link(p) or p.suffix.lower()!='.mp4':raise ValueError('Brak skrótu dla '+x['path'])
            h,stat=digest(p,lambda n,m:step(n/m))
            if h!=z['checksum']:raise ValueError('Skrót został zmieniony  ·  '+str(p))
        else:
            p,stat=hl.find_original(e,x,step)
            h=x['hash']
        size+=stat.st_size
        with hl.media(p) as c:
            streams,sig=profile(c)
            if ref is None:ref=sig
            if not convert and sig!=ref:raise ValueError('Niezgodne parametry nagrań. Zaznacz filmy z tym samym ustawieniem kamery i dźwięku.\n'+p.name)
            frame=next(c.decode(video=0),None)
            if frame is None or frame.rotation:raise ValueError('Brak obrazu lub obrót w metadanych  ·  '+p.name)
            stamp=c.metadata.get('creation_time','')
            from workflow import sequence
            items.append((sequence(x,stamp),p,stat,h))
    items.sort(key=lambda i:i[0])
    key=hashlib.sha256(''.join(i[3] for i in items).encode()).hexdigest()[:10]
    prefix='Skróty' if clips else 'Całość'
    dest=Path(output) if output else archive_path(e.root,Path(title)/(title[:56]+' - '+prefix+'_'+key+'.mp4'))
    if dest.exists():raise ValueError('Taki zestaw ma już plik wynikowy. Nie nadpisano go.\n'+str(dest))
    if convert:
        import convert20
        size=convert20.expected(convert,sum(x['clip']['seconds'] for x in rows))
    if shutil.disk_usage(folder).free<size*1.04+96*1024**2:raise ValueError('Za mało miejsca na gotowy film.')
    tmp=folder/('.rubick-'+uuid.uuid4().hex+'.part')
    try:
        if convert:
            convert20.export(e,items,tmp,convert)
        else:
            hashes=hl.fingerprint();clock=Fraction(0);last={};done=0
            with tmp.open('xb') as f:
                with av.open(f,mode='w',format='mp4') as out:
                    targets={}
                    for i,(_,p,stat,h) in enumerate(items):
                        with hl.media(p) as c:
                            streams,sig=profile(c)
                            if ref!=sig:raise ValueError('Plik zmienił się podczas pracy.')
                            v=streams[0];duration=v.duration*v.time_base
                            if not i:
                                for st in streams:
                                    tgt=out.add_stream_from_template(st,opaque=True)
                                    tgt.time_base=st.time_base;targets[st.type]=tgt
                            start=(v.start_time or 0)*v.time_base
                            found=set()
                            for pk in c.demux(*streams):
                                if not pk.size:continue
                                if pk.is_corrupt or pk.dts is None or pk.pts is None:raise ValueError('Błąd danych  ·  '+p.name)
                                typ=pk.stream.type;tb=pk.time_base
                                if typ=='video':
                                    if typ not in found and (not pk.is_keyframe or pk.pts*tb!=start):
                                        raise ValueError('Brak początkowej klatki kluczowej  ·  '+p.name)
                                    if pk.is_keyframe:e.tick(f'Łączę  {i+1} / {len(items)}',25+40*done/size,100)
                                else:
                                    # Skip negative pre-roll and trailing AAC padding.
                                    mid=(pk.pts+Fraction(pk.duration or 1024,2))*tb-start
                                    if mid<0 or mid>=duration:continue
                                found.add(typ)
                                shift=round((clock-start)/tb)
                                pk.pts+=shift;pk.dts+=shift
                                if pk.dts<=last.get(typ,pk.dts-1):raise ValueError('Niezgodne znaczniki czasu  ·  '+p.name)
                                last[typ]=pk.dts
                                hl.compressed_bytes(hashes,pk)
                                pk.stream=targets[typ];out.mux(pk)
                            if found!=set(targets):raise ValueError('Brakuje ścieżki  ·  '+p.name)
                            clock+=duration;done+=stat.st_size
                        after=p.stat()
                        if (stat.st_size,stat.st_mtime_ns,stat.st_ino)!=(after.st_size,after.st_mtime_ns,after.st_ino):
                            raise ValueError('Plik zmienił się  ·  '+p.name)
                f.flush();os.fsync(f.fileno())
            hl.verify(tmp,float(clock),ref[:3],[h.digest() for h in hashes.values()],lambda n:e.tick('Sprawdzam połączony film',65+34*n,100))
        e.tick('Zapisuję film',100,100)
        if os.name=='nt':tmp.rename(dest)
        else:os.link(tmp,dest)
        if output:
            with e.c:
                name=relative(e.root,dest)
                e.c.execute('create table if not exists contents18(dest text, source text, checksum text, primary key(dest,source))')
                e.c.execute('delete from contents18 where dest=?',(name,))
                if clips:
                    e.c.executemany('insert or replace into contents18 values(?,?,?)',[(name,x['hash'],x['clip']['checksum']) for x in rows])
                e.c.execute('insert into combined17 values(?,?,?) on conflict(dest) do update set title=excluded.title,size=excluded.size',(relative(e.root,dest),caption,dest.stat().st_size))
        return dest
    finally:tmp.unlink(missing_ok=True)
