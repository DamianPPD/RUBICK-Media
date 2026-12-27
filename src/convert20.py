# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DamianPPD
"""Opt-in encoding for combined movies. Never used by the lossless path."""
from fractions import Fraction
import os
import highlights as hl

DEFAULT=dict(container='mp4',video='h264',resolution=0,fps=0,quality='high',bitrate=12,encoder='auto',audio=192)
SIZES={720:(1280,720),1080:(1920,1080),1440:(2560,1440),2160:(3840,2160)}
def load():
    from handbook import preferences
    s=preferences()
    return {k:s.value('export20/'+k,value,type=type(value)) for k,value in DEFAULT.items()}

def describe(c):
    v=hl.video(c)
    rate=Fraction(v.guessed_rate or v.average_rate or 25)
    if rate<=0 or rate>240:rate=Fraction(25)
    return (v.width,v.height,rate,v.codec_context.name,bool(c.streams.audio))

def plan(options,profiles):
    w,h,rate,codec,_=profiles[0]
    if options['resolution']:
        width,height=SIZES[options['resolution']]
        if w<h:width,height=height,width
    else:width,height=w+w%2,h+h%2
    rate=Fraction(options['fps'] or rate).limit_denominator(1001)
    if options['quality']=='custom':bitrate=options['bitrate']*1000000
    else:
        bits={'high':.20,'normal':.12,'small':.065}[options['quality']]
        bitrate=max(500000,round(bits*width*height*float(rate)*(0.72 if options['video']=='hevc' else 1)))
    return dict(options,width=width,height=height,rate=rate,bps=bitrate,sound=any(p[-1] for p in profiles))

def expected(cfg,seconds):
    return int(seconds*(cfg['bps']+cfg['audio']*1000)/8*1.12)

def summary(cfg):
    audio=('AAC '+str(cfg['audio'])+' kb/s') if cfg['sound'] else 'bez dźwięku'
    codec='H.265' if cfg['video']=='hevc' else 'H.264'
    fps=f"{float(cfg['rate']):.3f}".rstrip('0').rstrip('.').replace('.',',')
    mbps=f"{cfg['bps']/1e6:.1f}".replace('.',',')
    return f"{cfg['container'].upper()}  ·  {codec}  ·  {cfg['width']} × {cfg['height']}  ·  {fps} fps  ·  {mbps} Mb/s  ·  {audio}"

def encoder(cfg):
    import av
    if cfg['encoder']!='cpu':
        name=cfg['video']+'_nvenc'
        try:
            ctx=av.CodecContext.create(name,'w');ctx.width=cfg['width'];ctx.height=cfg['height']
            ctx.pix_fmt='yuv420p';ctx.time_base=1/cfg['rate'];ctx.framerate=cfg['rate'];ctx.bit_rate=cfg['bps']
            ctx.open();del ctx
            return name
        except Exception as exc:
            if cfg['encoder']=='nvenc':raise ValueError('NVIDIA NVENC jest niedostępny dla tych ustawień. Wybierz procesor lub tryb automatyczny.') from exc
    return 'libx265' if cfg['video']=='hevc' else 'libx264'

def fit(frame,w,h):
    import av
    if frame.rotation:raise ValueError('Nagranie z obrotem wymaga wcześniejszego obrócenia obrazu.')
    if frame.colorspace in (9,10):raise ValueError('Konwersja materiału BT.2020 wymaga osobnego profilu koloru. Zachowaj oryginał.')
    scale=min(w/frame.width,h/frame.height)
    sw,sh=min(w,max(2,round(frame.width*scale/2)*2)),min(h,max(2,round(frame.height*scale/2)*2))
    img=frame.reformat(width=sw,height=sh,format='yuv420p')
    if (sw,sh)==(w,h):return img
    result=av.VideoFrame(w,h,'yuv420p')
    for i,(src,dst) in enumerate(zip(img.planes,result.planes)):
        target=memoryview(dst);source=memoryview(src)
        target[:]=bytes([16 if not i else 128])*len(target)
        off=((h-sh)//4*2*dst.line_size+(w-sw)//4*2)//(2 if i else 1)
        for y in range(src.height):
            a=off+dst.line_size*y;b=src.line_size*y
            target[a:a+src.width]=source[b:b+src.width]
    return result

def sound(path,total):
    """Emit stereo at a fixed clock, matching missing/short tracks with silence."""
    import av
    def chunks():
        with hl.media(path) as src:
            if not src.streams.audio:return
            a=src.streams.audio[0]
            rs=av.AudioResampler(format='fltp',layout='stereo',rate=48000,frame_size=1024)
            for f in src.decode(a):
                for converted in rs.resample(f):yield converted
            yield from rs.resample(None)
    pieces=chunks();n=0
    try:
        while n<total:
            f=next(pieces,None)
            size=min(total-n,f.samples if f else 1024)
            if f is None or size!=f.samples:
                blank=av.AudioFrame(format='fltp',layout='stereo',samples=size);blank.sample_rate=48000
                for i,plane in enumerate(blank.planes):
                    plane.update(bytes(memoryview(f.planes[i])[:size*4]) if f else bytes(plane.buffer_size))
                f=blank
            yield f
            n+=size
    finally:pieces.close()

def export(e,items,tmp,cfg):
    import av
    name=encoder(cfg)
    rate=cfg['rate'];width,height=cfg['width'],cfg['height']
    frames=samples=0;duration=Fraction(0)
    with tmp.open('xb') as fd:
        with av.open(fd,'w',format={'mp4':'mp4','mkv':'matroska','mov':'mov'}[cfg['container']]) as out:
            video=out.add_stream(name,rate=rate)
            video.width=width;video.height=height;video.pix_fmt='yuv420p';video.bit_rate=cfg['bps']
            if name.startswith('libx'):
                video.options={'preset':'veryfast'}
                if name=='libx265':video.options={'preset':'fast','x265-params':'log-level=error:pools=4'}
            if cfg['video']=='hevc' and cfg['container']!='mkv':video.codec_context.codec_tag='hvc1'
            if cfg['sound']:
                audio=out.add_stream('aac',rate=48000);audio.layout='stereo';audio.bit_rate=cfg['audio']*1000
            for i,(_,p,stat,h) in enumerate(items):
                with hl.media(p) as src:
                    stream=hl.video(src);length=stream.duration*stream.time_base
                    start=duration;duration+=length
                    end=round(duration*rate);begin=frames
                    if end<=begin:raise ValueError('Ujęcie za krótkie dla wybranej liczby klatek.')
                    if cfg['sound']:pieces=sound(p,round(end*48000/rate)-samples)
                    def emit(limit,previous):
                        nonlocal frames,samples
                        if frames>=limit:return
                        image=fit(previous,width,height)
                        while frames<limit:
                            if frames%8==0:e.tick(f'Dopasowuję {i+1}/{len(items)}    ·    {name}',25+57*(i+(frames-begin)/(end-begin))/len(items),100)
                            image.pts=frames;image.time_base=1/rate;image.pict_type=0
                            for packet in video.encode(image):out.mux(packet)
                            frames+=1
                            while cfg['sound'] and samples<round(frames*48000/rate):
                                block=next(pieces);block.pts=samples;block.time_base=Fraction(1,48000)
                                samples+=block.samples
                                for packet in audio.encode(block):out.mux(packet)
                    last=None;t0=None
                    for frame in src.decode(stream):
                        if frame.pts is None:raise ValueError('Brak czasu klatki w '+p.name)
                        if t0 is None:t0=frame.pts
                        t=(frame.pts-t0)*stream.time_base
                        if last is not None:emit(min(end,round((start+(t+prevtime)/2)*rate+Fraction(1,2))),last)
                        last=frame;prevtime=t
                    if last is None or abs(prevtime-length)>max(.25,2/float(stream.average_rate or 25)):
                        raise ValueError('Niepełny obraz w '+p.name)
                    emit(end,last)
                    if cfg['sound']:pieces.close()
                after=p.stat()
                if (stat.st_size,stat.st_mtime_ns,stat.st_ino)!=(after.st_size,after.st_mtime_ns,after.st_ino):
                    raise ValueError('Podczas pracy zmienił się plik '+p.name)
            for packet in video.encode(None):out.mux(packet)
            if cfg['sound']:
                for packet in audio.encode(None):out.mux(packet)
        fd.flush();os.fsync(fd.fileno())
    count=ns=0
    with av.open(str(tmp)) as check:
        v=check.streams.video[0]
        if (v.width,v.height,v.codec_context.name)!=(width,height,cfg['video']):raise ValueError('Niezgodny format wyniku.')
        v.codec_context.options={'err_detect':'explode'}
        for packet in check.demux():
            for frame in packet.decode():
                if isinstance(frame,av.VideoFrame):
                    count+=1
                    if count%16==0:e.tick('Sprawdzam połączony film',82+17*count/frames,100)
                else:ns+=frame.samples
    if count!=frames or abs(ns-samples)>3072:raise ValueError('Niepełny wynik konwersji. Zachowano oryginały.')
