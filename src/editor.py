# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DamianPPD
"""Non-destructive selection of keyframe-aligned ranges."""
from design import *
from PySide6.QtCore import QThread,Signal,QUrl
from PySide6.QtGui import QImage,QPen
from PySide6.QtWidgets import QWidget,QListWidget,QMessageBox
import highlights as hl
import bisect,json,workflow,fields,outputs
from PySide6.QtWidgets import QLineEdit,QScrollBar,QCheckBox
from viewer import Screen
from engine import human,Stop

def clock(t):
    m=round(t*10)
    return f'{m//600:02}:{m//10%60:02},{m%10}'

class Frames(QThread):
    wave=Signal(list)
    keylist=Signal(list)
    pic=Signal(int,QImage)
    failed=Signal(str)
    def __init__(self,path):
        super().__init__();self.path=path
    def run(self):
        def tick(n):
            if self.isInterruptionRequested():raise Stop()
        try:
            length,_,stamp=hl.info(self.path,True)
            points=hl.cuts(self.path,None,tick)
            self.keylist.emit(points)
        except Stop:return
        except Exception as e:self.failed.emit(str(e));return
        try:
            with hl.media(hl.proxy(self.path,length,stamp)) as c:
                v=hl.video(c);v.thread_count=2
                for i in range(16):
                    tick(i)
                    c.seek(int((v.start_time or 0)+(i+.5)*v.duration/16),stream=v)
                    f=next(c.decode(video=0))
                    f=f.reformat(width=160,height=90,format='rgb24')
                    plane=f.planes[0]
                    self.pic.emit(i,QImage(bytes(plane),160,90,plane.line_size,QImage.Format_RGB888).copy())
        except Exception:pass
        try:
            from soundtrack import waveform
            self.wave.emit(waveform(self.path,tick))
        except Stop:pass
        except Exception:self.wave.emit([-1])

class Timeline(QWidget):
    def __init__(self,d):
        super().__init__();self.d=d;self.setFixedHeight(148);self.setMouseTracking(True)
        self.frames={};self.drag=None
        self.zoom=1.;self.offset=0.;self.peaks=None;self.pending=None
    def image(self,i,f):self.frames[i]=f;self.update()
    def wave(self,peaks):
        self.peaks=peaks;self.d.refresh()
    def px(self,t):return round((t-self.offset)*self.zoom/self.d.length*(self.width()-18))+9
    def point(self,e):
        return max(0,min(self.d.length,self.offset+(e.position().x()-9)*self.d.length/self.zoom/(self.width()-18)))
    def scale(self,k,t):
        old=self.zoom;self.zoom=max(1.,min(self.zoom*k,64.))
        self.offset=max(0,min(self.d.length*(1-1/self.zoom),t-(t-self.offset)*old/self.zoom))
        bar=self.d.pan;bar.blockSignals(True)
        bar.setRange(0,round(10000*(1-1/self.zoom)));bar.setPageStep(round(10000/self.zoom));bar.setValue(round(self.offset/self.d.length*10000))
        bar.setVisible(self.zoom>1);bar.blockSignals(False);self.d.zoomtext.setText(f'{self.zoom:g}×');self.update()
    def wheelEvent(self,e):
        self.scale(2 if e.angleDelta().y()>0 else .5,self.point(e));e.accept()
    def drawWave(self,p):
        d=self.d
        p.fillRect(8,97,self.width()-16,47,QColor('#0d151e'))
        if not self.peaks or self.peaks[0]<0:
            ink(p,12,pale)
            p.drawText(19,125,'Wczytuję dźwięk…' if self.peaks is None else 'Brak ścieżki audio' if not self.peaks else 'Nie udało się odczytać fali dźwięku.')
            return
        spans=d.mutes+([self.pending] if self.pending else [])
        for a,b in spans:p.fillRect(self.px(a),97,max(1,self.px(b)-self.px(a)),47,QColor('#502736'))
        dt=d.length/self.zoom/(self.width()-18)
        for x in range(9,self.width()-9,2):
            t=self.offset+(x-9)*dt;i=int(t/d.length*len(self.peaks));j=int((t+dt*2)/d.length*len(self.peaks))
            h=max(1,round(21*max(self.peaks[i:max(j,i+1)],default=0)))
            col='#ff7e88' if any(a<=t<b for a,b in spans) else mint if any(a<=t<b for a,b in d.parts) else '#526275'
            p.fillRect(x,120-h,1,2*h,QColor(col))
    def mouseDoubleClickEvent(self,e):
        if e.position().y()>=96:
            self.drag=None;self.pending=None;t=self.point(e);self.d.unmute(t)
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);d=self.d
        p.fillRect(self.rect(),QColor('#151f2c'))
        def frames():
            for i,f in self.frames.items():
                a=self.px(d.length*i/16);b=self.px(d.length*(i+1)/16)
                p.drawImage(QRect(a,27,b-a,62),f)
        frames();p.fillRect(8,27,self.width()-16,62,QColor(8,13,20,155))
        ink(p,11,pale)
        for i in range(9):
            t=self.offset+i*d.length/(self.zoom*8);x=self.px(t)
            p.drawText(max(8,min(x-24,self.width()-57)),17,clock(t))
        for i,(a,b) in enumerate(d.parts):
            left=self.px(a);right=self.px(b);rect=QRect(left,26,max(1,right-left),64)
            p.save();p.setClipRect(rect);frames();p.restore()
            co=QColor('#ffcf7e' if i==d.active else mint)
            p.setPen(QPen(co,2));p.drawRect(rect)
            for x in (left,right):p.fillRect(x-3,26,6,64,co);p.fillRect(x-1,52,2,12,QColor('#223239'))
        self.drawWave(p)
        for i,(a,b) in enumerate(d.mutes):
            l,r=self.px(a),self.px(b)
            c=QColor('#ffacaa' if i==d.audioIndex else '#f47081')
            p.setPen(QPen(c,2 if i==d.audioIndex else 1))
            p.drawRect(QRect(l,98,max(1,r-l),44))
            for x in (l,r):
                p.fillRect(x-2,98,5,45,c)
                p.fillRect(x,114,1,13,QColor('#441e2a'))
        if d.start is not None:p.fillRect(self.px(d.start)-1,22,3,77,QColor('#f6b856'))
        x=self.px(d.pos);p.fillRect(x,21,2,124,QColor('#ffffff'));p.fillRect(x-3,21,8,6,QColor('#ffffff'))
        p.end()
    def hit(self,e):
        if e.position().y()>=96 and self.peaks and self.peaks[0]>=0:
            x=e.position().x()
            for i,(a,b) in enumerate(self.d.mutes):
                l,r=self.px(a),self.px(b)
                if abs(l-x)<6 and abs(l-x)<=abs(r-x):return i,'sndL'
                if abs(r-x)<6:return i,'sndR'
                if l<x<r:return i,'sndMove'
            return -1,'mute'
        if not 24<=e.position().y()<=92:return (-1,'seek')
        x=e.position().x()
        for i,(a,b) in enumerate(self.d.parts):
            l,r=self.px(a),self.px(b)
            if abs(l-x)<6:return i,'left'
            if abs(r-x)<6:return i,'right'
            if l<x<r:return i,'move'
        return -1,'add'
    def mousePressEvent(self,e):
        d=self.d
        if not d.keys or e.button()!=Qt.LeftButton:return
        i,act=self.hit(e);pos=self.point(e);d.pause();d.seek(pos)
        d.audioFocus=e.position().y()>=96
        d.audioIndex=i if d.audioFocus else -1
        if not d.audioFocus:d.active=i
        self.drag=(i,act,pos,list(d.mutes if d.audioFocus else d.parts));d.refresh()
    def mouseMoveEvent(self,e):
        d=self.d
        if not self.drag:
            action=self.hit(e)[1];self.setCursor(Qt.SizeHorCursor if action in ('left','right','sndL','sndR') else Qt.OpenHandCursor if action in ('move','sndMove') else Qt.CrossCursor);return
        i,act,origin,old=self.drag;t=self.point(e);d.seek(t)
        if act=='seek':return
        if act=='mute':
            self.pending=tuple(sorted((origin,t)));self.update();return
        if act.startswith('snd'):
            a,b=old[i];lo=old[i-1][1] if i else 0
            hi=old[i+1][0] if i+1<len(old) else d.length
            if act=='sndL':a=max(lo,min(t,b-.05))
            elif act=='sndR':b=min(hi,max(t,a+.05))
            else:
                delta=max(lo-a,min(hi-b,t-origin));a+=delta;b+=delta
            d.mutes[i]=(a,b);d.monitorState();self.update();return
        parts=list(old)
        if act=='add':
            a,b=sorted([d.snap(origin),d.snap(t)])
            if b>a:parts.append((a,b))
        else:
            a,b=old[i]
            lo=old[i-1][1] if i>0 else 0
            hi=old[i+1][0] if i<len(old)-1 else d.length
            if act=='left':a=max(lo,d.snap(t))
            if act=='right':b=min(hi,d.snap(t))
            if act=='move':
                length=b-a
                a=max(lo,d.snap(min(a+t-origin,hi-length)))
                b=min(hi,d.snap(a+length))
            if b>a:parts[i]=(a,b)
        d.parts=parts;self.update()
    def mouseReleaseEvent(self,e):
        if not self.drag:return
        i,act,origin,old=self.drag;self.drag=None
        d=self.d
        if act=='mute':
            span=self.pending;self.pending=None
            if span and span[1]-span[0]>=.05:d.addmute(span)
            self.update();return
        if act.startswith('snd'):
            if old!=d.mutes:d.undo.append((list(d.parts),old))
            d.refresh();return
        if old!=d.parts:
            d.undo.append((old,list(d.mutes)));d.parts=d.normalize(d.parts)
            d.active=next((k for k,(a,b) in enumerate(d.parts) if a<=d.pos<=b),min(i,len(d.parts)-1))
        d.refresh()

class Editor(QDialog):
    def __init__(self,w,x,path):
        super().__init__(w)
        from ui import row,btn,label
        self.setWindowTitle('RUBICK Media   /   Edytuj ujęcia')
        sz=w.screen().availableGeometry()
        self.resize(min(sz.width()-32,1230),min(sz.height()-60,900));self.setMinimumSize(850,590)
        self.length=x['duration'];self.sizebytes=x['n'];self.keys=[];self.pos=0;self.start=None
        self.active=-1;self.audioIndex=-1;self.audioFocus=False;self.undo=[];self.parts=[];self.preview=-1;self.pl=None
        self.x=x;self.host=w;self.video=False
        self.mutes=[tuple(pair) for pair in x.get('mutes',[])]
        self.initial=json.loads(x['clip'].get('segments') or '[]')
        b=QVBoxLayout(self);b.setContentsMargins(14,10,14,10);b.setSpacing(6)
        self.status=label('Odczytuję klatki kluczowe…','tag')
        name=label(path.name,'meta');name.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        row(b,label('Edytuj ujęcia','brand'),(name,1),self.status)
        self.old=w.clipfile(x) if x['clip'].get('dest') else None
        self.destination=fields.field(w,x,new=not self.old);self.title=self.destination.title
        if self.old:
            self.destination.existing=self.old
            self.destination.folder.setText(str(self.old.parent))
            self.destination.name.setText(self.old.stem)
            self.destination.manual=True
            self.destination.updatePath()
        self.beforeParts=None
        b.addWidget(self.destination)
        self.screen=Screen();self.screen.clicked.connect(self.toggle)
        self.list=QListWidget();self.list.setFixedWidth(206);self.list.setStyleSheet('QListWidget{background:#141c26;border-radius:8px;padding:4px;} QListWidget::item{padding:9px 5px;} QListWidget::item:selected{background:#1d4740;color:#8cebd1;}');self.list.itemClicked.connect(lambda _:self.select())
        area=QHBoxLayout();b.addLayout(area,1);area.addWidget(self.screen,1);side=QVBoxLayout();area.addLayout(side);side.addWidget(label('WYBRANE UJĘCIA','tag'));side.addWidget(self.list,1)
        self.whole=btn('Zaznacz cały film',lambda:self.change([(0,self.length)]));side.addWidget(self.whole)
        self.loop=QCheckBox('Zapętl wybrane');side.addWidget(self.loop)
        self.allquiet=decorate(btn('Wycisz całość',lambda:self.change_audio([(0,self.length)],0)),'mute','Wycisz cały film w zapisywanym skrócie','#ff9da7')
        self.restore=decorate(btn('Przywróć fragment',self.dropmute),'sound','Przywróć dźwięk w wybranym czerwonym zakresie',mint)
        self.volume=QSlider(Qt.Horizontal);self.volume.setRange(0,100);self.volume.setValue(w.viewer.level);self.volume.setFixedWidth(78);self.pct=label(str(w.viewer.level)+'%','tag');self.pct.setFixedWidth(35)
        self.speaker=tool('sound','Wycisz tylko odsłuch',self.monitor)
        self.remute=decorate(btn('Przywróć całość',self.clear_mutes),'restoreall','Usuń wszystkie wyciszenia z osi dźwięku',mint)
        self.count=label('','meta');self.zoomtext=label('1×','tag')
        self.pan=QScrollBar(Qt.Horizontal);self.pan.hide()
        self.silent=False
        self.time=label(clock(0)+' / '+clock(self.length),'meta')
        self.back=tool('undo','Cofnij   ·   Ctrl+Z',self.revert)
        self.delete=decorate(btn('Usuń ujęcie',self.remove),'trash','Usuń tylko wybrane ujęcie obrazu   ·   Del','#ff9b94')
        self.see=btn('Odtwórz wybrane',self.selected)
        self.reset=decorate(btn('Wyczyść wszystkie ujęcia',lambda:self.change([])),'cross','Usuń wszystkie zaznaczenia obrazu. Wyciszenia pozostaną.')
        import stills
        self.camera=stills.button(self);stills.keys(self,self)
        row(b,self.camera,self.time,None,btn('Początek  I',self.begin),btn('Koniec  O',self.end),self.delete,self.back,self.reset,None,self.see).setSpacing(5)
        self.track=Timeline(self);b.addWidget(self.track)
        self.track.setFocusPolicy(Qt.ClickFocus);self.screen.setFocusPolicy(Qt.ClickFocus)
        b.addWidget(self.pan);self.pan.valueChanged.connect(self.panTo)
        row(b,label('Odsłuch','meta'),self.speaker,self.volume,self.pct,None,self.allquiet,self.restore,self.remute,self.count,None,label('Oś czasu','meta'),btn('−',lambda:self.track.scale(.5,self.pos)),self.zoomtext,btn('+',lambda:self.track.scale(2,self.pos))).setSpacing(6)
        self.note=label('Obraz wybierasz na miniaturach. Na fali zaznacz ciszę, przeciągnij jej środek lub krawędzie. Dwuklik przywraca dźwięk.','meta')
        self.note.setWordWrap(True);b.addWidget(self.note)
        self.save=btn('Zapisz nowy skrót',self.confirm,True)
        self.alternate=btn('Zapisz jako nowy…',self.saveAs)
        self.alternate.setVisible(bool(self.old))
        self.save.setAutoDefault(False)
        from panels import OriginalCheck
        self.copyCheck=OriginalCheck()
        self.copyCheck.configure(x['n'],x['original'],bool(x['dest']),bool(w.viewer.copy and not x['err'] and x['status']=='Sprawdzono'))
        self.copyCheck.setMinimumWidth(316)
        self.copyPath=QLineEdit(str(outputs.target(w,x,True)));self.copyPath.setReadOnly(bool(x['dest']));self.copyPath.setMinimumWidth(70)
        self.pickCopy=tool('folder','Wybierz folder na pełną kopię',self.changeFolder)
        self.pickCopy.setEnabled(not x['dest'])
        row(b,self.copyCheck,(self.copyPath,1),self.pickCopy,btn('Anuluj',self.reject),self.alternate,self.save).setSpacing(6)
        self.copyCheck.toggled.connect(self.output);self.copyPath.textChanged.connect(self.output)
        self.destination.changed.connect(self.output)
        self.baseline=self.metadata18()
        self.hotkeys=[]
        self.track.setFocusPolicy(Qt.StrongFocus)
        for f in self.findChildren(QLineEdit):
            f.installEventFilter(self);f.returnPressed.connect(self.track.setFocus)
        self.setStyleSheet('QPushButton{padding:4px 7px;}')
        for button in self.findChildren(QPushButton):button.setAutoDefault(False)
        for k,fn in [('I',self.begin),('O',self.end),('Space',self.toggle),('Delete',lambda:self.dropmute() if self.audioFocus else self.remove()),('Ctrl+Z',self.revert),('Left',lambda:self.seek(self.pos-1)),('Right',lambda:self.seek(self.pos+1))]:
            key=QShortcut(QKeySequence(k),self);key.activated.connect(fn);self.hotkeys.append(key)
        try:
            from PySide6.QtMultimedia import QMediaPlayer,QVideoSink,QAudioOutput
            pl=QMediaPlayer(self)
            if pl.isAvailable():
                self.pl=pl;self.sink=QVideoSink(self);pl.setVideoSink(self.sink)
                self.audio=QAudioOutput(self)
                self.canListen=not self.audio.device().isNull()
                if self.canListen:pl.setAudioOutput(self.audio)
                else:
                    self.volume.setDisabled(True);self.speaker.setDisabled(True)
                    self.speaker.setToolTip('Brak urządzenia odtwarzającego. Nadal możesz edytować i zapisywać dźwięk.')
                self.sink.videoFrameChanged.connect(self.frame)
                # Poll outside the FFmpeg seek callback. Changing audio under its lock can deadlock.
                self.video=True;self.player=pl
                self.audio.setVolume(self.volume.value()/100);self.volume.valueChanged.connect(self.levelChanged)
                self.noButtons=w.viewer.noButtons;self.hidePaused=w.viewer.hidePaused
                self.screen.add_controls(self);self.screen.editor=True
                pl.playbackStateChanged.connect(self.playstate)
                self.pulse=QTimer(self);self.pulse.timeout.connect(self.poll);self.pulse.start(18)
                pl.setSource(QUrl.fromLocalFile(str(path)));pl.pause()
        except ImportError:pass
        self.reader=Frames(path);self.reader.keylist.connect(self.ready);self.reader.pic.connect(self.track.image)
        self.reader.failed.connect(self.failure);self.reader.wave.connect(self.track.wave)
        self.track.setFocus();self.refresh();self.reader.start()
    def metadata18(self):
        f=self.destination
        return (self.title.text(),f.name.text(),f.folder.text(),self.copyCheck.isChecked(),self.copyPath.text(),tuple(self.mutes))
    def reject(self):
        if self.metadata18()!=self.baseline or (self.beforeParts is not None and tuple(self.parts)!=self.beforeParts):
            self.pause()
            q=QMessageBox(self);q.setWindowTitle('Niezapisane zmiany')
            q.setText('Zamknąć edytor bez zapisywania zmian?')
            q.setInformativeText('Utracisz zmiany wprowadzone od otwarcia edytora. Zapisane pliki pozostaną bez zmian.')
            back=q.addButton('Wróć do edycji',QMessageBox.RejectRole)
            lose=q.addButton('Odrzuć zmiany',QMessageBox.DestructiveRole)
            q.setDefaultButton(back);q.setEscapeButton(back);q.exec()
            if q.clickedButton()!=lose:return
        super().reject()
    def replacing(self):
        return bool(self.old and self.destination.path()==self.old)
    def saveAs(self):
        from PySide6.QtWidgets import QFileDialog
        f=self.destination
        if not self.replacing():
            f.manual=True;f.folder.setText(str(self.old.parent));f.name.setText(self.old.stem)
            return
        self.pause()
        try:
            proposed=workflow.vacant(self.old)
            path,_=QFileDialog.getSaveFileName(self,'Zachowaj obie wersje',str(proposed),'Film MP4 (*.mp4)',options=QFileDialog.DontConfirmOverwrite)
            if not path:return
            if not path.lower().endswith('.mp4'):path+='.mp4'
            new=outputs.destination(self.host.root,path,'.mp4')
            f.manual=True;f.folder.setText(str(new.parent));f.name.setText(new.stem)
            self.confirm()
        except (OSError,ValueError) as err:QMessageBox.warning(self,'Sprawdź nazwę',str(err))
    def eventFilter(self,o,e):
        if isinstance(o,QLineEdit) and e.type() in (QEvent.FocusIn,QEvent.FocusOut):
            for k in self.hotkeys:k.setEnabled(e.type()==QEvent.FocusOut)
        return super().eventFilter(o,e)
    def changeFolder(self):
        from PySide6.QtWidgets import QFileDialog
        p=Path(self.copyPath.text());folder=QFileDialog.getExistingDirectory(self,'Pełna kopia oryginału',str(p.parent))
        if folder:self.copyPath.setText(str(Path(folder)/p.name))
    def settings17(self):
        x=self.x;root=self.host.root;copy=self.copyCheck.isChecked()
        dest=self.destination.validate();original=x['outcopy']
        if not x['dest'] and copy:
            q=outputs.destination(root,self.copyPath.text(),Path(x['path']).suffix)
            if dest==q:raise ValueError('Podaj różne ścieżki skrótu i kopii.')
            original=outputs.relative(root,q)
        return dict(x,replace18=self.replacing(),review='keep',want=True,original=copy,outcopy=original,outclip=outputs.relative(root,dest),title=self.title.text().strip())
    def output(self,*_):
        self.copyCheck.setSizePolicy(QSizePolicy.Preferred if self.copyCheck.isChecked() else QSizePolicy.Expanding,QSizePolicy.Fixed)
        self.copyPath.setVisible(self.copyCheck.isChecked())
        self.pickCopy.setVisible(self.copyCheck.isChecked())
        self.copyPath.setToolTip(self.copyPath.text())
        if not self.copyCheck.isChecked():
            self.copyPath.hide()
        if self.old:
            same=self.replacing()
            self.save.setText('Zastąp poprzedni skrót' if same else 'Zapisz jako nowy')
            self.save.setToolTip('Po sprawdzeniu wyniku zastąpi poprzedni plik MP4.' if same else 'Poprzedni skrót zostanie na dysku.')
            self.alternate.setText('Zapisz jako nowy…' if same else 'Przywróć ścieżkę')
            self.alternate.setToolTip('Wybierz osobny plik MP4 i zachowaj poprzedni.' if same else 'Wróć do nazwy i folderu poprzedniego skrótu.')
            self.alternate.setEnabled(not same or bool(self.parts and (sum(b-a for a,b in self.parts)<self.length-.25 or self.mutes)))
        self.save.setEnabled(not self.destination.error and bool(self.parts and (sum(b-a for a,b in self.parts)<self.length-.25 or self.mutes)))
    def confirm(self):
        try:self.settings17()
        except (ValueError,OSError) as e:QMessageBox.warning(self,'Sprawdź zapis',str(e));return
        self.accept()
    def panTo(self,n):
        self.track.offset=n*self.length/10000;self.track.update()
    def playstate(self,*_):
        playing=self.pl.isPlaying()
        self.screen.reveal()
        self.see.setText('Zatrzymaj' if self.preview>=0 else 'Odtwórz wybrane')
        self.see.setToolTip('Zatrzymaj i wróć do początku pierwszego ujęcia' if self.preview>=0 else 'Odtwórz tylko zaznaczone ujęcia')
        self.see.setIcon(ico('stop','#ff919d') if self.preview>=0 else ico('play',mint))
    def levelChanged(self,n):
        self.silent=False;self.audio.setVolume(n/100);self.host.viewer.volumeChange(n);self.monitorState()
    def monitor(self):
        self.silent=not self.silent;self.monitorState()
    def monitorState(self):
        if not self.pl:return
        quiet=self.silent or any(a<=self.pos<b for a,b in self.mutes)
        self.pct.setText(str(0 if quiet else self.volume.value())+'%')
        if getattr(self,'lastQuiet',None)==quiet:return
        self.lastQuiet=quiet
        if self.canListen:self.audio.setMuted(quiet)
        self.speaker.setIcon(ico('mute' if quiet else 'sound','#ff858d' if quiet else pale))
    def poll(self):
        if self.pl.isPlaying():
            self.position(self.pl.position())
        elif self.preview>=0 and self.pl.mediaStatus()==self.pl.MediaStatus.EndOfMedia:
            self.position(round(self.length*1000))
    def dropmute(self):
        i=self.audioIndex
        if 0<=i<len(self.mutes):self.change_audio(self.mutes[:i]+self.mutes[i+1:])
    def change_audio(self,spans,selected=-1):
        if spans==self.mutes:return
        self.audioIndex=selected;self.audioFocus=True
        self.pause();self.undo.append((list(self.parts),list(self.mutes)));self.mutes=spans;self.refresh()
    def addmute(self,span):
        result=[]
        for a,b in sorted(self.mutes+[span]):
            if result and result[-1][1]>=a:result[-1]=(result[-1][0],max(result[-1][1],b))
            else:result.append((a,b))
        self.change_audio(result,next(i for i,(a,b) in enumerate(result) if a<=span[0] and b>=span[1]))
    def unmute(self,t):
        other=[(a,b) for a,b in self.mutes if not a<=t<=b]
        if other!=self.mutes:self.change_audio(other)
    def clear_mutes(self):
        if self.mutes:self.change_audio([])
    def halt(self):
        self.pause();self.seek(self.parts[0][0] if self.parts else 0)
    def failure(self,msg):
        self.note.setText(msg);self.status.setText('Nie można edytować')
    def ready(self,keys):
        self.keys=keys;self.length=keys[-1]
        self.parts=self.normalize(self.initial);self.beforeParts=tuple(self.parts);self.refresh()
    def normalize(self,parts):
        out=[]
        for a,b in sorted(parts):
            a=self.snap(a);b=self.snap(b)
            if b<=a:continue
            if out and a<=out[-1][1]:out[-1]=(out[-1][0],max(out[-1][1],b))
            else:out.append((a,b))
        return out
    def snap(self,t):
        i=bisect.bisect_left(self.keys,t)
        return min(self.keys[max(0,i-1):i+1],key=lambda x:abs(t-x))
    def refresh(self):
        self.output();self.monitorState();self.playstate() if self.pl else None
        self.remute.setEnabled(bool(self.mutes))
        self.restore.setEnabled(0<=self.audioIndex<len(self.mutes))
        self.allquiet.setEnabled(bool(self.keys and self.track.peaks and self.track.peaks[0]>=0 and self.mutes!=[(0,self.length)]))
        self.count.setText(f'Cisza ×{len(self.mutes)}  ·  AAC' if self.mutes else '')
        self.count.setToolTip('Wyciszenia dotyczą zapisu. Głośność odsłuchu nie zmienia pliku.')
        self.list.clear()
        for i,(a,b) in enumerate(self.parts,1):self.list.addItem(f'{i:02}     {clock(a)}  –  {clock(b)}')
        if not self.parts:self.list.addItem('Zaznacz ujęcia na osi')
        self.list.setCurrentRow(self.active)
        length=sum(b-a for a,b in self.parts)
        if self.keys:self.status.setText('Wybrano   '+clock(length)+' / '+clock(self.length)+'    ·    ok. '+human(int(self.sizebytes*length/self.length)))
        self.whole.setEnabled(bool(self.keys))
        self.save.setToolTip('Wybierz ujęcia lub zaznacz cały film i dodaj wyciszenie. Pełną kopię zapiszesz z katalogu.')
        self.delete.setEnabled(0<=self.active<len(self.parts));self.back.setEnabled(bool(self.undo));self.reset.setEnabled(bool(self.parts))
        self.see.setEnabled(bool(self.parts and self.pl));self.track.update()
    def select(self):
        if not self.parts:return
        self.audioFocus=False;self.audioIndex=-1;self.active=self.list.currentRow();self.pause();self.seek(self.parts[self.active][0]);self.refresh()
    def change(self,parts):
        if not self.keys:return
        self.pause();self.undo.append((list(self.parts),list(self.mutes)));self.parts=self.normalize(parts);self.active=-1;self.audioIndex=-1;self.audioFocus=False;self.start=None;self.refresh()
    def begin(self):
        if self.keys:self.start=self.snap(self.pos);self.track.update()
    def end(self):
        if self.start!=None and self.snap(self.pos)>self.start:self.change(self.parts+[(self.start,self.pos)])
    def remove(self):
        if 0<=self.active<len(self.parts):self.change(self.parts[:self.active]+self.parts[self.active+1:])
    def revert(self):
        if self.undo:
            self.pause();self.parts,self.mutes=self.undo.pop();self.active=-1;self.audioIndex=-1;self.audioFocus=False;self.start=None;self.refresh()
    def frame(self,v):
        import stills
        stills.render(self,v)
    def seek(self,t):
        self.pinned=False
        t=max(0,min(t,self.length))
        self.pos=t;self.time.setText(clock(t)+' / '+clock(self.length));self.track.update();self.monitorState()
        if self.pl:self.pl.setPosition(round(t*1000))
    def position(self,ms):
        self.pos=ms/1000;self.monitorState()
        if self.track.zoom>1 and self.pl.isPlaying() and not self.track.drag and not self.track.offset<=self.pos<=self.track.offset+self.length/self.track.zoom:
            self.pan.setValue(round(10000*self.pos/self.length))
        self.time.setText(clock(self.pos)+' / '+clock(self.length));self.track.update()
        if self.preview>=0 and self.pos>=self.parts[self.preview][1]-.015:
            self.preview+=1
            if self.preview<len(self.parts):self.seek(self.parts[self.preview][0])
            elif self.loop.isChecked():self.preview=0;self.seek(self.parts[0][0]);self.pl.play();self.playstate()
            else:self.halt()
    def selected(self):
        if not self.parts or not self.pl:return
        if self.preview>=0:self.halt();return
        self.pause();self.preview=0;self.seek(self.parts[0][0]);self.pl.play();self.playstate()
    def pause(self):
        self.preview=-1
        if self.pl:self.pl.pause();self.playstate()
    def toggle(self):
        if self.pl:
            if self.pl.isPlaying():self.pl.pause()
            else:self.pl.play()
    def shutdown(self):
        if self.pl:self.pulse.stop();self.preview=-1
        self.reader.requestInterruption();self.reader.wait()
        if self.pl:self.pl.stop();self.pl.setSource(QUrl())
