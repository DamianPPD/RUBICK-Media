# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DamianPPD
"""Operations which stay separate from the main review loop."""
from design import *
from fields import popup,heading,card,PathField,Volume
from panels import tag
from PySide6.QtWidgets import (QListWidget,QRadioButton,QComboBox,QTableWidget,QTableWidgetItem,
    QHeaderView,QAbstractItemView,QMessageBox,QWidget,QPlainTextEdit)
from PySide6.QtCore import QUrl
from engine import human,archive_path
import highlights as hl,workflow,outputs,trips,shutil,os

def metrics(box,fields):
    r=QHBoxLayout();box.addLayout(r);out=[]
    for name,val,col in fields:
        b=QVBoxLayout();r.addLayout(b,1);b.addWidget(tag(name))
        v=tag(str(val),'title');v.setStyleSheet('font-size:18px;font-weight:650;color:'+col);b.addWidget(v);out.append(v)
    return out

def summary(w):
    from ui import row,btn
    d,b=popup(w,'Podsumowanie sesji',605)
    s=w.session;src=sum(s.inputs.values());output=sum(s.files.values())
    sub=tag('Od otwarcia bieżącego archiwum lub resetu indeksu.');b.addWidget(sub)
    box=card(b);heading(box,'video','Materiały',mint)
    metrics(box,[('Filmy w skanach',len(s.added),mint),('Ocenione pliki',sum(x['hash'] in s.reviewed and bool(x['review']) for x in w.records),'#98c9ff'),('Do usunięcia',sum(x['hash'] in s.reviewed and x['review']=='reject' for x in w.records),'#ff9da7')])
    box=card(b);heading(box,'save','Zapisane w tej sesji','#9fcaff')
    metrics(box,[(name,sum(k[0]==kind for k in s.files),c) for kind,name,c in [('clip','Skróty MP4',mint),('copy','Pełne kopie filmów','#9ac6ff'),('join','Połączone filmy','#cdb0ff')]])
    box=card(b);heading(box,'disk','Bilans rozmiaru filmów','#cfbaff')
    metrics(box,[('Unikalne źródła',human(src),pale),('Zapisane filmy',human(output),pale),('Potencjalnie mniej' if src>=output else 'Więcej danych',human(abs(src-output)),mint if src>=output else '#ffc176')])
    z=tag('Porównanie obejmuje tylko źródła wykorzystane w zapisanych filmach. Każdy materiał źródłowy liczy się raz. Skrót zawiera jedynie wybrane ujęcia. Program nie usuwa oryginałów ani nie zwalnia miejsca.')
    z.setWordWrap(True);b.addWidget(z)
    row(b,None,btn('Zamknij',d.accept));d.exec();d.deleteLater()

def automatic(w):
    from ui import btn,row
    rows=[x for x in w.model.rows if x['kind']=='Filmy']
    pool=[x for x in rows if x['review']=='keep' and (x.get('want') or x['original'])]
    x=w.viewer.current;allowed=bool(x and x['kind']=='Filmy' and x['review'] not in ('later','reject'))
    d,b=popup(w,'Automatyczne tworzenie skrótów',660)
    title=b.itemAt(0).widget()
    note=tag('Program wybiera ujęcia na podstawie ostrości, ruchu i różnorodności obrazu. Każdy film otrzyma osobny skrót MP4.');note.setWordWrap(True);b.addWidget(note)
    box=card(b);heading(box,'library','Wybór materiałów','#9dcaff',w.viewtitle.text())
    a=QRadioButton(f'Zachowane filmy w tym widoku  ({len(pool)})')
    one=QRadioButton('Tylko bieżący film'+('   ·   '+Path(x['path']).name if allowed else ''))
    a.setEnabled(bool(pool));one.setEnabled(allowed);(a if pool else one).setChecked(True)
    box.addWidget(a);box.addWidget(one)
    opts=card(b);heading(opts,'auto','Automatyczny dobór ujęć','#d4b8ff')
    controls=[]
    for name,values,default in [('Limit ujęć',[0,1,2,3,4,5,8,12,20,30],0),('Długość ujęcia',[5,8,12,16],8),('Minimalny czas filmu',[5,10,15,20,30,60],10)]:
        col=QVBoxLayout();combo=QComboBox()
        for v in values:combo.addItem(('Automatyczny' if not v else str(v)) if not controls else ('około ' if len(controls)==1 else '')+str(v)+' s',v)
        combo.setCurrentIndex(combo.findData(default));col.addWidget(tag(name));col.addWidget(combo)
        if not controls:r=QHBoxLayout();opts.addLayout(r)
        r.addLayout(col,1);controls.append(combo)
    count,seconds,minimum=controls
    box=card(b);heading(box,'report','Plan zapisu',mint)
    stats=metrics(box,[('Nowe skróty',0,mint),('Pełne kopie',0,'#9cc8ff'),('Pominięte skróty',0,'#ffce87'),('Szacowana wielkość','0 B',pale)])
    why=btn('Pokaż powody pominięcia',lambda:None);why.setCheckable(True);box.addWidget(why)
    details=QPlainTextEdit();details.setReadOnly(True);details.setFixedHeight(75);details.hide();box.addWidget(details)
    why.toggled.connect(lambda on:(details.setVisible(on),why.setText('Ukryj powody pominięcia' if on else 'Pokaż powody pominięcia'),QTimer.singleShot(0,d.adjustSize)))
    hint=tag('');hint.setWordWrap(True);b.addWidget(hint)
    start=btn('Rozpocznij automatyczny montaż',d.accept,True);row(b,None,btn('Anuluj',d.reject),start)
    def prepare():
        batch=pool if a.isChecked() else [x if x['review']=='keep' else dict(x,review='keep',want=True)] if allowed else []
        out=[];errors=[];size=copies=clips=0;single=seconds.currentData()
        for item in batch:
            y=dict(item);source=Path(y['path']);sec=y['duration'] or 0
            if workflow.pending(y):copies+=1;size+=y['n']
            if y.get('want'):
                reason=('Skrót już istnieje' if y['clip'].get('dest') else 'Nieobsługiwany format' if not hl.supports(y) else 'Brak czasu nagrania' if not sec else f'Film trwa mniej niż {minimum.currentData()} s' if sec<minimum.currentData() else '')
                if reason:
                    errors.append(source.name+'   ·   '+reason);y['want']=False
                else:
                    y['short']=False;y['minimum17']=minimum.currentData();clips+=1
                    limit=count.currentData() or min(60,max(1,round(sec/(single*3.6))))
                    qty=min(limit,max(1,int(sec/(single*2.7))))
                    size+=int(y['n']*min(.60,qty*single/sec))
            if y.get('want') or workflow.pending(y):out.append(y)
        return out,errors,clips,copies,size
    def update(*_):
        out,errors,n,o,size=prepare()
        for lab,v in zip(stats,[n,o,len(errors),human(size)]):lab.setText(str(v))
        details.setPlainText('\n'.join(errors));why.setVisible(bool(errors))
        if not errors:why.setChecked(False)
        justcopy=bool(o and not n)
        title.setText('Zapis pełnych oryginałów' if justcopy else 'Automatyczne tworzenie skrótów')
        note.setVisible(not justcopy)
        opts.parentWidget().setVisible(not justcopy or bool(errors))
        start.setText('Kopiuj oryginały' if justcopy else 'Utwórz skróty i kopie' if o else 'Rozpocznij automatyczny montaż')
        start.setIcon(ico('original' if justcopy else 'auto','#102a23' if out else pale));start.setEnabled(bool(out))
        hint.setText(('Kopie zostaną sprawdzone po zapisie.' if justcopy else 'Gotowe skróty pozostaną bez zmian. Długość ujęć zależy od klatek kluczowych.') if out else 'Brak nowych plików do zapisu. Sprawdź powody pominięcia.' if errors else 'Zaznacz materiał do zachowania albo wybierz bieżący film.')
        QTimer.singleShot(0,d.adjustSize)
    a.toggled.connect(update);one.toggled.connect(update)
    for combo in controls:combo.currentIndexChanged.connect(update)
    update()
    if d.exec() and start.isEnabled():
        out=prepare()[0]
        try:
            occupied=set()
            for item in out:
                for copy,key,ext in [(False,'outclip','.mp4'),(True,'outcopy',Path(item['path']).suffix)]:
                    if not (workflow.pending(item) if copy else item['want']):continue
                    p=outputs.target(w,item,copy)
                    if p in occupied and not item.get(key):
                        for index in range(2,len(occupied)+3):
                            option=workflow.vacant(p.with_name(f'{p.stem} ({index}){p.suffix}'))
                            if option not in occupied:p=option;break
                    if p in occupied:raise ValueError('Dwa wyniki mają tę samą ścieżkę. Zmień nazwę pliku. '+str(p))
                    outputs.destination(w.root,p,ext);occupied.add(p)
                    item[key]=outputs.relative(w.root,p)
        except (ValueError,OSError) as exc:w.warning(str(exc))
        else:
            if out:w.launch('clips',None,(out,count.currentData(),seconds.currentData()))
    d.deleteLater()

def stamp(t):
    m=round(t*10);return f'{m//600:02}:{m//10%60:02},{m%10}'

class Strip(QWidget):
    def __init__(self,w,rows):
        super().__init__();self.w=w;self.rows=rows;self.setFixedHeight(52);self.setMinimumWidth(60)
        self.total=sum(x['clip']['seconds'] for x in rows)
    def paintEvent(self,e):
        p=QPainter(self);at=0
        for i,x in enumerate(self.rows):
            left=round(self.width()*at/self.total);at+=x['clip']['seconds'];end=round(self.width()*at/self.total)
            r=QRect(left,1,max(1,end-left-2),49)
            p.save();p.setClipRect(r);p.fillRect(r,QColor('#223246'))
            im=self.w.thumb(x)
            if im and not im.isNull():
                pic=im.scaled(r.size(),Qt.KeepAspectRatioByExpanding,Qt.SmoothTransformation)
                p.drawImage(r.center()-pic.rect().center(),pic)
            p.fillRect(r,QColor(8,15,23,125))
            if r.width()>30:
                ink(p,12,'white',True);text(p,r.adjusted(8,0,0,0),f'{i+1:02}')
            p.fillRect(left,47,r.width(),3,QColor(('#6de0be','#92c7ff','#c6a9ff')[i%3]));p.restore()
        p.end()

def preview(w,parent,paths):
    from ui import row,btn
    from viewer import Screen
    from PySide6.QtMultimedia import QMediaPlayer,QVideoSink,QAudioOutput
    d,b=popup(parent,'Podgląd całości',740);d.resize(850,570)
    screen=Screen();b.addWidget(screen,1)
    player=QMediaPlayer(d);sink=QVideoSink(d);player.setVideoSink(sink)
    speaker=QAudioOutput(d)
    if not speaker.device().isNull():player.setAudioOutput(speaker)
    def volume():
        speaker.setVolume(w.viewer.level/100)
        speaker.setMuted(bool(w.viewer.player and w.viewer.audio.isMuted()))
    volume();w.viewer.levelChanged.connect(volume)
    sink.videoFrameChanged.connect(lambda f:screen.showImage(f.toImage()) if f.isValid() else None)
    label=tag('','tag');label.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
    index=0
    def play(i):
        nonlocal index
        index=i
        label.setText(f'{i+1} / {len(paths)}     '+paths[i].name)
        player.setSource(QUrl.fromLocalFile(str(paths[i])));player.play()
    def change(status):
        if status==player.MediaStatus.EndOfMedia and index+1<len(paths):QTimer.singleShot(0,d,lambda:play(index+1) if d.isVisible() else None)
    player.mediaStatusChanged.connect(change)
    def toggle():
        if player.isPlaying():player.pause()
        elif player.mediaStatus()==player.MediaStatus.EndOfMedia:play(0)
        else:player.play()
    screen.clicked.connect(toggle);pause=btn('Pauza',toggle)
    player.playbackStateChanged.connect(lambda *_:pause.setText('Pauza' if player.isPlaying() else 'Odtwórz'))
    player.errorOccurred.connect(lambda *_:label.setText('Nie udało się odtworzyć   ·   '+paths[index].name))
    row(b,(label,1),Volume(w.viewer),pause,btn('Zatrzymaj',d.reject))
    QShortcut(QKeySequence('Space'),d).activated.connect(toggle)
    play(0)
    try:d.exec()
    finally:
        w.viewer.levelChanged.disconnect(volume);player.stop();player.setSource(QUrl());d.deleteLater()

def combine(w,info,title,mixed=False,profiles=None):
    import convert20,exportui
    from ui import row,btn,pretty
    rows=[x for k,x in info];files=[w.clipfile(x) for x in rows]
    if not all(files):raise ValueError('Brak pliku skrótu. Odśwież katalog.')
    if profiles is None:
        profiles=[]
        for path in files:
            with hl.media(path) as c:profiles.append(convert20.describe(c))
    total=sum(x['clip']['seconds'] for x in rows)
    size=sum(p.stat().st_size for p in files)
    d,b=popup(w,'Połącz wybrane skróty',785)
    d.resize(884,min(774,565+len(rows)*(49 if mixed else 34),w.screen().availableGeometry().height()-55))
    b.setSpacing(7)
    heading(b,'merge',title,mint,f'{len(rows)} skrótów   ·   {stamp(total)}   ·   pliki źródłowe {human(size)}')
    table=QTableWidget(len(info),5);b.addWidget(table,1);table.setMinimumHeight(100)
    table.setHorizontalHeaderLabels(['Lp.','Skrót','Data i godzina','Długość','Pozycja w filmie'])
    table.verticalHeader().hide();table.setShowGrid(False);table.setAlternatingRowColors(True)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers);table.setSelectionBehavior(QAbstractItemView.SelectRows)
    for i,sz in enumerate([44,0,175,92,156]):
        if sz:table.setColumnWidth(i,sz)
    table.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch)
    at=0;missing=False
    for i,((day,t,_,_),x) in enumerate(info):
        if t=='999999' or day=='9999':missing=True
        dt=(x['day'] or 'Brak daty')+'   '+('—' if t=='999999' else t[:2]+':'+t[2:4]+':'+t[4:])
        length=x['clip']['seconds']
        for j,s in enumerate([f'{i+1:02}',x['title'] or files[i].name,dt,stamp(length),stamp(at)+' – '+stamp(at+length)]):
            cell=QTableWidgetItem(s);cell.setToolTip(str(files[i]) if j==1 else s)
            if j!=1:cell.setTextAlignment(Qt.AlignCenter)
            if j in (0,3):cell.setForeground(QColor(mint))
            table.setItem(i,j,cell)
        table.setRowHeight(i,34);at+=length
    strip=Strip(w,rows);b.addWidget(strip);QTimer.singleShot(500,strip.update)
    if mixed:
        for i,(width,height,rate,codec,sound) in enumerate(profiles):
            cell=table.item(i,1)
            cell.setText(cell.text()+'\n'+f'{width} × {height}   ·   {float(rate):.2f} fps   ·   '.replace('.',',')+('H.265' if codec=='hevc' else 'H.264')+'   ·   '+('AAC' if sound else 'bez dźwięku'))
            table.setRowHeight(i,49)
    msg=tag('Brakuje daty lub godziny. Sprawdź kolejność przed zapisem.' if missing else 'Kolejność według daty i godziny nagrania')
    if missing:msg.setStyleSheet('color:#ffc177;')
    if missing:b.addWidget(msg)
    mode=exportui.Mode(d,b,mixed,profiles)
    box=card(b);space=heading(box,'output','Zapis połączonego filmu','#bdaaff')
    day=rows[0]['day'] or 'Bez daty';caption=title[:70]
    def make(t):return day+' '+(t or caption)+mode.suffix()
    default=archive_path(w.root,Path(trips.valid(title))/'Połączone filmy'/make(caption))
    f=PathField(w.root,default,make,caption,workflow.vacant(default));box.addWidget(f)
    save=decorate(btn('Połącz i zapisz',d.accept,True),'merge','Połącz i zapisz','#112d24')
    def update():
        free=0
        size=convert20.expected(mode.cfg,total) if mode.cfg else sum(p.stat().st_size for p in files if p.is_file())
        save.setText('Dopasuj i połącz' if mode.cfg else 'Połącz i zapisz')
        try:
            path=f.path().parent
            while not path.exists() and path.parent!=path:path=path.parent
            free=shutil.disk_usage(path).free
            space.setText('ok. '+human(size)+'   ·   '+human(free)+' wolne' if free>=size*1.04+96*1024**2 else 'Za mało wolnego miejsca')
        except OSError:space.setText('Sprawdź dysk')
        save.setEnabled(bool(not f.error and free>=size*1.04+96*1024**2))
    def watch():
        try:preview(w,d,files)
        except Exception as e:QMessageBox.warning(d,'Podgląd',str(e))
    row(b,decorate(btn('Podgląd całości',watch),'play','Odtwórz po kolei wybrane skróty',mint),None,btn('Anuluj',d.reject),save)
    def profile_changed():
        f.ext=mode.suffix();f.extLabel.setText(f.ext)
        f.default=f.default.with_suffix(f.ext)
        if not f.manual:
            try:f.name.setText(workflow.vacant(f.path()).stem)
            except (OSError,ValueError):pass
        f.updatePath()
    mode.changed=profile_changed
    f.changed.connect(update);update();w.viewer.pause()
    if d.exec() and save.isEnabled():w.launch('join',None,(rows,True,title,f.validate(),f.title.text().strip(),mode.cfg))
    d.deleteLater()
