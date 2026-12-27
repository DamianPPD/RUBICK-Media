# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DamianPPD
"""Section headers, selection tiles and file actions for the dark workspace."""
from design import *
from PySide6.QtGui import QPainterPath,QPolygonF,QPen
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QScrollArea,QWidget,QGridLayout,QProgressBar
from handbook import preferences,flag
from engine import human,archive_path
import json

palette16={
 'teal':('#203f45','#2c6269','#74e4d7'),
 'jade':('#203e38','#2a6050','#80e7b6'),
 'blue':('#23374e','#335477','#9bcaff'),
 'lilac':('#332f48','#504667','#d6bbff'),
 'sand':('#433828','#665136','#ffcf81')}
sections={'Materiały':('library','teal'),'Foldery źródłowe':('source','blue'),'Foldery wynikowe':('output','lilac'),
          'Twoja selekcja':('check','jade'),'Operacje':('settings','lilac')}

def stripe(p,r,title,icon,tone,opened,hover=False,hint=''):
    p.save();p.setRenderHint(QPainter.Antialiasing)
    bg,edge,fg=palette16[tone]
    shape=QPainterPath();shape.addRoundedRect(QRectF(r),7,7)
    p.setClipPath(shape,Qt.IntersectClip)
    p.fillPath(shape,QColor(bg).lighter(119 if hover else 100))
    p.setBrush(QColor(edge));p.setPen(Qt.NoPen)
    x,y=r.left(),r.top();cy=r.center().y()
    p.drawPolygon(QPolygonF([QPointF(x,y),QPointF(x+32,y),QPointF(x+41,cy+1),QPointF(x+32,r.bottom()+1),QPointF(x,r.bottom()+1)]))
    p.setPen(QPen(QColor(edge).lighter(128),1.2));p.setBrush(Qt.NoBrush);p.drawPath(shape)
    ico(icon,fg).paint(p,x+10,cy-8,17,17)
    ink(p,13,'#ecf3f9',True)
    text(p,r.adjusted(48,0,-29,0),title)
    if hint and r.width()>310:
        ink(p,11,fg);text(p,r.adjusted(165,0,-33,0),hint,Qt.AlignRight)
    ico('down' if opened else 'right',fg).paint(p,r.right()-23,cy-7,15,15);p.restore()

class Stripe(QPushButton):
    def __init__(self,title,icon,tone):
        super().__init__(title);self.key=icon;self.tone=tone;self.hint=''
        self.setCheckable(True);self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed);self.setFixedHeight(32)
        self.setAccessibleName(title);self.setToolTip('Rozwiń lub zwiń sekcję')
    def paintEvent(self,e):
        p=QPainter(self);stripe(p,self.rect(),self.text(),self.key,self.tone,self.isChecked(),self.underMouse() or self.hasFocus(),self.hint);p.end()

from PySide6.QtWidgets import QCheckBox
class OriginalCheck(QCheckBox):
    """The entire row toggles the request. A completed copy is read-only."""
    def __init__(self):
        super().__init__('Zachowaj również oryginał')
        self.sizeLabel='';self.saved=''
        self.setFixedHeight(42);self.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        self.setMouseTracking(True)
        self.toggled.connect(self.describe)
    def hitButton(self,pos):
        return self.rect().contains(pos)
    def configure(self,size,pending,done,verified,idle=True):
        self.sizeLabel=human(size)
        self.saved=('ok' if verified else 'check') if done else ''
        self.setEnabled(idle and not done)
        self.setCursor(Qt.PointingHandCursor if self.isEnabled() else Qt.ArrowCursor)
        self.blockSignals(True);self.setChecked(bool(done or pending));self.blockSignals(False)
        self.describe()
    def describe(self,*_):
        wording={'ok':'Pełna kopia zapisana','check':'Sprawdź pełną kopię'}.get(self.saved,self.text())
        tip={'ok':'Kopia została sprawdzona. Otworzysz ją w sekcji „Pliki i lokalizacja”.',
             'check':'Sprawdź plik lub podłącz dysk z kopią.'}.get(self.saved,
             'Pełna kopia jest w planie zapisu. Kliknij, aby ją odznaczyć.' if self.isChecked() else 'Dodaj do zapisu cały film w oryginalnej jakości.')
        self.setAccessibleName(wording+'  '+self.sizeLabel);self.setToolTip(tip);self.update()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        r=self.rect().adjusted(1,1,-1,-1);cy=r.center().y()
        on=self.isChecked();hot=self.isEnabled() and (self.underMouse() or self.hasFocus())
        bg,edge,fg={'ok':('#163530','#377568','#82eccc'),'check':('#372e24','#996335','#ffca87')}.get(self.saved,
            ('#193a60','#65aeff','#ebf6ff') if on else ('#1c3046','#6299cf','#e1efff') if hot else ('#152437','#365374','#d8eaff'))
        if not self.isEnabled() and not self.saved:fg='#8394ac'
        p.setPen(QPen(QColor('#b7dcff' if hot else edge),1.25));p.setBrush(QColor(bg));p.drawRoundedRect(r,7,7)
        if self.saved:ico('check' if self.saved=='ok' else 'later',fg).paint(p,11,cy-11,22,22)
        else:
            p.setPen(QPen(QColor('#87c5ff' if on or hot else '#8caaca'),1.6))
            p.setBrush(QColor('#227be1' if on else '#0d1928'))
            p.drawRoundedRect(QRect(12,cy-11,22,22),5,5)
            if on:
                p.setPen(QPen(QColor('#ffffff'),2.6,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
                p.drawLine(17,cy,21,cy+4);p.drawLine(21,cy+4,29,cy-5)
        ink(p,12,fg if on else '#aec8e4')
        room=p.fontMetrics().horizontalAdvance(self.sizeLabel)+15
        text(p,r.adjusted(0,0,-12,0),self.sizeLabel,Qt.AlignRight)
        label={'ok':'Pełna kopia zapisana','check':'Sprawdź pełną kopię'}.get(self.saved,self.text())
        ink(p,13,fg,True)
        if p.fontMetrics().horizontalAdvance(label)>r.width()-room-49:
            label={'ok':'Kopia gotowa','check':'Sprawdź kopię'}.get(self.saved,'Kopiuj oryginał')
        text(p,r.adjusted(45,0,-room-3,0),label);p.end()

def separator():
    z=QFrame();z.setFixedSize(1,22);z.setStyleSheet('background:#344353;border:0;');return z

def tag(txt,style='meta'):
    w=QLabel(txt);w.setObjectName(style);w.setTextFormat(Qt.PlainText);return w

def smallIcon(key,color=mint,n=20):
    z=QLabel();z.setFixedSize(n,n);z.setPixmap(ico(key,color).pixmap(n,n));return z

def importbar(w,b):
    layout=QHBoxLayout();layout.setSpacing(10);b.addLayout(layout)
    w.zone=QFrame();w.zone.setObjectName('import16');w.zone.setFixedHeight(54)
    a=QHBoxLayout(w.zone);a.setContentsMargins(14,3,12,3);a.setSpacing(11)
    a.addWidget(smallIcon('add',mint,24))
    col=QVBoxLayout();col.setSpacing(1);a.addLayout(col,1)
    w.importTitle=tag('Dodaj materiały','strong16')
    w.hint=tag('Najpierw wybierz archiwum docelowe.')
    col.addWidget(w.importTitle);col.addWidget(w.hint)
    for button in (w.folderbtn,w.filesbtn):
        button.setStyleSheet('QPushButton{background:#1b3939;border:1px solid #38605b;color:#e3faf4;border-radius:6px;padding:7px 10px;}QPushButton:enabled:hover{background:#28514c;border-color:#76d6bd;}QPushButton:pressed{background:#14312d;}')
        a.addWidget(button)
    layout.addWidget(w.zone,5)
    w.location=QFrame();w.location.setObjectName('archive16');w.location.setFixedHeight(54)
    a=QHBoxLayout(w.location);a.setContentsMargins(13,3,8,3);a.setSpacing(9)
    a.addWidget(smallIcon('disk','#95c7ff',23))
    col=QVBoxLayout();col.setSpacing(1);a.addLayout(col,1)
    col.addWidget(tag('ARCHIWUM DOCELOWE','eyebrow16'))
    w.archive=tag('Wybierz folder na wyniki','strong16');w.archive.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
    col.addWidget(w.archive)
    col=QVBoxLayout();col.setSpacing(4);a.addLayout(col)
    w.space=tag('');col.addWidget(w.space);w.capacity=QProgressBar()
    w.capacity.setRange(0,100);w.capacity.setFixedSize(117,5);w.capacity.setTextVisible(False);w.capacity.hide()
    col.addWidget(w.capacity);a.addWidget(separator())
    w.target=tool('open','Otwórz archiwum w Eksploratorze',w.explore,'#9bcbff')
    w.pickroot=tool('folder','Wybierz inne archiwum',w.select)
    a.addWidget(w.target);a.addWidget(w.pickroot)
    layout.addWidget(w.location,5)
    w.zone.setStyleSheet('QFrame#import16{background:#14272a;border:1px dashed #38736a;border-radius:9px;} QFrame#import16[over="true"]{background:#204740;border:2px dashed #68e1be;}')
    w.location.setStyleSheet('QFrame#archive16{border:1px solid #334661;border-radius:9px;background:#172333;} QLabel#eyebrow16{color:#97b9de;font-size:10px;font-weight:650;letter-spacing:1px;}')
    for el in [w.importTitle,w.archive]:el.setStyleSheet('font-size:14px;font-weight:600;')

class Drawer(QScrollArea):
    def __init__(self,v):
        super().__init__();self.v=v
        self.setFrameShape(QFrame.NoFrame);self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setStyleSheet('QScrollArea{background:transparent;border:0;} QWidget#drawInterior{background:#171e28;} QFrame#subbody{background:#121b25;border-radius:6px;border:1px solid #263645;}')
        self.inside=QWidget();self.inside.setObjectName('drawInterior');self.setWidget(self.inside)
        self.b=QVBoxLayout(self.inside);self.b.setContentsMargins(0,0,1,0);self.b.setSpacing(5)
        self.b.setAlignment(Qt.AlignTop)
        self.groups={};self.edits=[];self.auxOpen=False
        self.facts=self.section('Informacje o pliku','info','blue',True)
        self.files=self.section('Pliki i lokalizacja','folder','lilac',False)

        self.setMinimumHeight(72);self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
    def section(self,name,key,tone,default):
        h=Stripe(name,key,tone);self.b.addWidget(h)
        body=QFrame();body.setObjectName('subbody');self.b.addWidget(body)
        col=QVBoxLayout(body);col.setContentsMargins(10,6,9,6);col.setSpacing(4)
        opened=preferences().value('panels/'+key,default,type=bool)
        h.setChecked(opened);body.setVisible(opened);self.groups[key]=(h,body)
        def flip(on):
            preferences().setValue('panels/'+key,on);body.setVisible(on)
            self.reflow()
            if on:QTimer.singleShot(0,lambda:self.ensureWidgetVisible(body,0,3))
        h.toggled.connect(flip)
        return col
    def reflow(self):
        height=self.b.sizeHint().height()
        limit=max(44,self.v.height()-(430 if self.v.auto.isHidden() else 456))
        if self.v.current and self.v.current['kind']!='Filmy':limit+=150
        if self.v.propsPanel.isHidden():limit+=76
        self.setFixedHeight(min(height,limit) if height else 0)
    def reset(self):
        for b in (self.facts,self.files):
            while b.count():
                item=b.takeAt(0);w=item.widget()
                if w:w.hide();w.deleteLater()
    def line(self,b):
        w=QWidget();w.setObjectName('infoline');w.setStyleSheet('QWidget#infoline{background:transparent;}');r=QHBoxLayout(w)
        r.setContentsMargins(0,0,0,0);r.setSpacing(6);b.addWidget(w);return r
    def fill(self):
        self.reset();self.edits=[];self.auxButton=None;v=self.v;x=v.current;self.setVisible(bool(x))
        if not x:return
        host=v.host;clip=x['clip'];has=bool(clip.get('dest'));film=x['kind']=='Filmy'
        for key,(h,b) in self.groups.items():
            shown=key!='edit' or film
            h.setVisible(shown);b.setVisible(shown and h.isChecked())
        day=x.get('day') or 'Brak daty';clock=x.get('clock') or ''
        self.groups['info'][0].hint=typ(x)+'   ·   '+day
        self.groups['folder'][0].hint='Brak źródła' if not v.source else 'Źródło dostępne'

        for h,_ in self.groups.values():h.update()
        r=self.line(self.facts);r.addWidget(smallIcon('video' if film else kind(x)[0],pale,16))
        desc=tag(v.properties.text() or typ(x),'strong16');desc.setToolTip(desc.text());desc.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        desc.setStyleSheet('font-size:12px;font-weight:600;color:#deebf8;');r.addWidget(desc,1)
        desc.setToolTip(desc.text()+'\nŹródło daty  ·  '+str(x.get('origin') or 'Brak')+'\nSHA-256  ·  '+x['hash']+'\n'+'\n'.join(sorted(host.allpaths[x['hash']])))
        r=self.line(self.facts);r.addWidget(tag(day+('   '+clock if clock else '')));r.addStretch()
        r.addWidget(tag('Źródło   '+(v.pretty(x['duration'])+'   ·   ' if film else '')+human(x['n'])))
        if has:
            r=self.line(self.facts);r.addWidget(tag('Skrót    '+v.pretty(clip['seconds'])+'   ·   '+human(clip['size'] or 0),'tag'))
            ratio=(clip.get('size') or 0)/max(x['n'],1)
            r.addStretch();r.addWidget(tag(f'{abs(1-ratio):.0%} '+('mniej' if ratio<=1 else 'więcej')))
            line=QProgressBar();line.setTextVisible(False);line.setValue(min(100,round(ratio*100)))
            line.setToolTip('Rozmiar skrótu względem oryginału. Oryginał pozostaje na dysku.');self.facts.addWidget(line)
        def file(title,path,key,actual=True,edit='',box=None):
            if not path:return
            if box is None:box=self.files
            path=Path(path);online=actual and path.is_file()
            r=self.line(box);r.addWidget(smallIcon(key,mint if online else '#91bbeb' if not actual else pale,16))
            z=tag(title+(' · offline' if actual and not online else ''),'strong16')
            z.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);z.setToolTip(str(path));r.addWidget(z,1)
            if edit:
                import fields
                copy=edit=='copy'
                pen=tool('edit',('Zmień nazwę i folder pełnej kopii' if copy else 'Zmień tytuł, nazwę i folder skrótu   ·   F2')+'   ·   '+str(path),
                         lambda:fields.destination_dialog(host,copy),'#9fc9ff')
                pen.setFixedSize(26,25);pen.setEnabled(not host.worker);self.edits.append(pen);r.addWidget(pen)
            for ic,tip,fn in [('open','Otwórz',lambda:(v.pause(),host.openpath(path))),('folder','Pokaż w Eksploratorze',lambda:host.reveal(path)),('copy','Kopiuj ścieżkę',lambda:(QApplication.clipboard().setText(str(path)),host.message('Skopiowano ścieżkę.')))]:
                if not actual and ic!='copy':continue
                t=tool(ic,tip+'   ·   '+str(path),fn);t.setEnabled(bool(online or ic=='copy'));t.setFixedSize(26,25);r.addWidget(t)
            pathlabel=tag(str(path));pathlabel.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);pathlabel.setToolTip(str(path))
            pathlabel.setTextInteractionFlags(Qt.TextSelectableByMouse);pathlabel.setWordWrap(True);box.addWidget(pathlabel)
        file('Oryginał' if x['kind']!='Pomocnicze' else typ(x),v.source or x['path'],'source')
        if has:file('Skrót MP4',v.cut or host.root/clip['dest'],'clip',True,'clip')
        elif film:
            import outputs,highlights
            if highlights.supports(x):
                try:file('Skrót MP4 · planowana ścieżka',outputs.target(host,x),'clip',False,'clip')
                except (ValueError,OSError) as exc:self.files.addWidget(tag(str(exc)))
        if x.get('dest'):file('Pełna kopia',v.copy or host.root/x['dest'],'original')
        elif film and x.get('original'):
            import outputs
            try:file('Pełna kopia · planowana ścieżka',outputs.target(host,x,True),'original',False,'copy')
            except (ValueError,OSError) as exc:self.files.addWidget(tag(str(exc)))
        aux=sorted((host.byhash[h] for h in host.sidesfor(x) if h in host.byhash and h!=x['hash']),key=lambda t:t['path'].casefold())
        if aux:
            key=QPushButton('Pliki pomocnicze ('+str(len(aux))+')')
            key.setCursor(Qt.PointingHandCursor);key.setCheckable(True);key.setChecked(self.auxOpen);self.auxButton=key
            key.setStyleSheet('QPushButton{text-align:left;padding:4px 8px;color:#c5d0df;background:#1a2532;border:0;}QPushButton:hover{background:#243345;}')
            key.setToolTip('Pokaż lub ukryj pliki powiązane z nagraniem');self.files.addWidget(key)
            body=QWidget();body.setObjectName('infoline');body.setStyleSheet('QWidget#infoline{background:transparent;}')
            extra=QVBoxLayout(body);extra.setContentsMargins(8,0,0,0);extra.setSpacing(4);self.files.addWidget(body)
            for item in aux:file(typ(item),item['path'],'other',box=extra)
            def showaux(on):
                self.auxOpen=on;body.setVisible(on);key.setIcon(ico('down' if on else 'right',pale))
                self.b.invalidate();self.reflow()
                if on and key.isVisible():QTimer.singleShot(0,body,lambda:self.ensureWidgetVisible(body,0,3))
            key.toggled.connect(showaux);showaux(self.auxOpen)
        if x.get('day') and x['hash'] in host.groups:
            change=decorate(QPushButton('Nazwa folderu wynikowego dnia…'),'folder','Zmień opis po dacie')
            change.clicked.connect(lambda:host.daybox(x));self.files.addWidget(change)
        self.b.invalidate();self.reflow()
        QTimer.singleShot(0,self.reflow)
