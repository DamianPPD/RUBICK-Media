# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DamianPPD
"""Waveform and per-interval mute. Unedited audio bypasses this module."""
from fractions import Fraction
import math
import highlights as hl

def waveform(path,tick):
    import av
    with hl.media(path) as c:
        if not c.streams.audio:return []
        v=hl.video(c)
        origin=float((v.start_time or 0)*v.time_base)
        length=float(v.duration*v.time_base)
        count=min(160000,max(2000,round(length*75)))
        peaks=[0]*count
        rs=av.AudioResampler(format='s16',layout='mono',rate=8000)
        step=length/count
        for i,frame in enumerate(c.decode(audio=0)):
            if not i%20:tick(i)
            for block in rs.resample(frame):
                data=memoryview(block.planes[0]).cast('B')[:block.samples*2].cast('h')
                start=(block.time or 0)-origin
                stride=max(1,int(step*8000))
                for j in range(0,len(data),stride):
                    n=int((start+j/8000)/step)
                    if 0<=n<count:
                        segment=data[j:j+stride]
                        peaks[n]=max(peaks[n],max(segment),-min(segment))
        high=max(500,max(peaks))
        return [(p/high)**.58 for p in peaks]

class Muted:
    def __init__(self,src,output,spans,origin):
        if src.channels not in (1,2):raise ValueError('Wyciszanie obsługuje AAC mono i stereo.')
        self.out=output.add_stream('aac',rate=src.rate)
        self.out.layout='mono' if src.channels==1 else 'stereo'
        self.out.bit_rate=192000 if src.channels==2 else 96000
        self.out.time_base=Fraction(1,src.rate)
        self.origin=origin;self.spans=spans;self.pos=0
        self.output=output
    def emit(self,frame,hashes):
        for pk in self.out.encode(frame):
            hl.compressed_bytes(hashes,pk)
            self.output.mux(pk)
    def feed(self,packet,hashes):
        for f in packet.decode():
            if f.format.name!='fltp' or f.time is None:raise ValueError('Nie można wyciszyć tego formatu dźwięku.')
            t=f.time-self.origin
            for a,b in self.spans:
                # Small margin covers AAC overlap around a boundary.
                l=max(0,math.floor((a-.035-t)*f.sample_rate))
                r=min(f.samples,math.ceil((b+.035-t)*f.sample_rate))
                if l<r:
                    for plane in f.planes:memoryview(plane).cast('B')[4*l:4*r]=bytes(4*(r-l))
            f.pts=self.pos;f.time_base=Fraction(1,f.sample_rate);self.pos+=f.samples
            self.emit(f,hashes)
