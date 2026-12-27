# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DamianPPD
from PySide6.QtGui import QPen
from PySide6.QtCore import Qt, QSize, QRect, QRectF, QByteArray, QTimer, QEvent
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QFont, QShortcut,QKeySequence,QCursor
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QPushButton, QStyledItemDelegate,QStyle,QDialog,QLabel,QFrame,QVBoxLayout,QHBoxLayout,QSlider,QApplication,QSizePolicy)
from pathlib import Path
from functools import lru_cache

mint='#64e0bc'
pale='#b2bfd2'
import json
ASSETS=Path(__file__).resolve().parents[1]/'Ikony'
CATALOG=json.loads((ASSETS/'katalog.json').read_text(encoding='utf-8'))
SWATCH={k:c for g in CATALOG.values() for k,title,c in g}
@lru_cache(maxsize=128)
def vector(k):
    return (ASSETS/(k+'.svg')).read_bytes()
@lru_cache(maxsize=240)
def ico(key,color=None):
    data=vector(key)
    if color:data=data.replace(SWATCH[key].encode(),color.encode())
    renderer=QSvgRenderer(QByteArray(data))
    if not renderer.isValid():raise ValueError('Nieprawidłowa ikona '+key)
    icon=QIcon()
    for size in (14,16,18,20,22,24,32,40,48,64):
        pm=QPixmap(size,size);pm.fill(Qt.transparent)
        p=QPainter(pm);p.setRenderHint(QPainter.Antialiasing);renderer.render(p);p.end()
        icon.addPixmap(pm)
    return icon

@lru_cache(maxsize=1)
def brand():
    raw=QPixmap(str(ASSETS/'RUBICK.png'))
    icon=QIcon()
    for size in (16,20,24,32,40,48,64,96,128,256):
        icon.addPixmap(raw.scaled(size,size,Qt.KeepAspectRatio,Qt.SmoothTransformation))
    return icon

def decorate(b,key,tip='',color=pale,small=False):
    b.setIcon(ico(key,color));b.setIconSize(QSize(18,18))
    if tip:b.setToolTip(tip);b.setAccessibleName(tip)
    if small:b.setText('');b.setObjectName('square');b.setFixedSize(32,32)
    b.setCursor(Qt.PointingHandCursor)
    return b
def tool(key,tip,fn,color=pale):
    b=decorate(QPushButton(),key,tip,color,True);b.clicked.connect(lambda:fn());return b
def kind(x):
    ext=Path(x['path']).suffix.lower()
    if ext in ('.m4a','.wav','.aac'):return ('audio','Audio','#c7a9ff')
    if ext=='.srt':return ('subtitles','Napisy','#c7a9ff')
    if ext in ('.lrv','.lrf'):return ('video','Podgląd','#b8abd7')
    if ext=='.thm':return ('image','Miniatura','#b8abd7')
    return {'Filmy':('video','Film','#8bbefa'),'Zdjęcia':('image','Zdjęcie','#6ce4bd')}.get(x['kind'],('other','Dodatek','#c4b8ed'))
def typ(x):return kind(x)[1]+' · '+Path(x['path']).suffix[1:].upper()
marks={'keep':('Zachowaj','check','#62dcb2','#16332f'),'later':('Do oceny','clock','#f3c470','#342d22'),'reject':('Do usunięcia','reject','#ff9098','#38232b')}
def tech(x):
    z=x['clip']
    if x['err'] or z.get('error'):return 'Błąd','#ff9595','#36232a'
    if z.get('dest'):
        if z.get('analysis')=='Ręcznie':return 'Edytowany','#c6a2ff','#272139'
        return 'Gotowy','#8dbffe','#19283e'
    if x['short']:return '< 10 s','#c8b99a','#202329'
    if x['kind']=='Filmy':return ('Do skrótu' if Path(x['path']).suffix.lower() in ('.mp4','.mov','.m4v') else 'Inny format'),'#bbcadc','#191f29'
    return ('Kopia' if x['dest'] else 'Do kopii'),'#a9c5d0','#181f29'
def ink(p,size,color,bold=False):
    f=p.font();f.setPixelSize(size);f.setWeight(QFont.DemiBold if bold else QFont.Normal);p.setFont(f);p.setPen(QColor(color))
def text(p,r,s,align=Qt.AlignLeft,elide=Qt.ElideRight):
    p.drawText(r,align|Qt.AlignVCenter,p.fontMetrics().elidedText(s,elide,max(1,r.width())))
class NavCell(QStyledItemDelegate):
    def __init__(self,w):super().__init__(w);self.host=w
    def paint(self,p,o,i):
        meta=i.data(Qt.UserRole+1)
        if not meta:return
        icon,count,color,depth,action=meta
        r=o.rect;selected=bool(o.state&QStyle.State_Selected) and action not in ('section','disk','movies')
        hover=bool(o.state&QStyle.State_MouseOver)
        p.save();p.setClipRect(r);p.setRenderHint(QPainter.Antialiasing);p.setPen(Qt.NoPen)
        if action=='progress':
            done,total=self.host.selectionCount
            frac=done/total if total else 0
            ink(p,12,'#becfdf',True)
            text(p,QRect(r.left()+10,r.top()+2,r.width()-64,20),i.data())
            ink(p,12,mint,True)
            text(p,QRect(r.right()-55,r.top()+2,46,20),f'{frac:.0%}',Qt.AlignRight)
            width=max(0,r.width()-20)
            p.setPen(Qt.NoPen);p.setBrush(QColor('#30404e'))
            p.drawRoundedRect(r.left()+10,r.top()+26,width,5,2,2)
            if done:
                p.setBrush(QColor(mint));p.drawRoundedRect(r.left()+10,r.top()+26,max(3,round(width*frac)),5,2,2)
            p.restore();return
        if selected or hover:
            p.setBrush(QColor('#1e413e' if selected else '#212c38'));p.drawRoundedRect(r.adjusted(1,1,-1,-1),7,7)
        x=r.left()+9+depth*12;y=r.center().y()
        if self.host.compact:
            if action=='section':
                p.fillRect(r.left()+6,y,r.width()-12,1,QColor('#344353'))
            else:
                if action=='disk':icon=icon[1]
                ico(icon,mint if selected else color).paint(p,r.center().x()-10,y-10,20,20)
            p.restore();return
        if action=='section':
            from panels import stripe,sections
            key,tone=sections[i.data()]
            stripe(p,r.adjusted(0,3,-1,-2),i.data(),key,tone,icon=='down',hover)
        else:
            if action=='disk':ico(icon[0]).paint(p,x,y-6,13,13);x+=17;icon=icon[1]
            ico(icon,mint if selected else color).paint(p,x,y-8,17,17)
            right=r.right()-10
            if action=='folder':
                ico('more').paint(p,right-10,y-8,16,16);right-=15
            if count!=None:
                ink(p,12,mint if selected else '#a2b3c9',True)
                w=max(20,p.fontMetrics().horizontalAdvance(str(count))+5)
                text(p,QRect(right-w,y-11,w,22),str(count),Qt.AlignRight);right-=w+6
            ink(p,13,mint if selected else '#7c8897' if color=='#7c8897' else '#d8e1eb',selected)
            text(p,QRect(x+25,y-12,right-x-25,24),i.data())
        p.restore()
class LibraryCell(QStyledItemDelegate):
    def __init__(self,w):super().__init__(w);self.host=w
    def paint(self,p,o,idx):
        x=self.host.model.rows[idx.row()];n=idx.column();r=o.rect;c=r.center().y()
        sel=bool(o.state&QStyle.State_Selected);hover=bool(o.state&QStyle.State_MouseOver)
        techlabel,col,bg=tech(x)
        mark=marks.get(x['review'])
        if mark:bg=mark[3]
        p.save();p.setClipRect(r);p.setRenderHint(QPainter.Antialiasing)
        tone=QColor(bg)
        current=idx.row()==self.host.table.currentIndex().row()
        if current:tone=tone.lighter(172)
        elif sel:tone=tone.lighter(140)
        elif hover:tone=tone.lighter(120)
        elif idx.row()%2:tone=tone.lighter(107)
        p.fillRect(r,tone)
        if current or sel:
            for y in (r.top(),r.bottom()):p.fillRect(r.left(),y,r.width(),1,QColor('#71e4c6' if current else '#487c78'))
        if n==0:
            if current or sel or mark:p.fillRect(r.left(),r.top(),5 if current else 3,r.height(),QColor(mint if current or sel else mark[2]))
            left=r.left()+10;thumb=r.width()>193
            if self.host.mode=='clips':
                on=x['hash'] in self.host.mergeids
                p.setPen(QPen(QColor(mint if on else '#8199b0' if x['review']!='reject' else '#724255'),1.4))
                p.setBrush(QColor('#1e544a' if on else '#111a25'))
                p.drawRoundedRect(QRect(left,c-8,16,16),4,4)
                if on:
                    p.drawLine(left+4,c,left+7,c+4);p.drawLine(left+7,c+4,left+13,c-4)
                left+=25;thumb=r.width()>228
            icon,what,color=kind(x)
            if thumb:
                tw,th=(66,39)
                if self.host.largeThumbs:tw,th=(106,60) if r.right()-left>260 else (82,46)
                rect=QRect(left,c-th//2,tw,th)
                p.setRenderHint(QPainter.SmoothPixmapTransform)
                p.fillRect(rect,QColor('#0d1219'));im=self.host.thumb(x) if x['kind']!='Pomocnicze' else None
                if im and not im.isNull():
                    size=im.size().scaled(rect.size(),Qt.KeepAspectRatio)
                    rr=QRect(rect);rr.setSize(size);rr.moveCenter(rect.center());p.drawImage(rr,im)
                else:ico(icon,color).paint(p,rect.center().x()-10,c-10,20,20)
                if current:
                    p.setPen(QPen(QColor(mint),1.5));p.setBrush(Qt.NoBrush);p.drawRoundedRect(rect.adjusted(-1,-1,1,1),2,2)
                left+=tw+10
            right=r.right()-4
            if x['kind']=='Filmy' and (x.get('original') or x['dest']):
                k,tint=('original',mint) if x['dest'] and x['status']=='Sprawdzono' and not x['err'] else ('later','#ffca81') if x['dest'] else ('copy','#9bc4ff')
                ico(k,tint).paint(p,right-18,c-18,16,16);right-=21
            if mark:ico(mark[1],mark[2]).paint(p,right-17,c-17,15,15);right-=20
            ink(p,13,'#f3f6fc',True)
            text(p,QRect(left,c-20,right-left,21),x.get('title') or Path(x['path']).name,elide=Qt.ElideMiddle)
            ink(p,11,color)
            ico(icon,color).paint(p,left,c+5,13,13)
            st=typ(x);size=p.fontMetrics().horizontalAdvance(st)
            text(p,QRect(left+17,c+2,min(size+3,r.right()-left-17),19),st)
            path=Path(x['path']).parent
            loc=(path.drive+' / ' if path.drive else '')+x['trip']
            if path.name and path.name!=x['trip']:loc+=' / '+path.name
            if x.get('title'):loc=Path(x['path']).name+'   ·   '+loc
            start=left+size+24;ink(p,11,'#a4b4c7')
            if r.right()-start>35:text(p,QRect(start,c+2,r.right()-start-5,19),'·  '+loc)
        elif n==5:ico('more',mint if hover else pale).paint(p,r.center().x()-9,c-9,18,18)
        elif n==4:
            ink(p,11,mark[2] if mark else '#9fb1c6',bool(mark))
            text(p,r,mark[0] if mark else 'Bez decyzji' if x['kind']!='Pomocnicze' else '—',Qt.AlignCenter)
        elif n in (2,3) and x['kind']=='Filmy':
            info=('Sprawdź' if x['err'] else 'Kopia OK' if x['dest'] and x['status']=='Sprawdzono' else 'Sprawdź' if x['dest'] else 'Do kopii' if x.get('original') else '') if n==2 else techlabel if x['clip'].get('dest') or x['short'] or x.get('want') or x['clip'].get('error') else ''
            ink(p,12,col if n==3 else '#cad5e3',n==3)
            text(p,r.adjusted(0,0,0,-15 if info else 0),idx.data() or '',Qt.AlignCenter)
            if info:
                ink(p,10,'#ffc075' if info in ('Sprawdź','Błąd') else col if n==3 else '#8dc7ff')
                text(p,r.adjusted(0,18,0,0),info,Qt.AlignCenter)
        else:
            ink(p,12,'#ffc075' if n==1 and not x['day'] else col if n==3 and x['clip'].get('dest') else '#cad5e3',n==3)
            if n==1 and x.get('clock'):
                text(p,r.adjusted(0,0,0,-15),idx.data() or '',Qt.AlignCenter)
                ink(p,11,'#94a9c1');text(p,r.adjusted(0,17,0,0),x['clock'],Qt.AlignCenter)
            else:text(p,r,idx.data() or '',Qt.AlignCenter)
        p.restore()

THEME="""
QWidget{background:#10141b;color:#e5eaf2;font-size:13px;}
QLabel,QCheckBox,QRadioButton{background:transparent;}
QLabel#brand{font-size:20px;font-weight:700;}
QLabel#meta{color:#a6b5c8;font-size:12px;}
QLabel#tag{font-size:12px;color:#76e3c2;font-weight:600;}
QFrame#card,QFrame#rail,QFrame#collection {background:#171e28;border:1px solid #2a3544;border-radius:12px;}
QListWidget#navigation{background:#171e28;padding:0;border:none;}
QTableView{background:#151c26;outline:0;border:none;}
QHeaderView::section{background:#202a38;color:#aabbd0;border:none;padding:9px 0;font-size:12px;}
QPushButton,QFrame#card QPushButton{padding:7px 10px;font-weight:550;min-height:17px;border-radius:7px;}
QPushButton#square,QFrame#card QPushButton#square {background:transparent;border:1px solid transparent;padding:0;}
QPushButton#square:enabled:hover,QFrame#card QPushButton#square:enabled:hover{background:#2b3849;border:1px solid #3c5166;}
QPushButton#square:focus{border:1px solid #466076;}
QPushButton#square:disabled{background:transparent;border:none;}
QPushButton::menu-indicator {image:none;width:0;}
QFrame#card QPushButton#moreInfo{padding:0px;border:none;background:transparent;}
QFrame#card QPushButton#moreInfo:enabled:hover{background:#223448;}
QPushButton#square:pressed{background:#183530;}
QFrame#card QPushButton#nav{background:#21453f;border:1px solid #32695e;color:#79ebc8;}
QFrame#card QPushButton#light{background:#131a23;color:#c0ccdb;border:1px solid #2a3748;}
QPushButton#primary{background:#68e0bd;color:#0f2620;border-color:#68e0bd;}
QPushButton#primary:disabled{color:#748396;background:#1a2531;border-color:#2a3848;}
QPushButton#pick{padding:5px 6px;background:#1e2936;}
QFrame#drop{background:#15232a;border:1px dashed #365356;border-radius:8px;}
QSplitter::handle{background:#10141b;}
QScrollBar:vertical{width:9px;background:#151d27;}
QCheckBox::indicator:checked{background:#63ddba;border:4px solid #285449;}
QCheckBox::indicator{width:11px;height:11px;}
QMenu{font-size:13px;background:#1b2430;padding:6px;border:1px solid #354354;}
QMenu::item{padding:8px 26px;}
QMenu::item:selected{background:#26504b;border-radius:5px;}
QComboBox{padding:6px 21px 6px 9px;}
"""

class Scrubber(QSlider):
    def paintEvent(self,e):
        super().paintEvent(e)
        if getattr(self,'ranges',None):
            p=QPainter(self)
            for a,b in self.ranges:
                p.fillRect(6+int((self.width()-12)*a),self.height()-3,max(1,int((self.width()-12)*(b-a))),3,QColor(mint))
            p.end()
    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton:
            self.setSliderDown(True);self.place(e);e.accept()
        else:super().mousePressEvent(e)
    def place(self,e):
        self.setSliderPosition(round((e.position().x()-6)/max(1,self.width()-12)*self.maximum()))
    def mouseMoveEvent(self,e):
        if self.isSliderDown():self.place(e)
    def mouseReleaseEvent(self,e):
        if self.isSliderDown():self.setSliderDown(False)
        else:super().mouseReleaseEvent(e)

class Cinema(QDialog):
    def __init__(self,w):
        super().__init__(w,Qt.Window|Qt.FramelessWindowHint)
        self.setWindowModality(Qt.WindowModal)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setStyleSheet('QDialog{background:black;} QFrame#hud{background:rgba(12,21,32,215);border-radius:14px;border:1px solid #364355;}')
        self.w=w;self.v=v=w.viewer
        self.screen=v.screen
        self.index=v.layout().indexOf(self.screen)
        self.screen.setParent(self);self.screen.show();self.screen.setMouseTracking(True)
        self.hud=QFrame(self);self.hud.setObjectName('hud')
        b=QVBoxLayout(self.hud);b.setContentsMargins(15,9,15,8)
        self.title=QLabel();self.title.setTextFormat(Qt.PlainText);self.title.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.slider=Scrubber(Qt.Horizontal);self.slider.sliderMoved.connect(v.seek)
        self.slider.sliderReleased.connect(lambda:v.seek(self.slider.value()))
        b.addWidget(self.title);b.addWidget(self.slider)
        r=QHBoxLayout();b.addLayout(r);r.setSpacing(6)
        self.clock=QLabel();self.play=tool('play','Odtwórz / pauza   ·   Spacja',v.toggle,mint)
        self.sound=tool('sound','Dźwięk   ·   M',self.mute)
        self.previous=tool('prev','Poprzedni',lambda:w.step(-1))
        self.next=tool('next','Następny',lambda:w.step(1))
        for btn in (self.previous,self.play,self.next,self.clock):r.addWidget(btn)
        r.addStretch()
        for j,k in enumerate(marks,1):
            t,ic,co,_=marks[k]
            r.addWidget(tool(ic,t+'   ·   '+str(j),lambda k=k:w.mark(k),co))
        r.addStretch()
        self.switch=QPushButton('Skrót');self.switch.clicked.connect(self.flip);r.addWidget(self.switch)
        from fields import Volume
        self.volume=Volume(v)
        import stills
        self.camera=stills.button(v);stills.keys(self,v)
        r.addWidget(self.sound);r.addWidget(self.volume);r.addWidget(self.camera);r.addWidget(tool('exit','Wróć   ·   Esc',self.reject))
        self.delay=QTimer(self);self.delay.setSingleShot(True);self.delay.timeout.connect(self.fade)
        self.updateclock=QTimer(self);self.updateclock.timeout.connect(self.sync);self.updateclock.start(100)
        self.screen.installEventFilter(self)
        self.finished.connect(self.restore)
        for key,fn in [('F',self.reject),('Space',v.toggle),('Left',lambda:w.step(-1)),('Right',lambda:w.step(1)),('M',self.mute),('1',lambda:w.mark('keep')),('2',lambda:w.mark('later')),('3',lambda:w.mark('reject')),('0',lambda:w.mark('')),('Shift+Left',lambda:self.jump(-5000)),('Shift+Right',lambda:self.jump(5000))]:
            s=QShortcut(QKeySequence(key),self);s.activated.connect(fn)
        self.sync();self.wake();self.screen.reveal()
    def flip(self):
        self.v.load('clip' if self.v.mode=='original' else 'original',self.v.autostart or self.v.player.isPlaying());self.wake()
    def jump(self,d):
        self.v.seek(max(0,self.v.slider.value()+d));self.wake()
    def mute(self):
        if self.v.video:self.v.mute()
        self.wake()
    def wake(self):
        self.hud.show();self.hud.raise_();self.screen.setCursor(Qt.ArrowCursor);self.delay.start(2150)
    def fade(self):
        if self.hud.underMouse() or self.slider.isSliderDown():self.delay.start(800);return
        self.hud.hide();self.screen.setCursor(Qt.BlankCursor)
    def eventFilter(self,o,e):
        if o==self.screen and e.type() in (QEvent.MouseMove,QEvent.MouseButtonPress):self.wake()
        return False
    def resizeEvent(self,e):
        self.screen.setGeometry(self.rect())
        width=min(960,self.width()-50)
        self.hud.setGeometry((self.width()-width)//2,self.height()-136,width,110)
    def sync(self):
        v=self.v;x=v.current
        if not x:self.reject();return
        self.slider.ranges=getattr(v.slider,'ranges',[])
        self.title.setText('   ·   '.join(filter(None,[x.get('title'),Path(x['path']).name,typ(x),'Skrót' if v.mode=='clip' else v.orig.text(),marks[x['review']][0] if x['review'] else ''])))
        self.clock.setText(v.time.text())
        if not self.slider.isSliderDown():
            self.slider.setMaximum(v.slider.maximum());self.slider.setValue(v.slider.value())
        for btn in (self.play,self.slider,self.sound,self.volume,self.clock,self.camera):btn.setVisible(v.video)
        self.next.setEnabled(v.next.isEnabled());self.previous.setEnabled(v.previous.isEnabled())
        self.switch.setVisible(v.clip.isEnabled() and v.orig.isEnabled())
        self.switch.setText(v.orig.text() if v.mode=='clip' else 'Skrót')
        self.play.setIcon(v.play.icon());self.sound.setIcon(v.sound.icon())
    def restore(self,*args):
        self.delay.stop();self.updateclock.stop();self.screen.removeEventFilter(self)
        self.screen.setCursor(Qt.PointingHandCursor)
        self.v.layout().insertWidget(self.index,self.screen,5);self.screen.show()
        self.w.big=False;self.w.cinema=None;self.w.activateWindow();self.w.table.setFocus();self.screen.reveal()
