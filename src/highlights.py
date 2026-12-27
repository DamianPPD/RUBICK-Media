# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DamianPPD
"""Automatic technical selection and keyframe-aligned stream copy for action cameras."""
import bisect
import hashlib
import json
import math
import os
import shutil
import statistics
import uuid
from fractions import Fraction
from pathlib import Path
from engine import Stop, archive_path, digest, link, now

SCHEMA = """CREATE TABLE IF NOT EXISTS highlights1(
hash TEXT PRIMARY KEY, dest TEXT, checksum TEXT, size INTEGER,
seconds REAL, segments TEXT, analysis TEXT, error TEXT, stamp TEXT)"""

def table(c):
    return c.execute("select 1 from sqlite_master where type='table' and name='highlights1'").fetchone()

def history(c):
    if not table(c):
        return {}
    return {r['hash']:dict(r) for r in c.execute('select * from highlights1')}

def supports(x):
    return x['kind']=='Filmy' and Path(x['path']).suffix.lower() in ('.mp4','.mov','.m4v')

def selected(rows):
    return list({r['hash']:r for r in rows if supports(r) and not r['short']
                 and not r.get('clip',{}).get('dest')}.values())

def media(p):
    import av
    return av.open(str(p), mode='r', format='mov', options={'enable_drefs':'0','use_absolute_path':'0'})

def video(c):
    if not c.streams.video:
        raise ValueError('Brak obrazu.')
    v = c.streams.video[0]
    if v.codec_context.name not in ('h264','hevc') or not v.duration:
        raise ValueError('Wymagany obraz H.264 lub H.265 ze znanym czasem trwania.')
    return v

def info(p,manual=False,minimum=10):
    with media(p) as c:
        v = video(c)
        if len(c.streams.video)>1 or len(c.streams.audio)>1:
            raise ValueError('Kilka ścieżek obrazu lub dźwięku. Zachowaj oryginał.')
        if c.streams.audio and c.streams.audio[0].codec_context.name!='aac':
            raise ValueError('W tej wersji obsługiwany jest dźwięk AAC lub nagranie bez dźwięku.')
        length=float(v.duration*v.time_base)
        if length<minimum and not manual:
            raise ValueError(f'Nagranie krótsze niż {minimum} s.')
        if length>86400:
            raise ValueError('Zbyt długie nagranie.')
        frame=next(c.decode(video=0),None)
        if frame is None or frame.is_corrupt:
            raise ValueError('Nieczytelna pierwsza klatka.')
        if frame.rotation:
            raise ValueError('Obraz z obrotem w metadanych. Wymaga ręcznego montażu.')
        return length, (v.width,v.height,v.codec_context.name), c.metadata.get('creation_time')

def proxy(src, duration, stamp):
    for ext in ('.LRV','.lrv','.LRF','.lrf'):
        p=src.with_suffix(ext)
        if not p.is_file() or link(p):
            continue
        try:
            with media(p) as c:
                v=video(c)
                t=c.metadata.get('creation_time')
                if abs(float(v.duration*v.time_base)-duration) <= .35 and not (stamp and t and stamp!=t):
                    return p
        except Exception:
            pass
    return src

def distance(a,b):
    return sum(abs(x-y) for x,y in zip(a,b))/len(a)

def measure(frame, previous):
    # The edge metric is calculated before pooling. Scene comparisons use
    # coarse, averaged blocks so that camera vibrations have less influence.
    small=frame.reformat(width=64,height=36,format='gray',interpolation='AREA')
    plane=small.planes[0]
    raw=bytes(plane)
    w=plane.line_size
    rows=[raw[y*w:y*w+64] for y in range(36)]
    pixels=b''.join(rows)
    mean=sum(pixels)/len(pixels)
    dark=sum(x<20 for x in pixels)/len(pixels)
    blown=sum(x>244 for x in pixels)/len(pixels)
    edges=(distance(pixels[1:],pixels[:-1])+distance(pixels[64:],pixels[:-64]))/2
    signature=tuple(sum(sum(row[x:x+8]) for row in rows[y:y+6])//48
                    for y in range(0,36,6) for x in range(0,64,8))
    motion=distance(signature,previous) if previous else 0
    score=(min(1.0,edges/13)*.75 + max(0,1-abs(mean-123)/115)*.28
           + min(.24,motion*.03) - min(1.2,max(0,motion-15)*.042)
           - dark*1.25 - blown*.95)
    return score,signature,motion

def sample(p,length,progress):
    data=[]
    with media(p) as c:
        v=video(c)
        v.thread_count=min(6,os.cpu_count() or 2)
        v.thread_type='AUTO'
        start=v.start_time or 0
        next_t=0
        previous=None
        for f in c.decode(v):
            if f.pts is None:
                continue
            t=float((f.pts-start)*v.time_base)
            if t<next_t-.001:
                continue
            progress(t/length)
            next_t=t+.245
            if f.is_corrupt:
                continue
            score,previous,motion=measure(f,previous)
            data.append((t,score,previous,motion))
    if len(data)<12 or data[-1][0]<length-1.1:
        raise ValueError('Nie udało się odczytać całego obrazu.')
    return data

def candidates(data,length,n,seconds):
    # Short inputs keep one excerpt. Give long clips up to n separated moments.
    goal=min(n,max(1,int(length/(seconds*2.7))))
    seconds=min(seconds,length*.60)
    t=[r[0] for r in data]
    pool=[]
    for i,begin in enumerate(t):
        if begin+seconds>length+.01:
            break
        j=bisect.bisect_left(t,begin+seconds)
        window=data[i:j]
        if len(window)<max(4,seconds*1.5):
            continue
        quality=sorted(r[1] for r in window)
        mean=sum(quality)/len(window)
        if mean < .10 or quality[len(window)//3]<.02:
            continue
        motion=[r[3] for r in window]
        quality_score=(.68*mean + .32*quality[len(window)//6]
                       - .006*max(0,max(motion)-22)
                       - (.12 if statistics.median(motion)<.7 else 0)
                       - (.08 if begin<.75 or length-begin-seconds<.75 else 0))
        avg=tuple(sum(x)//len(window) for x in zip(*(r[2] for r in window)))
        pool.append((quality_score,begin,avg))
    chosen=[]
    for _ in range(goal):
        def rank(v):
            if not chosen:return v[0]
            delta=min(distance(v[2],x[2]) for x in chosen)
            spread=min(abs(v[1]-x[1]) for x in chosen)
            return v[0]+.33*min(delta/25,1)+.22*min(spread*goal/length,1)
        if not pool:break
        best=max(pool,key=rank)
        chosen.append(best)
        pool=[x for x in pool if abs(x[1]-best[1])>=seconds+max(2,seconds*.4)
              and (distance(x[2],best[2])>=4 or abs(x[1]-best[1])>length*.35)]
    if not chosen:
        raise ValueError('Brak dostatecznie czytelnego fragmentu. Obejrzyj oryginał.')
    return sorted((b,b+seconds) for _,b,_ in chosen)

def cuts(src,windows,progress,manual=False,allow_full=False):
    with media(src) as c:
        v=video(c)
        start=v.start_time or 0
        end=start+v.duration
        keys=[]
        presentation_end=start
        for packet in c.demux(v):
            if packet.dts is None or packet.pts is None:
                continue
            if packet.is_keyframe:
                progress((packet.pts-start)/v.duration)
                if start<=packet.pts<end:
                    # For open GOP HEVC, leading RASL pictures depend on a
                    # previous GOP. Use the actual presentation end of the
                    # preceding GOP and drop leading pictures at each cut.
                    keys.append([packet.pts,packet.dts,presentation_end,packet.dts])
            elif keys and packet.pts<keys[-1][0]:
                keys[-1][3]+=packet.duration or 0
            presentation_end=max(presentation_end,packet.pts+(packet.duration or 0))
        if not keys:
            raise ValueError('Brak dostępnych klatek kluczowych.')
        keys.append([end,10**24,end,10**24])
        point=[float((k[0]-start)*v.time_base) for k in keys]
        if point!=sorted(point):
            raise ValueError('Nieciągłe znaczniki czasu klatek kluczowych.')
        if windows is None:return point
        def near(t):
            r=bisect.bisect_left(point,t)
            return min((max(0,r-1),min(r,len(point)-1)),key=lambda i:abs(point[i]-t))
        segments=[]
        for a,b in windows:
            l,r=near(a),near(b)
            if manual and l>=r:raise ValueError("Wybrany fragment jest krótszy niż odstęp klatek kluczowych.")
            if l>=r:
                l=max(0,bisect.bisect_right(point,(a+b)/2)-1)
                r=l+1
            if r>=len(keys) or (not manual and point[r]-point[l]<2.5):
                continue
            if segments and l<=segments[-1][1]:
                segments[-1]=(segments[-1][0],max(r,segments[-1][1]))
            else:
                segments.append((l,r))
        if not segments or (not allow_full and sum(point[r]-point[l] for l,r in segments)>=point[-1]-.25):
            raise ValueError('Brak bezpiecznej granicy skrótu między klatkami kluczowymi.')
        result=[]
        times=[]
        for l,r in segments:
            a,lo,_,first=keys[l]
            b=min(keys[r][0],keys[r][2])
            if b<=a or (keys[r][0]-b)*v.time_base>.25 or first>a:
                raise ValueError('Nietypowa granica grupy klatek. Sprawdź nagranie.')
            result.append((a,b,lo,keys[r][1],first))
            times.append((round(point[l],3),round(float((b-start)*v.time_base),3)))
        return result,times

def fingerprint():
    return {'video':hashlib.sha256(),'audio':hashlib.sha256()}

def compressed_bytes(hashers,packet):
    f=hashers[packet.stream.type]
    f.update(packet.size.to_bytes(8,'big'))
    f.update(packet)

def mux(src,out,segments,progress,mutes=()):
    # Video packets are in decoding order. Select by DTS so B frames just
    # before the next keyframe are not silently dropped. AAC uses the nearest
    # whole packet and an independent continuous audio clock.
    import av
    hashes=fingerprint()
    with media(src) as ic, av.open(out,mode='w',format='mp4') as oc:
        v=video(ic)
        streams=[v]+list(ic.streams.audio)
        muted=None
        if mutes and len(streams)==1:raise ValueError('Brak ścieżki audio do wyciszenia.')
        outstreams={}
        for st in streams:
            if mutes and st.type=='audio':
                from soundtrack import Muted
                muted=Muted(st,oc,mutes,float((v.start_time or 0)*v.time_base))
                continue
            target=oc.add_stream_from_template(st,opaque=True)
            target.time_base=st.time_base
            outstreams[st.index]=target
        if ic.metadata.get('creation_time'):
            oc.metadata['creation_time']=ic.metadata['creation_time']
        positions={s.index:0 for s in streams}
        offsets=[]
        total=0
        for a,b,_,_,_ in segments:
            offsets.append(total)
            total+=b-a
        audio_next=None
        last={}
        starts=set()
        for packet in ic.demux(*streams):
            st=packet.stream
            if not packet.size or packet.pts is None or packet.dts is None:
                continue
            idx=st.index
            k=positions[idx]
            if k>=len(segments):continue
            vid=st.type=='video'
            if vid:
                clock=packet.dts
                if packet.is_keyframe:
                    progress((packet.pts-(v.start_time or 0))/v.duration)
            else:
                clock=round((packet.pts+(packet.duration or 0)/2)*float(st.time_base/v.time_base))
            while k<len(segments) and clock>=segments[k][3 if vid else 1]:
                k+=1
            positions[idx]=k
            if k==len(segments):
                if min(positions.values())==k:break
                continue
            a,b,lo,hi,first=segments[k]
            if clock<(lo if vid else a):continue
            if packet.is_corrupt:
                raise ValueError('Uszkodzony pakiet źródłowy.')
            if vid:
                if packet.pts<a:
                    continue
                if k not in starts:
                    if not packet.is_keyframe or packet.pts!=a:
                        raise ValueError('Nieprawidłowa początkowa klatka kluczowa.')
                    starts.add(k)
                    packet.dts=first
                packet.pts+=offsets[k]-a
                packet.dts+=offsets[k]-a
            else:
                original_pts=packet.pts
                expected=packet.pts+round((offsets[k]-a)*v.time_base/st.time_base)
                if audio_next is None:audio_next=max(0,expected)
                if abs(expected-audio_next)*float(st.time_base)>.09:
                    raise ValueError('Nieciągła ścieżka audio. Zachowaj oryginał.')
                packet.pts=packet.dts=audio_next
                audio_next+=packet.duration or 1024
            if idx in last and packet.dts<=last[idx]:
                raise ValueError('Nieciągły czas na połączeniu ujęć.')
            last[idx]=packet.dts
            if not vid and muted:
                packet.pts=packet.dts=original_pts
                muted.feed(packet,hashes)
                continue
            compressed_bytes(hashes,packet)
            packet.stream=outstreams[idx]
            oc.mux(packet)
        if muted:muted.emit(None,hashes)
        if len(starts)!=len(segments) or len(last)!=len(streams):
            raise ValueError('Brakuje ujęcia lub dźwięku.')
        duration=float(total*v.time_base)
    return duration,[x.digest() for x in hashes.values()]

def verify(tmp,duration,shape,expected,progress):
    actual=fingerprint()
    with media(tmp) as c:
        v=video(c)
        if (v.width,v.height,v.codec_context.name)!=shape or abs(float(v.duration*v.time_base)-duration)>.12:
            raise ValueError('Nieprawidłowe parametry pliku wynikowego.')
        if c.streams.audio:
            sound=c.streams.audio[0]
            if not sound.duration or abs(float(sound.duration*sound.time_base)-duration)>.13:
                raise ValueError('Różnica czasu obrazu i dźwięku.')
        v.thread_count=min(os.cpu_count() or 2,6)
        v.thread_type='AUTO'
        v.codec_context.options={'err_detect':'explode'}
        frames=0
        for packet in c.demux():
            if packet.size:
                compressed_bytes(actual,packet)
            for frame in packet.decode():
                if frame.is_corrupt:
                    raise ValueError('Nieczytelna klatka przy sprawdzaniu wyniku.')
                if packet.stream.type=='video':
                    frames+=1
                    if frames%10==0:progress((frame.time or 0)/duration)
        if not frames or (v.frames and frames!=v.frames):
            raise ValueError('Nie udało się odczytać wszystkich klatek wyniku.')
    if [x.digest() for x in actual.values()]!=expected:
        raise ValueError('Niezgodność danych obrazu lub dźwięku po połączeniu.')

def find_original(engine,x,progress):
    paths=engine.c.execute('select path from seen where hash=? group by path order by max(job) desc',(x['hash'],))
    for (name,) in paths:
        p=Path(name)
        try:
            if (not p.is_file() or link(p) or p.stat().st_size!=x['n']
                or p.suffix.lower() not in ('.mp4','.mov','.m4v')):
                continue
            h,s=digest(p,lambda n,m:progress(n/m))
            if h==x['hash']:return p,s
        except OSError:
            continue
    raise ValueError('Podłącz dysk z oryginałem lub dodaj ponownie zmieniony materiał.')

def create(engine,x,count,seconds,step):
    src,stat=find_original(engine,x,lambda n:step('Sprawdzam źródło',n*.12))
    length,shape,stamp=info(src,minimum=x.get('minimum17',10))
    low=proxy(src,length,stamp)
    try:
        samples=sample(low,length,lambda n:step('Analiza '+low.suffix.upper()[1:],.12+.40*n))
    except Stop:raise
    except Exception:
        if low==src:raise
        low=src
        samples=sample(src,length,lambda n:step('Analiza oryginału',.12+.40*n))
    windows=candidates(samples,length,count or min(60,max(1,round(length/(seconds*3.6)))),seconds)
    segments,times=cuts(src,windows,lambda n:step('Klatki kluczowe',.52+.08*n))
    return export(engine,x,src,stat,shape,length,segments,times,step,low.suffix[1:].upper())

def manual(engine,x,windows,title=None,mutes=()):
    import workflow
    x=dict(x,title=x.get("title","") if title is None else workflow.clean(title),mutes=mutes)
    workflow.setup(engine.c)
    def step(msg,n):engine.tick(msg,n,1)
    src,stat=find_original(engine,x,lambda n:step('Sprawdzam źródło',n*.12))
    length,shape,stamp=info(src,True)
    segments,times=cuts(src,windows,lambda n:step('Sprawdzam cięcia',.12+.48*n),True,bool(mutes))
    if len(times)!=len(windows) or any(abs(a-c)>.26 or abs(b-d)>.26 for (a,b),(c,d) in zip(windows,times)):
        raise ValueError('Nie można zachować dokładnie tych ujęć. Sprawdź granice zaznaczeń.')
    return export(engine,x,src,stat,shape,length,segments,times,step,'Ręcznie',manual_edit=True)

def export(engine,x,src,stat,shape,length,segments,times,step,analysis,manual_edit=False):
    from outputs import destination,relative
    chosen=x.get('outclip')
    replace=manual_edit and x.get('replace18',False)
    if chosen:
        path=engine.root/chosen
        dest=destination(engine.root,path,'.mp4',not replace,path if replace else None);folder=dest.parent
    else:folder=engine.folder({'day':x['day'],'kind':'Skróty','hash':x['hash']})
    estimate=sum(b-a for a,b in times)*stat.st_size/length
    if shutil.disk_usage(folder).free<estimate*1.35+96*1024**2:
        raise OSError('Za mało wolnego miejsca w archiwum.')
    suffix='_EDIT_'+uuid.uuid4().hex[:8] if analysis=='Ręcznie' else ''
    name=src.stem[:90]+'_SELECT_'+x['hash'][:12]+suffix+'.mp4'
    if x.get('title'):
        import workflow
        name=workflow.named(x,x['title'])
    if not chosen:
        dest=archive_path(engine.root,folder.relative_to(engine.root)/name)
        if x.get('title'):dest=workflow.vacant(dest)
    if dest.exists() and not replace:
        raise ValueError('Plik docelowy już istnieje poza wpisem w indeksie. Sprawdź go ręcznie.')
    tmp=folder/('.rubick-'+uuid.uuid4().hex+'.part')
    try:
        with tmp.open('xb') as f:
            duration,hashes=mux(src,f,segments,lambda n:step('Łączę ujęcia',.60+.16*n),x.get('mutes',()) if analysis=='Ręcznie' else ())
            f.flush()
            os.fsync(f.fileno())
        step('Sprawdzam wynik',.76)
        verify(tmp,duration,shape,hashes,lambda n:step('Sprawdzam obraz i dźwięk',.76+.18*n))
        output,s=digest(tmp,lambda n,m:step('Zapisuję skrót',.94+.06*n/m))
        after=src.stat()
        if (stat.st_size,stat.st_mtime_ns,stat.st_ino)!=(after.st_size,after.st_mtime_ns,after.st_ino):
            raise ValueError('Oryginał zmienił się w czasie analizy.')
        data=relative(engine.root,dest),output,s.st_size,duration,json.dumps(times),analysis
        if manual_edit:
            import edits
            edits.publish(engine,x,src,tmp,dest,data,SCHEMA)
        elif os.name=='nt':tmp.rename(dest)
        else:os.link(tmp,dest)
        return data
    finally:
        tmp.unlink(missing_ok=True)

def batch(engine,rows,count,seconds):
    c=engine.c
    with c:c.execute(SCHEMA)
    ok=bad=0
    for i,x in enumerate(rows):
        if not supports(x) or x['short'] or c.execute('select 1 from highlights1 where hash=? and dest is not null',(x['hash'],)).fetchone():
            continue
        def step(msg,n):
            engine.tick(f"{i+1}/{len(rows)} · {Path(x['path']).name} · {msg} {int(min(1,n)*100)}%",i+min(1,n),len(rows))
        step('Start',0)
        try:
            data=create(engine,x,count,seconds,step)
            err=''
            ok+=1
        except Stop:raise
        except Exception as e:
            err=str(e) or type(e).__name__
            data=(None,None,None,None,None,None)
            bad+=1
        with c:c.execute('insert or replace into highlights1 values(?,?,?,?,?,?,?,?,?)',(x['hash'],*data,err,now()))
    return ok,bad

def verify_saved(engine):
    ok=bad=0
    if not table(engine.c):return ok,bad
    rows=engine.c.execute('select h.*,i.day from highlights1 h join items i using(hash) where h.dest is not null').fetchall()
    for i,x in enumerate(rows):
        engine.tick(f'Sprawdzam skrót {i+1}/{len(rows)}',i,len(rows))
        dest=x['dest']
        try:
            p=engine.locate(x)
            h,s=digest(p,lambda n,m:engine.tick('Sprawdzam '+p.name,i+n/m,len(rows)))
            if h!=x['checksum']:raise ValueError('Zmiana zawartości skrótu.')
            from outputs import relative
            dest=relative(engine.root,p)
            err=''
            ok+=1
        except (OSError,ValueError) as e:
            err=str(e)
            bad+=1
        with engine.c:engine.c.execute('update highlights1 set dest=?,error=? where hash=?',(dest,err,x['hash']))
    return ok,bad
