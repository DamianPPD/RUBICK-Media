# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DamianPPD
from PySide6.QtWidgets import QHBoxLayout,QPushButton
from design import ico,decorate,tool,marks,typ,mint,pale,Scrubber
from PySide6.QtCore import Qt, QUrl, QTimer, Signal, QSize, QThreadPool, QObject, QRunnable
from PySide6.QtGui import QImage, QImageReader, QPainter, QColor, QFont
from PySide6.QtWidgets import QWidget,QSlider,QVBoxLayout,QSizePolicy,QCheckBox,QFrame
from pathlib import Path
from panels import OriginalCheck,Stripe,Drawer,tag,smallIcon
from handbook import preferences
import os

class Screen(QWidget):
    clicked=Signal()
    def __init__(self):
        super().__init__()
        self.img=QImage()
        self.msg='Wybierz nagranie'
        self.setMinimumHeight(100)
        self.setCursor(Qt.PointingHandCursor)
    doubled=Signal()
    def mouseReleaseEvent(self,e):
        if e.button()!=Qt.LeftButton:return
        if getattr(self,'doubledNow',False):self.doubledNow=False;return
        if not hasattr(self,'clickWait'):
            self.clickWait=QTimer(self);self.clickWait.setSingleShot(True);self.clickWait.timeout.connect(self.clicked.emit)
        self.clickWait.start(250)
    def mouseDoubleClickEvent(self,e):
        if e.button()==Qt.LeftButton:
            if hasattr(self,'clickWait'):self.clickWait.stop()
            self.doubledNow=True;self.doubled.emit()
    def add_controls(self,viewer):
        from PySide6.QtWidgets import QGraphicsOpacityEffect
        from PySide6.QtCore import QPropertyAnimation,QEasingCurve
        self.host=viewer;self.setMouseTracking(True)
        self.overlay=QFrame(self);self.overlay.setObjectName('overlay')
        self.overlay.setStyleSheet("""
            QFrame#overlay{background:transparent;}
            QFrame#overlay QPushButton {border:1px solid rgba(255,255,255,52);background:rgba(6,13,22,157);padding:0px;min-height:0px;}
            QFrame#overlay QPushButton:enabled:hover {background:rgba(20,66,63,224);border:1px solid #6be6c5;}
            QFrame#overlay QPushButton:pressed {background:rgba(9,34,32,225);}
        """)
        self.effect=QGraphicsOpacityEffect(self.overlay);self.overlay.setGraphicsEffect(self.effect)
        self.anim=QPropertyAnimation(self.effect,b'opacity',self)
        self.anim.setDuration(155);self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.finished.connect(lambda:self.overlay.hide() if self.effect.opacity()<=0.01 else None)
        self.overlay.hide();self.effect.setOpacity(0)
        self.fade=QTimer(self);self.fade.setSingleShot(True);self.fade.timeout.connect(self.rest)
        self.etc=[]
        for key,title,fn in [('back10','Cofnij o 10 sekund',lambda:self.jump(-10)),('play','Odtwórz lub wstrzymaj',viewer.toggle),('forward10','Przewiń o 10 sekund',lambda:self.jump(10))]:
            button=QPushButton(self.overlay);button.setIcon(ico(key,'#f8fffe'));button.setToolTip(title);button.setAccessibleName(title)
            button.setFocusPolicy(Qt.NoFocus);button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(lambda _,fn=fn:(fn(),self.reveal()))
            button.installEventFilter(self);self.etc.append(button)
        self.center=self.etc[1];self.overlay.setMouseTracking(True);self.overlay.installEventFilter(self);self.position_buttons()
    def eventFilter(self,o,e):
        from PySide6.QtCore import QEvent
        if e.type() in (QEvent.MouseMove,QEvent.Enter):
            self.reveal()
            if self.host.host.big:self.host.host.cinema.wake()
        return False
    def jump(self,d):
        v=self.host
        if v.video:
            t=min(max(v.player.position()+d*1000,0),v.player.duration())
            if getattr(self,'editor',False):v.pause();v.seek(t/1000)
            else:v.seek(t)
    def position_buttons(self):
        big=self.width()>=730 and self.height()>=390
        short=self.width()<340 or self.height()<190
        outer,inner,gap=(54,78,19) if big else (35,46,9) if short else (43,59,13)
        width=2*outer+inner+2*gap
        self.overlay.setGeometry((self.width()-width)//2,(self.height()-inner)//2,width,inner)
        for i,button in enumerate(self.etc):
            n=inner if i==1 else outer
            button.setGeometry([0,outer+gap,width-outer][i],(inner-n)//2,n,n)
            sz=round(n*(.48 if i==1 else .6));button.setIconSize(QSize(sz,sz))
            button.setStyleSheet('border-radius:'+str(n//2)+'px;')
    def transition(self,alpha):
        if alpha>0:self.overlay.show();self.overlay.raise_()
        if self.anim.state()==self.anim.State.Running and self.anim.endValue()==alpha:return
        self.anim.stop()
        if self.effect.opacity()==alpha:
            if not alpha:self.overlay.hide()
            return
        self.anim.setStartValue(self.effect.opacity());self.anim.setEndValue(alpha);self.anim.start()
    def conceal(self):
        if hasattr(self,'overlay'):
            self.anim.stop();self.fade.stop();self.effect.setOpacity(0);self.overlay.hide()
    def reveal(self):
        v=self.host
        if not v.video or v.noButtons or self.img.isNull():
            self.conceal();return
        self.center.setIcon(ico('pause' if v.player.isPlaying() else 'play','#f8fffe'))
        self.transition(1.0);self.fade.start(2000)
    def rest(self):
        if self.host.video and (self.host.player.isPlaying() or self.host.hidePaused):
            self.transition(0.0)
    def resizeEvent(self,e):
        if hasattr(self,'overlay'):self.position_buttons()
    def mouseMoveEvent(self,e):
        if hasattr(self,'overlay'):self.reveal()
    def showImage(self,img=QImage(),msg=''):
        first=self.img.isNull()
        self.img,self.msg=img,msg
        if hasattr(self,'overlay'):
            if img.isNull():self.conceal()
            elif first:self.reveal()
        self.update()
    def paintEvent(self,e):
        p=QPainter(self)
        p.fillRect(self.rect(),QColor('#03060a'))
        if self.img.isNull():
            p.setPen(QColor('#a4b7ca'))
            p.drawText(self.rect().adjusted(10,6,-10,-6),Qt.AlignCenter|Qt.TextWordWrap,self.msg)
        else:
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            size=self.img.size().scaled(self.size(),Qt.KeepAspectRatio)
            box=self.rect();box.setSize(size);box.moveCenter(self.rect().center())
            p.drawImage(box,self.img)
        p.end()

import fields,outputs
from engine import human
class Viewer(QFrame):
    levelChanged=Signal()
    def __init__(self,owner,btn,label,row,pretty):
        super().__init__()
        self.setObjectName('card')
        self.host=owner;self.pretty=pretty;self.player=None;self.backend=''
        self.current=None;self.mode='original';self.source=self.cut=None
        self.serial=0
        self.setMinimumWidth(284)
        b=QVBoxLayout(self);b.setContentsMargins(11,10,11,11);b.setSpacing(6)
        self.name=label('Podgląd','title')
        self.name.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.full=tool('full','Pełny ekran   ·   F',owner.fullscreen)
        self.rename=tool('edit','Tytuł skrótu   ·   F2',owner.titlebox)
        self.external=tool('open','Otwórz w programie systemowym   ·   Enter',self.open)

        row(b,(self.name,1),self.rename,self.external).setSpacing(1)
        self.orig=btn('Oryginał',lambda:self.load('original',self.autostart or bool(self.player and self.player.isPlaying())))
        self.clip=btn('Skrót',lambda:self.load('clip',self.autostart or bool(self.player and self.player.isPlaying())))
        self.edit=decorate(btn('Ujęcia',owner.edit),'edit','Edytuj ujęcia',mint)
        self.switchbox=QFrame();self.switchbox.setObjectName('modeBox')
        self.switchbox.setStyleSheet('QFrame#modeBox{border:0;background:#111a24;border-radius:6px;} QPushButton{border:none;border-bottom:2px solid transparent;border-radius:0;background:transparent;color:#9eb3c9;padding:5px 2px;} QPushButton#nav{border-bottom:2px solid #5ae1c0;color:#ebfaf8;} QPushButton:enabled:hover{background:#213142;} QPushButton:disabled{color:#79889a;}')
        self.orig.setToolTip('Przełącz podgląd na oryginał');self.clip.setToolTip('Przełącz podgląd na skrót')
        mode=QHBoxLayout(self.switchbox);mode.setContentsMargins(2,2,2,2);mode.setSpacing(2)
        self.modeLabel=tag('  PODGLĄD  ');self.modeLabel.setStyleSheet('font-size:10px;letter-spacing:1px;color:#99aec4')
        mode.addWidget(self.modeLabel);mode.addWidget(self.orig,1);mode.addWidget(self.clip,1)
        self.edit.setText('Edytuj ujęcia')
        row(b,(self.switchbox,1),self.edit).setSpacing(10)
        self.helper=tag('','tag');b.addWidget(self.helper)
        self.helper.setWordWrap(True)
        self.noButtons=False;self.hidePaused=False
        self.screen=Screen();self.screen.add_controls(self);self.screen.clicked.connect(self.toggle)
        self.screen.doubled.connect(owner.fullscreen)
        b.addWidget(self.screen,5)
        self.slider=Scrubber(Qt.Horizontal)
        self.slider.setRange(0,0)
        self.slider.sliderMoved.connect(self.seek)
        self.slider.sliderReleased.connect(lambda:self.seek(self.slider.value()))
        b.addWidget(self.slider)
        self.previous=tool('prev','Poprzedni   ·   ←',lambda:owner.step(-1))
        self.next=tool('next','Następny   ·   →',lambda:owner.step(1))
        self.play=tool('play','Odtwórz lub wstrzymaj   ·   Spacja',self.toggle,mint)
        self.play.setIconSize(QSize(22,22))
        self.sound=tool('sound','Wycisz lub włącz dźwięk   ·   M',self.mute)
        self.time=label('00:00 / 00:00','meta')
        self.speed=btn('1×',self.rate);self.speed.setToolTip('Zmień prędkość odtwarzania')
        self.speed.setFixedWidth(49);self.speed.setStyleSheet('padding:3px;')
        self.speedval=1
        self.level=max(0,min(100,preferences().value('level17',85,type=int)))
        import stills
        self.camera=stills.button(self)
        self.volume=fields.Volume(self)
        row(b,self.previous,self.play,self.next,None,self.time,None,self.speed,self.sound,self.volume,self.camera,self.full).setSpacing(1)
        self.auto=QCheckBox('Odtwarzaj kolejne skróty');self.auto.setChecked(False)
        self.auto.setStyleSheet('padding:1px;color:#afc1d2;font-size:12px;')
        b.addWidget(self.auto)
        self.properties=label('','meta');self.info=label('','meta')
        self.propsPanel=QFrame();self.propsPanel.setObjectName('assessment')
        self.propsPanel.setStyleSheet('QFrame#assessment{background:#161f2a;border-top:1px solid #354354;}')
        choices=QVBoxLayout(self.propsPanel);choices.setSpacing(6);choices.setContentsMargins(2,7,2,0)
        b.addWidget(self.propsPanel)
        title=tag('Ocena materiału');title.setStyleSheet('color:#a7b6c8;font-size:13px;font-weight:600;')
        choices.addWidget(title)
        self.decisions={};r=QHBoxLayout();r.setSpacing(5);choices.addLayout(r)
        for i,k in enumerate(marks,1):
            t,ic,co,bg=marks[k]
            z=decorate(QPushButton(t),ic,t+'   ·   '+str(i),co)
            z.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed);z.setFixedHeight(32);z.setCheckable(True)
            z.setStyleSheet('QPushButton{padding:1px;min-height:28px;font-size:12px;border:1px solid #394758;background:#121923;border-radius:6px;} QPushButton:checked{background:'+bg+';border:1px solid '+co+';color:'+co+';font-weight:600;} QPushButton:enabled:hover{border-color:'+co+';}')
            z.clicked.connect(lambda on,k=k:owner.mark(k if on else '',retain=True))
            self.decisions[k]=z;r.addWidget(z,1)
        self.destination=QFrame();self.destination.setObjectName('savePane')
        self.destination.setStyleSheet('QFrame#savePane{background:#121c29;border:1px solid #30445e;border-radius:8px;}')
        save=QVBoxLayout(self.destination);save.setContentsMargins(8,6,8,7);save.setSpacing(6)
        self.gap=QWidget();self.gap.setFixedHeight(5);b.addWidget(self.gap)
        b.addWidget(self.destination);self.destination.setFixedHeight(86)
        r=QHBoxLayout();r.setSpacing(6);save.addLayout(r)
        self.saveIcon=smallIcon('save','#9ec9ff',17);r.addWidget(self.saveIcon)
        self.saveTitle=tag('Zapis materiału');self.saveTitle.setStyleSheet('font-size:13px;font-weight:600;color:#9ec9ff;')
        r.addWidget(self.saveTitle);r.addStretch()
        r.addWidget(smallIcon('cut',mint,16))
        self.clipLabel=tag('Skrót MP4');r.addWidget(self.clipLabel)
        self.saveOriginal=OriginalCheck();self.saveOriginal.clicked.connect(owner.requestcopy);save.addWidget(self.saveOriginal)
        self.drawer=Drawer(self);b.addWidget(self.drawer)
        try:
            from PySide6.QtMultimedia import QMediaPlayer,QVideoSink,QAudioOutput
            pl=QMediaPlayer(self)
            if pl.isAvailable():
                self.sink=QVideoSink(self);pl.setVideoSink(self.sink)
                self.sink.videoFrameChanged.connect(self.frame)
                self.audio=QAudioOutput(self);self.audio.setVolume(self.level/100)
                if self.level==0:self.audio.setMuted(True);self.sound.setIcon(ico("mute"));self.volume.sync()
                if not self.audio.device().isNull():pl.setAudioOutput(self.audio)
                pl.positionChanged.connect(self.position)
                pl.durationChanged.connect(lambda t:(self.slider.setMaximum(max(0,t)),self.position(pl.position())))
                pl.playbackStateChanged.connect(self.state)
                pl.mediaStatusChanged.connect(self.status)
                pl.errorOccurred.connect(self.error)
                self.player=pl
        except Exception as e:self.backend=str(e)
        self.bind(None)
        self.settings(True)
        self.auto.toggled.connect(self.chain)
    def chain(self,on):
        from handbook import preferences
        preferences().setValue('next',on)
    def settings(self,initial=False):
        from handbook import flag
        self.autostart=flag('start')
        self.auto.setChecked(flag('next'))
        self.noButtons=flag('hide');self.hidePaused=flag('still')
        if initial and self.player and flag('quiet'):
            self.audio.setMuted(True);self.sound.setIcon(ico('mute'));self.levelChanged.emit()
        self.screen.reveal()
    def frame(self,v):
        import stills
        stills.render(self,v)
    def error(self,*args):
        if self.video:self.screen.showImage(msg='Brak podglądu. Użyj „Otwórz plik”.')
    def state(self,*args):
        self.screen.reveal()
        self.play.setIcon(ico('pause' if self.player.isPlaying() else 'play',mint))
    def status(self,st):
        if st==self.player.MediaStatus.EndOfMedia and self.mode=='clip' and self.auto.isChecked():
            s=self.serial
            QTimer.singleShot(0,lambda:self.host.step(1,True) if self.serial==s else None)
    def position(self,t):
        if not self.slider.isSliderDown():self.slider.setValue(t)
        elapsed=self.pretty(t/1000);total=self.pretty(self.slider.maximum()/1000)
        self.time.setText(elapsed if self.width()<390 or self.width()<450 and len(total)>5 else elapsed+' / '+total)
        self.time.setToolTip(elapsed+' / '+total)
    def seek(self,t):
        self.pinned=False
        if self.player and self.video:self.player.setPosition(t)
    def volumeChange(self,n):
        self.level=n;preferences().setValue('level17',n)
        if self.player:
            self.audio.setVolume(n/100);self.audio.setMuted(n==0)
            self.sound.setIcon(ico('mute' if n==0 else 'sound'))
        self.levelChanged.emit()
    def mute(self):
        if not self.video:return
        if self.level==0:self.volumeChange(50);return
        self.audio.setMuted(not self.audio.isMuted());self.levelChanged.emit()
        self.sound.setIcon(ico('mute' if self.audio.isMuted() else 'sound'))
    def rate(self):
        if not self.video:return
        vals=[1,1.5,2,0.5]
        self.speedval=vals[(vals.index(self.speedval)+1)%len(vals)]
        self.player.setPlaybackRate(self.speedval);self.speed.setText(str(self.speedval).replace('.',',')+'×')
    def stylepick(self):
        x=self.current;film=bool(x and x['kind']=='Filmy')
        usable=bool(x and x['kind']!='Pomocnicze')
        self.rename.hide()
        self.propsPanel.setVisible(usable);self.destination.setVisible(film);self.gap.setVisible(film)
        idle=not self.host.worker
        self.edit.setEnabled(bool(self.source and film and self.source.suffix.lower() in ('.mp4','.mov','.m4v') and x['duration'] and idle))
        for k,z in self.decisions.items():
            z.setEnabled(bool(usable and idle));z.setChecked(bool(x and x['review']==k))
            z.setText(marks[k][0] if self.width()>405 else {'reject':'Odrzuć','keep':'Zachowaj','later':'Oceń'}[k])
            z.setIconSize(QSize(16,16) if self.width()>360 else QSize(0,0))
        if not film:return
        z=x['clip'];ready=bool(z.get('dest'));full=bool(x['dest'])
        ok=bool(self.cut and not z.get('error'))
        import highlights
        if ready:msg='Zapisany' if ok else 'Sprawdź plik'
        elif z.get('error'):msg='Błąd'
        elif not highlights.supports(x):msg='Inny format'
        elif x['short']:msg='Tylko ręcznie'
        elif x.get('want'):msg='Do utworzenia'
        elif x.get('original'):msg='Tylko kopia'
        else:msg='Brak'
        self.clipLabel.setText('Skrót MP4   ·   '+msg)
        self.clipLabel.setToolTip('Automatyczne skróty wymagają co najmniej 10 s nagrania.' if msg=='Tylko ręcznie' else 'Ten format nie obsługuje skrótów.' if msg=='Inny format' else 'Nazwę i folder skrótu zmienisz w sekcji „Pliki i lokalizacja” lub klawiszem F2.')
        tone=mint if ok else '#efc479' if ready or z.get('error') else pale
        self.clipLabel.setStyleSheet('color:'+tone+';font-size:12px;')
        self.saveOriginal.configure(x['n'],x.get('original'),full,bool(self.copy and not x['err'] and x['status']=='Sprawdzono'),idle)
        for pen in self.drawer.edits:pen.setEnabled(idle)
    def compact17(self):
        width=self.width()
        self.layout().setSpacing(2 if self.height()<575 else 6)
        self.gap.setFixedHeight(8 if self.height()<575 else 0)
        self.screen.setMinimumHeight(55 if self.height()<575 else 85)
        self.saveIcon.setVisible(width>=386);self.saveTitle.setVisible(width>=360)
        self.modeLabel.setVisible(width>=435)
        self.previous.setVisible(width>=365);self.next.setVisible(width>=365)
        self.volume.slider.setFixedWidth(74 if width>=466 else 47)
        self.volume.slider.setVisible(True)
        if width<355:self.volume.slider.setFixedWidth(37)
        self.volume.setVisible(bool(self.video))
        self.speed.setVisible(width>=493 and self.video)
        if self.current and self.current['kind']=='Filmy':
            x=self.current
            self.orig.setText(('Kopia' if self.copy and not self.source else 'Oryginał')+('  '+self.pretty(x['duration']) if width>=490 else ''))
            self.clip.setText(('Skrót'+('  '+self.pretty(x['clip']['seconds']) if width>=490 else '')) if self.cut else 'Brak skrótu' if width>360 else 'Brak')
    def resizeEvent(self,e):
        super().resizeEvent(e)
        if hasattr(self,'decisions'):
            self.speed.setVisible(self.width()>=372 and self.video)
            self.position(self.slider.value());self.stylepick();self.compact17();self.drawer.reflow()
    def pause(self):
        if self.player and self.player.isPlaying():self.player.pause()
    def clear(self):
        self.serial+=1;self.video=False;self.pinned=False;self.frame_us=0
        if self.player:
            self.player.stop();self.player.setSource(QUrl())
        self.screen.showImage(msg='Wybierz nagranie')
        self.slider.setRange(0,0);self.position(0)
    def bind(self,x,clip=False,play=False):
        self.current=x
        self.source=self.cut=self.copy=None
        if x:
            import trips
            self.source=trips.by_row(self.host.c,x)
            self.cut=self.host.clipfile(x)
            try:
                from engine import archive_path
                if x['dest']:
                    from engine import Engine
                    p=Engine(self.host.root,self.host.c).locate(x)
                    if p.is_file():self.copy=p
            except (OSError,ValueError):pass
        self.orig.setEnabled(bool(self.source or self.copy))
        self.orig.setText('Kopia' if self.copy and not self.source else 'Oryginał')
        self.clip.setEnabled(bool(self.cut))
        self.stylepick()

        self.name.setText((x.get('title') or Path(x['path']).name) if x else 'Podgląd')
        self.name.setToolTip(x['path'] if x else '')
        self.load('clip' if self.cut and (clip or not (self.source or self.copy)) else 'original',play)
    def load(self,mode,play):
        self.clear()
        self.mode=mode
        for button,active in [(self.orig,mode=='original'),(self.clip,mode=='clip')]:
            button.setObjectName('nav' if active else 'light')
            button.style().unpolish(button);button.style().polish(button)
        x=self.current
        p=self.path=self.cut if mode=='clip' else self.source or self.copy
        self.external.setEnabled(bool(p))
        self.info.setText('')
        self.properties.clear();self.properties.setVisible(False)
        aux=bool(x and x['kind']=='Pomocnicze')
        proxy=bool(aux and Path(x['path']).suffix.lower() in ('.lrv','.lrf'))
        self.helper.setVisible(aux)
        if aux:self.helper.setText(typ(x)+'    /    '+('Film podglądowy · oryginał znajdziesz wśród filmów' if proxy else 'Plik pomocniczy · otwórz w programie systemowym'))
        if x:
            from engine import human
            if mode=='clip':
                import json
                z=x['clip']
                self.info.setText('Skrót   ·   '+human(z['size'])+'   ·   Ujęcia  '+str(len(json.loads(z['segments'])))+'\n'+('Bez pełnej kopii' if not self.copy else 'Zapisano także pełną kopię'))
            else:
                self.info.setText(human(x['n'])+'   ·   '+(x['day'] or 'Bez daty')+'   ·   '+x['kind']+'\n'+('Źródło niedostępne' if not self.source else 'Pełna kopia w archiwum' if self.copy else 'Bez pełnej kopii'))
            self.info.setText((typ(x)+'    ·    '+self.info.text().replace('   ·   '+x['kind'],'')) if mode=='original' else 'Film · MP4    ·    '+self.info.text())
            self.info.setToolTip(str(p or x['path']))
            if not p:self.screen.showImage(msg='Plik niedostępny. Podłącz dysk lub sprawdź źródło.')
            elif x['kind']=='Zdjęcia' or p.suffix.lower()=='.thm':
                rd=QImageReader(str(p));rd.setAutoTransform(True)
                if rd.size().width()>2200:rd.setScaledSize(rd.size().scaled(2200,1600,Qt.KeepAspectRatio))
                self.screen.showImage(rd.read(),'Użyj „Otwórz plik”.')
            elif (x['kind']=='Filmy' or proxy) and self.player:
                try:
                    import highlights
                    with highlights.media(p) as meta:
                        v=meta.streams.video[0];a=meta.streams.audio
                        description=f'{v.width} × {v.height}  ·  {float(v.average_rate or 0):g} fps  ·  {v.codec_context.name.upper()}  ·  '+(a[0].codec_context.name.upper() if a else 'Bez audio')
                        if x.get('title'):description=Path(x['path']).name+'   ·   '+description
                        self.properties.setText(description);self.properties.setToolTip(description)
                except Exception:pass
                self.video=True;self.screen.showImage(msg='Odtwórz')
                self.player.setSource(QUrl.fromLocalFile(str(p)))
                if play:self.player.play()
                else:self.player.pause()
            else:self.screen.showImage(msg='Otwórz plik przyciskiem w prawym górnym rogu.')
        for w in [self.play,self.slider,self.sound,self.speed]:w.setEnabled(self.video)
        self.full.setEnabled(bool(p and x and x['kind']!='Pomocnicze'))
        self.speed.setVisible(self.width()>=372 and self.video)
        for ctrl in [self.slider,self.sound,self.play,self.time]:ctrl.setVisible(bool(self.video))
        self.full.setVisible(not aux);self.camera.setVisible(bool(self.video and not aux))
        self.slider.ranges=[]
        if x and mode=='original' and x['duration'] and x['clip'].get('segments'):
            import json
            self.slider.ranges=[(a/x['duration'],b/x['duration']) for a,b in json.loads(x['clip']['segments'])]
        self.slider.setToolTip('Miętowe odcinki pokazują ujęcia zachowane w skrócie.' if self.slider.ranges else 'Przewijanie')
        self.slider.update()
        self.switchbox.setVisible(bool(x and x['kind']=='Filmy'))
        self.edit.setVisible(bool(x and x['kind']=='Filmy'))
        self.auto.setVisible(bool(x and self.mode=='clip'))
        self.compact17();self.drawer.fill()
        if self.video:self.player.setPlaybackRate(self.speedval)
    def toggle(self):
        if self.video:
            if self.player.isPlaying():self.player.pause()
            else:self.player.play()
    def compareBoth(self):
        self.pause();self.host.compare(self.current)
    def open(self):
        if self.path:self.pause();self.host.openpath(self.path)
    def folder(self):
        p=self.cut if self.mode=='clip' else self.copy
        if p or self.cut or self.copy:self.host.reveal(p or self.cut or self.copy)

class ThumbSignals(QObject):
    done=Signal(str,QImage)
class Thumbnail(QRunnable):
    def __init__(self,key,path,kind,signals):
        super().__init__()
        self.key,self.path,self.kind,self.signals=key,path,kind,signals
    def run(self):
        img=QImage()
        try:
            if self.kind=='Filmy':
                import av
                with av.open(self.path,mode='r',options={'enable_drefs':'0','use_absolute_path':'0'}) as c:
                    v=c.streams.video[0];v.thread_count=1
                    f=next(c.decode(video=0))
                    scale=min(128/f.width,82/f.height)
                    f=f.reformat(width=max(1,int(f.width*scale)),height=max(1,int(f.height*scale)),format='rgb24')
                    plane=f.planes[0]
                    img=QImage(bytes(plane),f.width,f.height,plane.line_size,QImage.Format_RGB888).copy()
            elif self.kind=='Zdjęcia':
                r=QImageReader(self.path);r.setAutoTransform(True)
                r.setScaledSize(r.size().scaled(128,82,Qt.KeepAspectRatio));img=r.read()
        except Exception:pass
        try:self.signals.done.emit(self.key,img)
        except RuntimeError:pass
