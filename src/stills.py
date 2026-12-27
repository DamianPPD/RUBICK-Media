# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DamianPPD
"""Frame captures. Persist the original timeline coordinate, even for an edited clip."""
from pathlib import Path
import json,os,uuid
from PySide6.QtCore import QObject,Signal,QRunnable,QThreadPool,Qt,QTimer,QEvent,QSize
from PySide6.QtGui import QIcon,QImage,QPixmap,QImageReader,QShortcut,QKeySequence
from PySide6.QtWidgets import (QApplication,QFrame,QLabel,QHBoxLayout,QVBoxLayout,QListWidget,
    QListWidgetItem,QPushButton,QLineEdit,QMessageBox,QDialog,QSizePolicy)
from design import tool,ico,decorate,mint,pale
from panels import tag
from handbook import preferences
import outputs,workflow,engine

def setup(c):
    with c:
        c.execute('''create table if not exists stills20(
        id integer primary key, source text, original text, stamp integer, day text,
        dest text unique, width integer, height integer, checksum text, created text)''')

def timecode(us):
    ms=round(us/1000);sec,ms=divmod(ms,1000);minute,sec=divmod(sec,60);hr,minute=divmod(minute,60)
    return f'{hr:02}:{minute:02}:{sec:02}.{ms:03}'

def source_time(x,us,clip):
    if not clip:return us
    segments=json.loads(x['clip'].get('segments') or '[]')
    for i,(a,b) in enumerate(segments):
        length=round((b-a)*1000000)
        if us<length-min(4500,1000*(i+1)):return round(a*1000000)+max(0,us)
        us-=length
    raise ValueError('Nie można ustalić czasu klatki w oryginale.')

def render(v,frame):
    if not frame.isValid() or not v.video:return
    if getattr(v,'pinned',False) and not v.player.isPlaying():return
    v.pinned=False
    v.frame_us=frame.startTime() if frame.startTime()>=0 else v.player.position()*1000
    v.screen.showImage(frame.toImage())

def getframe(path,t,direction):
    import av
    with av.open(str(path)) as c:
        video=c.streams.video[0];base=video.time_base;start=video.start_time or 0
        pos=max(0,t-(100000 if direction<0 else 3000))
        c.seek(start+int(pos/1000000/base),stream=video)
        last=None
        for f in c.decode(video=0):
            if f.pts is None:continue
            u=round((f.pts-start)*base*1000000)
            if direction<0 and u>=t-500:
                if last is None:last=(u,f)
                break
            if direction==0 and last and abs(last[0]-t)<=abs(u-t):break
            last=u,f
            if direction>0 and u>t+500:break
            if direction==0 and u>=t:break
        if not last:raise ValueError('Brak klatki w tym miejscu filmu.')
        u,f=last
        rgb=f.reformat(format='rgb24');buf=rgb.planes[0]
        img=QImage(buf,rgb.width,rgb.height,buf.line_size,QImage.Format_RGB888).copy()
        if f.rotation:
            from PySide6.QtGui import QTransform
            img=img.transformed(QTransform().rotate(-f.rotation))
        return max(0,u),img

def step(v,direction,target=None):
    if not v.video or not v.player:return
    v.pause()
    path=v.player.source().toLocalFile()
    try:
        us,img=getframe(path,target if target is not None else getattr(v,'frame_us',v.player.position()*1000),direction)
        if hasattr(v,'pl'):v.seek(us/1000000)
        else:v.seek(round(us/1000))
        v.pinned=True;v.frame_us=us;v.screen.showImage(img)
        v.time.setToolTip(timecode(us))
        v.time.setText(timecode(us)[3:] if us<3600000000 else timecode(us))
    except Exception as ex:v.host.stills.note('Nie można odczytać klatki. '+str(ex))

def button(v):
    return tool('camera','Zapisz klatkę   ·   S\nPoprzednia / następna klatka   ·   , / .',lambda:v.host.stills.take(v),mint)

def keys(window,v):
    # Text editors retain all the single-letter keys, including punctuation.
    class Keys(QObject):
        def eventFilter(self,obj,event):
            if event.type()!=QEvent.KeyPress or QApplication.activeWindow()!=window:return False
            if isinstance(QApplication.focusWidget(),QLineEdit):return False
            if event.modifiers()!=Qt.NoModifier or not getattr(v,'video',False):return False
            if event.key()==Qt.Key_S:
                if not event.isAutoRepeat():v.host.stills.take(v)
                return True
            if event.key() in (Qt.Key_Comma,Qt.Key_Period):
                step(v,1 if event.key()==Qt.Key_Period else -1);return True
            return False
    window.shotKeys=Keys(window)
    QApplication.instance().installEventFilter(window.shotKeys)

def publish(tmp,dest):
    if os.name=='nt':tmp.rename(dest)
    else:os.link(tmp,dest)

class Write(QRunnable):
    def __init__(self,svc,root,entry,path,img,quality):
        super().__init__();self.args=svc,root,entry,path,img,quality
    def run(self):
        svc,root,entry,path,img,quality=self.args
        tmp=path.parent/('.rubick-'+uuid.uuid4().hex+'.part')
        try:
            path=workflow.vacant(path);outputs.destination(root,path,path.suffix,True)
            fmt='PNG' if path.suffix=='.png' else 'JPEG'
            if not img.save(str(tmp),fmt,quality if fmt=='JPEG' else -1):raise OSError('Błąd zapisu obrazu.')
            checksum,stat=engine.digest(tmp)
            if not stat.st_size:raise OSError('Pusty plik zdjęcia.')
            publish(tmp,path)
            entry=(*entry,outputs.relative(root,path),img.width(),img.height(),checksum,engine.now())
            svc.complete.emit((root,path,entry,img.scaled(144,94,Qt.KeepAspectRatio,Qt.SmoothTransformation),''))
        except Exception as e:svc.complete.emit((root,path,None,None,str(e)))
        finally:
            try:tmp.unlink(missing_ok=True)
            except OSError:pass

class Service(QObject):
    complete=Signal(object)
    def __init__(self,w):
        super().__init__(w);self.w=w;self.count=0;self.pending=0;self.pool=QThreadPool(self)
        self.pool.setMaxThreadCount(1);self.complete.connect(self.finished,Qt.QueuedConnection)
        self.toast=None
    def refresh(self):
        setup(self.w.c);self.count=self.w.c.execute('select count(*) from stills20').fetchone()[0]
    def take(self,v):
        w=self.w;x=v.x if hasattr(v,'pl') else v.current
        if not x or x['kind']!='Filmy' or not v.video:return
        if w.worker and w.worker.op in ('day','refile','rename','edit'):return self.note('Zaczekaj na zakończenie zmiany plików.')
        if self.pending>=5:return self.note('Trwa zapis pięciu zdjęć. Spróbuj ponownie za chwilę.')
        try:
            img=v.screen.img
            if img.isNull() or not hasattr(v,'frame_us'):raise ValueError('Poczekaj na pierwszą klatkę filmu.')
            stamp=source_time(x,v.frame_us,getattr(v,'mode','')=='clip')
            folder=outputs.folder(w,x)/'Zdjęcia z filmów'
            day=x.get('day') or 'Bez daty'
            ext='.png' if preferences().value('stillFormat','JPG')=='PNG' else '.jpg'
            name=day+'_'+Path(x['path']).stem[:82]+'_'+timecode(stamp).replace(':','-').replace('.','-')+ext
            entry=x['hash'],Path(x['path']).name,stamp,day
            task=Write(self,w.root,entry,folder/name,QImage(img),preferences().value('stillQuality',95,type=int))
            self.pending+=1;self.pool.start(task)
        except Exception as e:self.note(str(e))
    def finished(self,result):
        self.pending-=1;root,path,entry,thumb,err=result
        if err:return self.note('Nie zapisano zdjęcia. '+err)
        try:
            if root!=self.w.root:raise ValueError('Zmieniono archiwum.')
            with self.w.c:self.w.c.execute('insert into stills20 values(NULL,?,?,?,?,?,?,?,?,?)',entry)
            self.count+=1;self.w.renav()
        except Exception as e:return self.note('Zdjęcie jest na dysku, poza listą. '+str(path)+' · '+str(e))
        self.note('Zapisano zdjęcie   ·   '+timecode(entry[2]),thumb,path)
    def note(self,msg,img=None,path=None):
        w=self.w;parent=QApplication.activeModalWidget() or w
        if w.big and w.cinema:parent=w.cinema
        w.message(msg+('   ·   '+str(path) if path else ''))
        import shiboken6
        if self.toast is not None and shiboken6.isValid(self.toast):self.toast.hide();self.toast.deleteLater()
        f=self.toast=QFrame(parent);f.setObjectName('shotToast')
        f.setStyleSheet('QFrame#shotToast{background:#142c31;border:1px solid #477973;border-radius:10px;} QLabel{background:transparent;}')
        b=QHBoxLayout(f);b.setContentsMargins(10,6,8,6);b.setSpacing(8)
        if img:
            pic=QLabel();pic.setPixmap(QPixmap.fromImage(img).scaled(82,52,Qt.KeepAspectRatio,Qt.SmoothTransformation));b.addWidget(pic)
        lab=tag(msg.replace('   ·   ','\n'),'tag' if img else 'meta');lab.setWordWrap(not bool(img));lab.setMaximumWidth(322);b.addWidget(lab)
        if path:
            b.addWidget(tool('open','Otwórz zdjęcie',lambda:w.openpath(path)))
            b.addWidget(tool('folder','Pokaż w Eksploratorze',lambda:w.reveal(path)))
        f.adjustSize()
        x=(parent.width()-f.width())//2 if parent==w and parent.width()>1240 else max(6,parent.width()-f.width()-24)
        f.move(x,8 if parent==w else 18);f.show();f.raise_()
        QTimer.singleShot(3100 if img else 5500,f,f.deleteLater)

def move(w,item,q):
    p=w.root/item['dest']
    if p==q:return
    outputs.destination(w.root,q,p.suffix,True)
    if engine.link(p) or not p.is_file() or engine.digest(p)[0]!=item['checksum']:
        raise ValueError('Zdjęcie usunięto albo zmieniono poza programem.')
    tmp=q.parent/('.rubick-'+uuid.uuid4().hex+'.part')
    try:
        with tmp.open('xb') as f:
            if engine.digest(p,out=f)[0]!=item['checksum']:raise ValueError('Zdjęcie uległo zmianie.')
            f.flush();os.fsync(f.fileno())
        if engine.digest(tmp)[0]!=item['checksum']:raise ValueError('Sprawdzenie kopii nie powiodło się.')
        publish(tmp,q)
        try:
            with w.c:
                cur=w.c.execute('update stills20 set dest=? where id=? and dest=?',(outputs.relative(w.root,q),item['id'],item['dest']))
                if cur.rowcount!=1:raise ValueError('Lista zdjęć uległa zmianie.')
        except Exception:
            if engine.digest(q)[0]==item['checksum']:q.unlink()
            raise
        try:
            if engine.digest(p)[0]==item['checksum']:p.unlink()
            else:w.message('Poprzedni plik zmienił się i pozostał na dysku.')
        except OSError:w.message('Zachowano również poprzedni plik.')
    finally:tmp.unlink(missing_ok=True)

def jump(w,item):
    w.mode='all';w.group=None;w.resetfilters();w.filterrows()
    i=next((i for i,x in enumerate(w.model.rows) if x['hash']==item['source']),-1)
    if i<0:return w.warning('Brak filmu w indeksie. Dodaj ponownie folder źródłowy.')
    if w.viewer.isHidden():w.toggleplayer()
    w.during=True;w.table.selectRow(i);w.during=False;w.bindrow(False);w.renav()
    v=w.viewer
    if not (v.source or v.copy):return w.warning('Podłącz dysk z filmem źródłowym lub pełną kopią.')
    if v.mode!='original':v.load('original',False)
    serial=v.serial
    def locate(tries=0):
        if serial!=v.serial:return
        if not v.player:return w.warning('Brak odtwarzacza.')
        if v.player.duration()<=0 and tries<80:
            QTimer.singleShot(50,v,lambda:locate(tries+1));return
        step(v,0,item['stamp'])
    locate()

def gallery(w):
    from ui import row,btn
    from fields import popup,PathField
    w.viewer.pause()
    d,b=popup(w,'Zdjęcia z filmów',780);d.resize(980,655)
    d.setMinimumSize(740,458)
    data=[dict(r) for r in w.c.execute('select * from stills20 order by id desc')]
    search=QLineEdit();search.setPlaceholderText('Szukaj po nazwie zdjęcia, filmie lub dacie')
    counter=tag(str(len(data))+' zdjęć','tag')
    row(b,(search,1),counter)
    body=QHBoxLayout();b.addLayout(body,1);body.setSpacing(14)
    class PhotoList(QListWidget):
        def receive(self,path,img):
            if path in self.lookup and not img.isNull():
                self.lookup[path].setIcon(QIcon(QPixmap.fromImage(img)))
    listing=PhotoList();listing.lookup={}
    listing.setMinimumWidth(224);listing.setIconSize(QSize(82,50))
    listing.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff);listing.setTextElideMode(Qt.ElideMiddle)
    w.signals.done.connect(listing.receive)
    listing.setStyleSheet('QListWidget{background:#121c28;border:1px solid #293847;border-radius:8px;} QListWidget::item{padding:7px;border-radius:5px;} QListWidget::item:selected{background:#20443f;color:#a2f5de;}')
    body.addWidget(listing,2)
    box=QVBoxLayout();body.addLayout(box,4)
    preview=QLabel();preview.setAlignment(Qt.AlignCenter);preview.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
    preview.setStyleSheet('background:#070c12;border-radius:8px;color:#99aec4;')
    box.addWidget(preview,1)
    name=tag('','strong16');name.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
    meta=tag('','tag');src=tag('');src.setWordWrap(True);where=tag('');where.setWordWrap(True);where.setTextInteractionFlags(Qt.TextSelectableByMouse)
    chosen=None
    def rename():
        if not chosen or w.worker:return
        p=w.root/chosen['dest']
        ed,form=popup(d,'Nazwa i folder zdjęcia',660)
        field=PathField(w.root,p,lambda _:p.name,initial=p,existing=p,copy=True);form.addWidget(field)
        ok=btn('Zapisz zmiany',ed.accept,True)
        row(form,None,btn('Anuluj',ed.reject),ok)
        def validate():ok.setEnabled(not field.error and field.path()!=p)
        field.changed.connect(validate);validate();field.name.selectAll();field.name.setFocus()
        if ed.exec() and ok.isEnabled():
            try:
                q=field.validate();move(w,chosen,q);chosen['dest']=outputs.relative(w.root,q)
                search.clear();refresh(chosen['id'])
            except Exception as e:QMessageBox.warning(d,'Nazwa zdjęcia',str(e))
        ed.deleteLater()
    pen=tool('edit','Zmień nazwę i folder   ·   F2',rename,mint)
    op=tool('open','Otwórz zdjęcie',lambda:w.openpath(w.root/chosen['dest']))
    folder=tool('folder','Pokaż w Eksploratorze',lambda:w.reveal(w.root/chosen['dest']))
    row(box,(name,1),pen,op,folder)
    for z in (meta,src,where):box.addWidget(z)
    go=decorate(btn('Wróć do klatki w filmie',d.accept,True),'video','Pokaż tę klatkę w oryginale','#102922')
    b.addSpacing(2);row(b,tag('F2   ·   Zmień nazwę i folder'),None,btn('Zamknij',d.reject),go)
    def select():
        nonlocal chosen
        it=listing.currentItem();chosen=data[it.data(Qt.UserRole)] if it else None
        p=w.root/chosen['dest'] if chosen else None
        found=bool(p and p.is_file())
        for button in (pen,op,folder):button.setEnabled(found and (button!=pen or not w.worker))
        go.setEnabled(bool(chosen and not w.worker))
        if not chosen:
            for lab in (name,meta,src,where):lab.clear()
            preview.setText('Brak pasujących zdjęć.' if data else 'Podczas oglądania filmu naciśnij S.');return
        name.setText(p.name);name.setToolTip(p.name)
        meta.setText(f"{chosen['day']}    ·    {chosen['width']} × {chosen['height']}    ·    {p.suffix[1:].upper()}")
        src.setText(chosen['original']+'   ·   '+timecode(chosen['stamp']))
        where.setText(str(p));where.setToolTip(str(p))
        if not found:preview.setText('Brak pliku. Sprawdź lokalizację.');return
        rd=QImageReader(str(p));rd.setScaledSize(rd.size().scaled(preview.size(),Qt.KeepAspectRatio))
        preview.setPixmap(QPixmap.fromImage(rd.read()))
    def refresh(keep=None):
        listing.blockSignals(True);listing.lookup.clear();listing.clear();index=0
        query=search.text().strip().casefold()
        for i,z in enumerate(data):
            p=w.root/z['dest']
            if query not in (p.name+' '+z['day']+' '+z['original']).casefold():continue
            if z['id']==keep:index=listing.count()
            key=str(p);name=p.stem
            if name.startswith(z['day']+'_') and z['original']:
                name=name[len(z['day'])+1:].replace('_'+timecode(z['stamp']).replace(':','-').replace('.','-'),'')
            label=listing.fontMetrics().elidedText(name,Qt.ElideMiddle,max(88,listing.width()-140))
            it=QListWidgetItem(ico('image',mint),label+'\n'+timecode(z['stamp'])+'   ·   '+p.suffix[1:].upper())
            listing.lookup[key]=it
            img=w.thumb(dict(path=key,kind='Zdjęcia'))
            if img is not None:listing.receive(key,img)
            it.setData(Qt.UserRole,i);it.setToolTip(str(p));listing.addItem(it)
        listing.setCurrentRow(index);listing.blockSignals(False)
        counter.setText(f'Zdjęcia   {listing.count()} / {len(data)}');select()
    class Fit(QObject):
        def eventFilter(self,o,e):
            if e.type()==QEvent.Resize:timer.start(80)
            return False
    timer=QTimer(d);timer.setSingleShot(True);timer.timeout.connect(select)
    fit=Fit(d);preview.installEventFilter(fit)
    search.textChanged.connect(lambda *_:refresh());listing.currentRowChanged.connect(lambda *_:select())
    key=QShortcut(QKeySequence('F2'),d);key.activated.connect(lambda:pen.click())
    listing.itemDoubleClicked.connect(lambda *_:op.click())
    QTimer.singleShot(0,d,refresh)
    accepted=d.exec()
    w.signals.done.disconnect(listing.receive)
    if accepted and chosen:jump(w,chosen)
    d.deleteLater()
