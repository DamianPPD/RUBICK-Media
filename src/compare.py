# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DamianPPD
from design import ico
"""Linked visual preview for archived cuts. Decoding stays on a worker thread."""
from contextlib import ExitStack
from pathlib import Path
import threading
import time
from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtGui import QImage, QPixmap, QShortcut, QKeySequence
from PySide6.QtWidgets import (QSlider, QDialog, QPushButton, QComboBox,
                               QVBoxLayout, QHBoxLayout, QLabel, QSizePolicy)
from highlights import media, video

def clock(n):
    n=max(0,round(n*100))
    return f'{n//6000:02}:{n//100%60:02},{n%100:02}'

class Reader:
    def __init__(self,container):
        self.container=container
        self.v=video(container)
        self.v.thread_count=3
        self.start=self.v.start_time or 0
        self.unit=float(self.v.time_base)
        self.t=-1
        self.frame=None
        self.decode=None
        self.dt=1/float(self.v.average_rate or 30)

    def image(self,t,cancel):
        t=min(max(0,t),max(0,self.v.duration*self.unit-self.dt))
        if self.decode is None or t < self.t-self.dt*.55 or t>self.t+1.15:
            self.container.seek(self.start+round(t/self.unit),stream=self.v,backward=True,any_frame=False)
            self.decode=self.container.decode(self.v)
            self.t=-1
            self.frame=None
        if self.t<t-self.dt*.5:
            for f in self.decode:
                if f.pts is None:continue
                self.frame=f
                self.t=(f.pts-self.start)*self.unit
                if cancel():return None
                if self.t>=t-self.dt*.5:break
        if self.frame is None:raise ValueError('Brak klatki w wybranym miejscu.')
        f=self.frame
        scale=min(800/f.width,480/f.height,1.0)
        rgb=f.reformat(width=round(f.width*scale),height=round(f.height*scale),format='rgb24')
        return QImage(bytes(rgb.planes[0]),rgb.width,rgb.height,rgb.planes[0].line_size,QImage.Format_RGB888).copy()

class Pair(QThread):
    ready=Signal(int,object,object)
    failed=Signal(str)
    def __init__(self,paths):
        super().__init__()
        self.paths=paths
        self.cv=threading.Condition()
        self.pending=None
        self.closed=False

    def request(self,i,first,second):
        with self.cv:
            self.pending=(i,first,second)
            self.cv.notify()

    def shutdown(self):
        with self.cv:
            self.closed=True
            self.cv.notify()
        self.wait()

    def run(self):
        try:
            with ExitStack() as stack:
                a,b=[Reader(stack.enter_context(media(p))) for p in self.paths]
                while True:
                    with self.cv:
                        self.cv.wait_for(lambda:self.closed or self.pending is not None)
                        if self.closed:return
                        index,t,u=self.pending
                        self.pending=None
                    left=a.image(t,lambda:self.closed)
                    if self.closed:return
                    right=b.image(u,lambda:self.closed)
                    if self.closed:return
                    self.ready.emit(index,left,right)
        except Exception as e:
            self.failed.emit(str(e) or 'Błąd odczytu pliku.')

class Canvas(QLabel):
    def __init__(self):
        super().__init__('Wczytywanie…')
        self.image=None
        self.setAlignment(Qt.AlignCenter)
        self.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Expanding)
        self.setMinimumHeight(174)
        self.setStyleSheet('background:#080c12;color:#afbfcb;border-radius:8px;')
    def put(self,image):
        self.image=image
        self.draw()
    def draw(self):
        if self.image is not None:
            self.setPixmap(QPixmap.fromImage(self.image).scaled(self.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
    def resizeEvent(self,e):
        super().resizeEvent(e)
        self.draw()

class Compare(QDialog):
    def __init__(self,parent,src,clip,segments,duration):
        super().__init__(parent)
        self.setWindowTitle('RUBICK Media   /   Porównanie ujęć')
        self.resize(1100,565)
        self.setMinimumWidth(810)
        self.segments=segments
        self.duration=duration or segments[-1][1]
        self.serial=0
        self.last=0
        self.closed=False
        self.broken=False
        self.decoder=Pair((src,clip))
        self.decoder.ready.connect(self.frame)
        self.decoder.failed.connect(self.problem)
        self.timer=QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.advance)
        self.playing=False
        outer=QVBoxLayout(self)
        outer.setContentsMargins(20,18,20,18)
        outer.setSpacing(10)
        def line():
            row=QHBoxLayout()
            row.setSpacing(10)
            outer.addLayout(row)
            return row
        def button(row,text,fn,primary=False):
            from design import ico
            b=QPushButton(text)
            if text in ('‹','›'):
                b.setIcon(ico('left' if text=='‹' else 'right'));b.setText('')
                b.setToolTip('Poprzednie ujęcie' if text=='‹' else 'Następne ujęcie')
            elif text=='Odtwórz':b.setIcon(ico('play','#132e2a'))
            b.setAutoDefault(False)
            if primary:b.setObjectName('primary')
            b.clicked.connect(lambda:fn())
            row.addWidget(b)
            return b
        top=line()
        title=QLabel('Porównaj ujęcia')
        title.setObjectName('brand')
        top.addWidget(title)
        top.addStretch()
        self.pick=QComboBox()
        for i,(a,b) in enumerate(segments):
            self.pick.addItem(f'Ujęcie {i+1} z {len(segments)}     {clock(a)} – {clock(b)}')
        button(top,'‹',lambda:self.navigate(-1))
        top.addWidget(self.pick)
        button(top,'›',lambda:self.navigate(1))
        row=line()
        self.stamps=[]
        self.panes=[]
        for path in (src,clip):
            col=QVBoxLayout()
            stamp=QLabel()
            stamp.setObjectName('tag')
            stamp.setToolTip(str(path))
            view=Canvas()
            view.setToolTip(str(path))
            col.addWidget(stamp)
            col.addWidget(view,1)
            row.addLayout(col,1)
            self.stamps.append(stamp)
            self.panes.append(view)
        self.state=QLabel()
        self.state.setWordWrap(True)
        outer.addWidget(self.state)
        self.slider=QSlider(Qt.Horizontal)
        self.slider.setStyleSheet('QSlider::groove:horizontal{height:6px;border-radius:3px;background:#314252} QSlider::handle:horizontal{width:16px;background:#62e1bb;margin:-5px 0;border-radius:8px}')
        self.slider.setSingleStep(10)
        self.slider.setPageStep(100)
        self.slider.sliderPressed.connect(self.pause)
        self.slider.valueChanged.connect(self.render)
        outer.addWidget(self.slider)
        actions=line()
        self.play=button(actions,'Odtwórz',self.toggle,True)
        button(actions,'−3 s',lambda:self.jump(self.slider.minimum()))
        button(actions,'Początek',lambda:self.jump(0))
        button(actions,'Środek',lambda:self.jump(self.final//2))
        button(actions,'Koniec',lambda:self.jump(self.final))
        button(actions,'+3 s',lambda:self.jump(self.slider.maximum()))
        actions.addStretch()
        button(actions,'Zamknij',self.accept)
        hint=QLabel('Podgląd bez dźwięku   •   Spacja odtwarza i zatrzymuje   •   Przeciągnij suwak, aby obejrzeć granice cięcia.')
        hint.setObjectName('meta')
        outer.addWidget(hint)
        self.space=QShortcut(QKeySequence('Space'),self)
        self.space.activated.connect(self.toggle)
        self.pick.currentIndexChanged.connect(self.choose)
        self.finished.connect(self.stop)
        self.decoder.start()
        self.choose(0)

    def choose(self,i):
        self.pause()
        self.a,self.b=self.segments[i]
        self.offset=sum(z-a for a,z in self.segments[:i])
        self.final=max(1,round((self.b-self.a)*100)-4)
        self.slider.blockSignals(True)
        self.slider.setRange(-min(300,int(self.a*100)),self.final+max(0,min(300,int((self.duration-self.b)*100))))
        self.slider.setValue(0)
        self.slider.blockSignals(False)
        self.render()

    def navigate(self,n):
        self.pick.setCurrentIndex((self.pick.currentIndex()+n)%len(self.segments))

    def pause(self):
        self.playing=False
        self.timer.stop()
        self.play.setText('Odtwórz');self.play.setIcon(ico('play','#132e2a'))

    def jump(self,n):
        self.pause()
        self.slider.setValue(n)

    def toggle(self):
        if self.broken:return
        if self.playing:return self.pause()
        self.playing=True
        self.play.setText('Pauza');self.play.setIcon(ico('pause','#132e2a'))
        if self.slider.value()>=self.slider.maximum():
            self.slider.setValue(self.slider.minimum())
        else:self.render()

    def advance(self):
        if not self.playing:return
        v=self.slider.value()
        if v>=self.slider.maximum():self.pause()
        else:self.slider.setValue(min(self.slider.maximum(),v+10))

    def render(self,*args):
        if self.closed or self.broken:return
        self.timer.stop()
        self.serial+=1
        v=self.slider.value()
        self.left=self.a+v/100
        self.right=self.offset+min(max(0,v),self.final)/100
        self.last=time.monotonic()
        self.decoder.request(self.serial,self.left,self.right)

    def frame(self,serial,left,right):
        if serial!=self.serial or self.closed:return
        self.panes[0].put(left)
        self.panes[1].put(right)
        self.stamps[0].setText('ORYGINAŁ      '+clock(self.left))
        self.stamps[1].setText('SKRÓT MP4      '+clock(self.right))
        v=self.slider.value()
        if v<0:self.state.setText('Przed cięciem. Po prawej zatrzymano początek ujęcia.')
        elif v>self.final:self.state.setText('Po cięciu. Po prawej zatrzymano końcówkę ujęcia.')
        else:self.state.setText('Fragment w skrócie    •    Oba podglądy pokazują ten sam moment.')
        if self.playing:
            self.timer.start(max(5,round(100-(time.monotonic()-self.last)*1000)))

    def problem(self,msg):
        if self.closed:return
        self.broken=True
        self.pause()
        self.play.setEnabled(False)
        self.state.setText('Błąd podglądu. Sprawdź pliki w odtwarzaczu. '+msg[:145])

    def stop(self,*args):
        if self.closed:return
        self.closed=True
        self.pause()
        self.decoder.shutdown()
