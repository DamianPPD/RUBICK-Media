# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DamianPPD
from design import *
from PySide6.QtCore import QObject,QItemSelectionModel
from PySide6.QtCore import QTranslator, Qt, QThread, Signal, QTimer, QAbstractTableModel, QModelIndex, QUrl, QSize, QLockFile, QPointF
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QPolygonF, QDesktopServices, QPalette
from PySide6.QtWidgets import (QMainWindow,QApplication,QPushButton,QLabel,QLineEdit,QComboBox,
    QVBoxLayout,QHBoxLayout,QWidget,QFrame,QTableView,QHeaderView,QAbstractItemView,
    QFileDialog,QMessageBox,QProgressBar,QDialog,QPlainTextEdit,QCheckBox)
from engine import *
import highlights as hl
import trips,workflow,ordering,panels,outputs,fields
from handbook import preferences
from PySide6.QtGui import QPen,QShortcut,QKeySequence
import traceback,time,threading

STYLE="""
QWidget {background:#10151d;color:#eef3f8;font-size:14px;}
QFrame#card,QFrame#drop {border:1px solid #2b3747;background:#18212c;border-radius:12px;}
QFrame#drop {border:1px dashed #41645f;background:#142324;}
QLabel,QCheckBox{background:transparent;}
QLabel#brand {font-size:21px;font-weight:700;}
QLabel#title {font-size:17px;font-weight:600;}
QLabel#big {font-size:24px;font-weight:650;}
QLabel#meta {font-size:13px;color:#a6b6c8;}
QLabel#tag {font-size:12px;font-weight:600;color:#5ee3be;}
QPushButton, QComboBox, QLineEdit {border:1px solid #354354;background:#1d2836;color:#edf3f8;border-radius:7px;padding:8px 13px;min-height:18px;}
QPushButton{font-weight:550;}
QPushButton:enabled:hover,QComboBox:enabled:hover{background:#2c3b4e;border-color:#53667b;}
QPushButton:pressed {background:#121721;}
QPushButton#nav{background:#183331;color:#82e6c6;border-color:#315c56;font-weight:650;}
QPushButton#nav:enabled:hover{background:#244a46;border-color:#61deba;}
QPushButton#light{color:#c3d2e3;background:#18202b;border-color:#283849;}
QPushButton#subtle{color:#b6c0cd;border-color:transparent;background:transparent;padding:4px;}
QPushButton#subtle:enabled:hover{color:#ffb48c;background:#372929;}
QPushButton#chip{color:#82e6c6;border-color:#315c56;background:#183331;}
QLineEdit#find{border:1px solid #54c4a4;background:#142324;}
QFrame#actions {background:#182431;border:1px solid #314356;border-radius:8px;}
QPushButton#primary {background:#62e1bb;color:#0b211e;border-color:#62e1bb;font-weight:650;}
QPushButton#primary:enabled:hover {background:#92efcf;}
QPushButton:disabled,QPushButton#primary:disabled {background:#19232e;color:#748396;border-color:#273341;}
QLineEdit{background:#141c26;}
QLineEdit:focus,QPushButton:focus{border-color:#5cd9b4;}
QComboBox {padding-right:20px;}
QComboBox QAbstractItemView,QPlainTextEdit{border:1px solid #354354;background:#18212c;selection-background-color:#29485a;}
QTableView{background:#141c26;alternate-background-color:#17212d;outline:none;border:1px solid #293747;gridline-color:#28303b;selection-background-color:#244943;selection-color:white;}
QHeaderView::section{border:0px;background:#1c2734;color:#a9bdd0;font-weight:600;padding:9px 5px;text-align:left;}
QTableCornerButton::section{background:#1c2734;}
QProgressBar {background:#273443;border:none;border-radius:3px;max-height:6px;min-height:6px;}
QProgressBar::chunk{background:#56dbb2;border-radius:3px;}
QCheckBox{spacing:10px;padding:6px;}
QCheckBox::indicator{width:15px;height:15px;border:2px solid #6c849d;border-radius:4px;background:#1a222f;}
QCheckBox::indicator:checked{background:#62e1bb;border:2px solid #62e1bb;}
QCheckBox::indicator:disabled{background:#151d28;border-color:#303b48;}
QCheckBox:disabled{color:#7b8b9b;}
QScrollBar:vertical{background:#15202b;width:12px;}
QScrollBar::handle:vertical {background:#465668;min-height:24px;border-radius:4px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0px;}
QToolTip{background:#243244;color:white;border:1px solid #435261;padding:5px;}
"""
def label(text='',style=''):
    w=QLabel(text);w.setObjectName(style);w.setTextFormat(Qt.PlainText);return w
def btn(title,fn,primary=False):
    w=QPushButton(title);w.setCursor(Qt.PointingHandCursor);w.clicked.connect(lambda:fn())
    if primary:w.setObjectName('primary')
    keys={'Wybierz archiwum':'archive','Zapisz nowy skrót':'save','Utwórz skróty':'cut','Kopiuj i sprawdź':'copy','Pokaż folder':'folder','Otwórz film':'play','Otwórz źródło':'source','Otwórz wyniki':'output','Zapisz i pokaż pliki':'save','Połącz':'merge','Uwagi':'later','Wznów skan':'scan','Zatrzymaj':'pause','Początek  I':'start','Koniec  O':'end','Odtwórz wybrane':'play','Wyczyść':'cross','Wszystkie foldery':'library'}
    if title in keys:decorate(w,keys[title],title,'#112d24' if primary else pale)
    return w
def row(parent,*widgets):
    h=QHBoxLayout();h.setSpacing(10);parent.addLayout(h)
    for w in widgets:
        if w is None:h.addStretch()
        elif isinstance(w,tuple):h.addWidget(*w)
        else:h.addWidget(w)
    return h
def box(parent,style,horiz=True):
    f=QFrame();f.setObjectName(style)
    b=(QHBoxLayout if horiz else QVBoxLayout)(f)
    b.setContentsMargins(17,12,17,12);b.setSpacing(7)
    parent.addWidget(f,1 if isinstance(parent,QHBoxLayout) else 0)
    return b
def elide(l,text):
    l.setToolTip(text)
    l.setText(l.fontMetrics().elidedText(text,Qt.ElideMiddle,max(24 if l.objectName()=='strong16' else 230,l.width()-4)))
def pretty(d):
    if d is None:return '—'
    n=round(d)
    return (f'{n//3600}:' if n>=3600 else '')+f'{n//60%60:02d}:{n%60:02d}'
def details(parent,title,body):
    d=QDialog(parent);d.setWindowTitle(title);d.resize(750,420)
    b=QVBoxLayout(d);v=QPlainTextEdit();v.setReadOnly(True);v.setPlainText(body);b.addWidget(v)
    row(b,None,btn('Zamknij',d.accept,True));d.exec()

from PySide6.QtWidgets import (QMenu,QSplitter,QListWidget,QListWidgetItem,QSizePolicy,QStyledItemDelegate,QStyle,QStackedWidget,QRadioButton,QButtonGroup)
from viewer import Viewer,Thumbnail,ThumbSignals,QThreadPool
from collections import defaultdict
STYLE+="""
QPushButton{padding:6px 9px;font-size:13px;}
QFrame#card QPushButton{padding:5px 5px;font-size:13px;}
QListWidget{outline:none;border:none;background:#141d28;padding:4px;}
QListWidget::item{border-radius:5px;padding:8px 4px;color:#c5d3e2;}
QListWidget::item:disabled{color:#7d95ae;font-size:12px;}
QListWidget::item:hover{background:#202e3d;}
QListWidget::item:selected{background:#21453f;color:#91f5d5;}
QMenu{background:#1b2633;border:1px solid #354354;padding:4px;}
QMenu::item{padding:8px 19px;}
QMenu::item:selected{background:#244943;}
QMenu::separator{background:#354354;height:1px;margin:4px;}
QMenu::item:disabled{color:#70869a;}
QSplitter::handle{background:#10151d;}
QSplitter::handle:hover{background:#47726a;}
QHeaderView::section{font-size:12px;padding:8px 3px;}
QTableView{border:none;font-size:13px;}
QSlider::groove:horizontal{height:5px;background:#364657;border-radius:2px;}
QSlider::sub-page:horizontal{background:#59dcb6;}
QSlider::handle:horizontal{background:#90f4d5;width:13px;margin:-4px 0;border-radius:6px;}
QCheckBox{padding:3px;font-size:13px;}
QRadioButton::indicator{height:13px;width:13px;border:2px solid #6b819a;border-radius:8px;background:#162030;}
QRadioButton::indicator:checked{background:#60e3bd;border:2px solid #60e3bd;}
QRadioButton:checked{color:#8af1cf;}
QPushButton#nav:disabled{background:#19232e;color:#748396;border-color:#273341;}

"""
def targetclips(rows):
    return hl.selected([x for x in rows if x['review']=='keep' and x.get('want',True) and x['kind']=='Filmy'])
def ready(x):return bool(x['clip'].get('dest') and not x['clip'].get('error'))
def problem(x):return bool(x['err'] or x['clip'].get('error') or not x['day'] and x['kind']!='Pomocnicze')
def state(x):
    if x['err'] or x['clip'].get('error'):return 'Błąd'
    if ready(x):return 'Gotowy'
    if x['short']:return '< 10 s'
    if x['kind']=='Filmy':return 'Do skrótu' if hl.supports(x) else 'Inny format'
    return 'Kopia' if x['dest'] else 'Do kopii'
def copyinfo(x):
    if x['dest']:
        return ('Pełna kopia sprawdzona' if x['status']=='Sprawdzono' and not x['err'] else 'Sprawdź pełną kopię')+'   ·   '+x['dest']
    return 'Oryginał do skopiowania' if x.get('original') else 'Bez pełnej kopii'

class Model(QAbstractTableModel):
    head=['Nazwa pliku','Data','Oryginał','Skrót','Decyzja','','Rozmiar']
    def __init__(self):super().__init__();self.rows=[]
    def rowCount(self,p=QModelIndex()):return len(self.rows)
    def columnCount(self,p=QModelIndex()):return len(self.head)
    def headerData(self,i,orient,role):
        if orient==Qt.Horizontal and role==Qt.DisplayRole:return self.head[i]
    def data(self,index,role):
        if not index.isValid():return
        x=self.rows[index.row()];n=index.column()
        if role==Qt.ToolTipRole and n==5:return 'Opcje pliku'
        if role==Qt.ToolTipRole:return ((x.get('title') or '')+'   ·   ' if x.get('title') else '')+typ(x)+'   ·   '+(marks[x['review']][0] if x['review'] else 'Bez decyzji')+'\n'+x['path']+'\n'+human(x['n'])+'   ·   '+(x['err'] or x['clip'].get('error') or copyinfo(x))
        if role==Qt.DisplayRole:return (Path(x['path']).name,x['day'] or 'Brak daty',pretty(x['duration']) if x['kind']=='Filmy' else '—',pretty(x['clip'].get('seconds')) if ready(x) else '—',marks[x['review']][0] if x['review'] else 'Bez decyzji','',human(x['n']))[n]
        if role==Qt.TextAlignmentRole and n:return Qt.AlignCenter
        if role==Qt.ForegroundRole:
            if n==4:return QColor({'Gotowy':'#72edc9','Kopia':'#72edc9','Błąd':'#ff9b94','< 10 s':'#eec483'}.get(state(x),'#b2c7dc'))
            if n==3 and ready(x):return QColor('#80e7c7')
            if n==1 and (not x['day'] or x['origin']=='Nazwa pliku'):return QColor('#eec483')
    def set(self,rows):self.beginResetModel();self.rows=rows;self.endResetModel()
class Worker(QThread):
    update=Signal(str,float,float)
    def __init__(self,root,identity,op,j=None,kinds=()):
        super().__init__();self.root=root;self.identity=identity;self.op=op;self.j=j;self.kinds=kinds
        self.note='';self.problem='';self.stopflag=threading.Event();self.last=0;self.paused=False
    def emitline(self,msg,n,t):
        if time.monotonic()-self.last>0.09:
            self.update.emit(msg,n,t);self.last=time.monotonic()
    def run(self):
        try:
            with closing(connect(self.root)) as c:
                if ident(c)!=self.identity:raise ValueError('Podłącz właściwy dysk docelowy.')
                engine=Engine(self.root,c,self.emitline,self.stopflag.is_set)
                copy_errors=0
                if self.op=='scan':
                    engine.scan(self.j)
                    count=c.execute('select count(*) from seen where job=?',(self.j,)).fetchone()[0]
                    self.note=f'Partia {self.j}   ·   Zindeksowano {count} plików. Skanowanie nie kopiuje materiałów.'
                elif self.op=='join':
                    from joiner import join
                    self.result=join(engine,*self.kinds)
                    self.note='Połączono film  ·  '+self.result.name
                elif self.op=='rename':
                    copied=outputs.rename(engine,*self.kinds);self.note='Skrót skopiowano do nowego folderu. Poprzedni plik pozostał na dysku.' if copied else 'Zapisano nazwę i folder skrótu.'
                elif self.op=='day':
                    workflow.setday(engine,*self.kinds);self.note='Zapisano nazwę folderu.'
                elif self.op=='edit':
                    path=hl.manual(engine,*self.kinds)[0]
                    self.result=self.root/path
                    copied,copy_errors=workflow.copy_requested(engine,[self.kinds[0]])
                    self.note='Zapisano edytowany skrót. Oryginał bez zmian.'+copied
                elif self.op=='refile':
                    ok,bad=trips.refile(engine,*self.kinds)
                    self.note=f'Przeniesiono  {ok}    ·    Pominięto  {bad}'
                elif self.op=='clips':
                    rows,count,seconds=self.kinds
                    ok,bad=hl.batch(engine,targetclips(rows),count,seconds)
                    copied,copy_errors=workflow.copy_requested(engine,rows)
                    self.note=f'Gotowe skróty  {ok}    ·    Do sprawdzenia  {bad}'+copied
                else:
                    kinds,subset=self.kinds if self.op=='copy' and isinstance(self.kinds,tuple) and len(self.kinds)==2 and isinstance(self.kinds[0],list) else (self.kinds,None)
                    ok,bad=engine.process(self.op,self.j,kinds,subset)
                    self.note=('Skopiowano i sprawdzono' if self.op=='copy' else 'Zgodne kopie')+f'  {ok}    ·    Błędy  {bad}'
                    if self.op=='verify':
                        clips,errors=hl.verify_saved(engine)
                        self.note=f'Kopie  {ok}   ·   Skróty  {clips}   ·   Błędy  {bad+errors}'
                if copy_errors:
                    self.problem='Nie udało się wykonać wszystkich pełnych kopii. Otwórz „Błędy i brak daty” oraz sprawdź oryginały przed usuwaniem.'
                backup(c,self.root)
        except PermissionError as e:
            self.problem='Brak dostępu do pliku. Zamknij zewnętrzny odtwarzacz i sprawdź uprawnienia folderu.\n'+str(e)
            self.note='Zadanie przerwane';self.paused=True
        except Stop:self.note='Wstrzymano. Zakończone pliki są zapisane w indeksie.';self.paused=True
        except Exception as e:self.problem=str(e);self.note='Zadanie przerwane';self.paused=True

def settings_path():
    local = os.environ.get('LOCALAPPDATA')
    base = Path(local) if local else Path.home() / '.config'
    return base / 'RUBICK Media' / 'ostatnie.json'

def remember_archive(folder, identity):
    dest = settings_path()
    dest.parent.mkdir(parents=True, exist_ok=True)
    temp = dest.with_name(uuid.uuid4().hex + '.tmp')
    try:
        with temp.open('x', encoding='utf-8') as f:
            json.dump({'folder': str(folder), 'id': identity}, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, dest)
    finally:
        temp.unlink(missing_ok=True)

class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('RUBICK Media    /    2.0.0    •    Lokalne archiwum')
        self.setWindowIcon(brand());self.setAcceptDrops(True)
        screen=QApplication.primaryScreen().availableGeometry();self.resize(min(1330,screen.width()-48),min(788,screen.height()-64));self.setMinimumSize(980,610)
        self.root=self.c=self.lock=self.worker=self.scope=self.group=None
        import stills
        self.stills=stills.Service(self)
        self.session=outputs.Session();self.resultdirs={};self.movies17=[]
        self.records=[];self.pending=[];self.waiting=[];self.groups={};self.clipmap={}
        self.compact=False;self.mergeids=set();self.mode='all';self.latest=None;self.paths={};self.errorslist=[];self.batch=set()
        self.timeEvents=ordering.Events();self.timeEvents.done.connect(self.gottimes);self.timeToken=None
        self.pool=QThreadPool(self);self.pool.setMaxThreadCount(2)
        self.cache={};self.signals=ThumbSignals();self.signals.done.connect(self.gotthumb)
        self.during=False;self.big=False;self.folds=set(preferences().value('panels/folds',[],type=list));self.online={};self.totals=""
        w=QWidget();self.setCentralWidget(w);b=QVBoxLayout(w);b.setContentsMargins(15,12,15,10);b.setSpacing(9)
        logoimg=label();logoimg.setPixmap(brand().pixmap(38,38))
        self.selectbtn=btn('Wybierz archiwum',self.select,True)
        self.folderbtn=btn('Dodaj folder',self.pickdir)
        self.filesbtn=btn('Dodaj pliki',self.pickfiles)
        self.copybtn=btn('Kopiuj…',self.copydialog)
        self.shorts=btn('Automatyczne skróty…',self.clipdialog,True)
        self.merge=btn('Połącz skróty',self.joindialog)
        self.menu=QMenu(self)
        self.setbtn=btn('Więcej',lambda:None);self.setbtn.setMenu(self.menu)
        self.setbtn.setStyleSheet('padding-right:18px')
        self.menuacts=[]
        for title,fn in [('Foldery i nazwy wypraw',self.albumdialog),('Historia i źródła',self.showsources),('Raport CSV',self.export),('Sprawdź archiwum',self.verifyall),('Zmień archiwum',self.select),('Reset indeksu…',self.resetdialog)]:
            if 'Reset' in title:self.menu.addSeparator()
            key=['folder','history','report','verify','archive','reset'][len(self.menuacts)]
            self.menuacts.append(self.menu.addAction(ico(key),title,fn))
        summaryAction=self.menu.addAction(ico('report'),'Podsumowanie sesji',self.summary17)
        self.menu.insertAction(self.menuacts[0],summaryAction);self.menuacts.append(summaryAction)
        self.guidebutton=tool('guide','Legenda, klawiatura i pomoc   ·   F1',self.help,mint)
        self.optionsbutton=tool('settings','Ustawienia odtwarzacza i tabeli',self.options)
        self.helpkey=QShortcut(QKeySequence('F1'),self);self.helpkey.activated.connect(self.help)
        decorate(self.folderbtn,'add','Dodaj folder wraz z podfolderami',mint)
        decorate(self.filesbtn,'file','Dodaj pojedyncze pliki')
        decorate(self.copybtn,'copy','Kopiuj pełne pliki do archiwum')
        decorate(self.shorts,'auto','Automatycznie wybierz ujęcia i zapisz zaznaczone kopie','#112d24')
        decorate(self.merge,'merge','Połącz nagrania z jednej wyprawy')
        self.setbtn.setStyleSheet('');decorate(self.setbtn,'more','Archiwum, historia i narzędzia',pale,True)
        row(b,logoimg,label('RUBICK Media','brand'),label('2.0.0','tag'),None,self.selectbtn,self.shorts,self.merge,self.copybtn,panels.separator(),self.guidebutton,self.optionsbutton,self.setbtn).setSpacing(6)
        panels.importbar(self,b)
        spl=self.split=QSplitter();spl.setHandleWidth(9);spl.setChildrenCollapsible(False);b.addWidget(spl,1)
        self.left=QFrame();self.left.setObjectName('rail');self.left.setMinimumWidth(196)
        l=QVBoxLayout(self.left);l.setContentsMargins(6,5,6,6);l.setSpacing(2)
        self.catalog=label('  Katalog','title')
        row(l,self.catalog,None,tool('refresh','Odśwież widok   ·   F5',self.reload))
        self.nav=QListWidget();self.nav.setObjectName('navigation');self.nav.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.nav.setItemDelegate(NavCell(self));self.nav.setMouseTracking(True);self.nav.setCursor(Qt.PointingHandCursor)
        self.nav.entered.connect(lambda idx:self.nav.viewport().setCursor(Qt.ArrowCursor if idx.data(Qt.UserRole)==('progress19',None) else Qt.PointingHandCursor))
        self.nav.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.nav.itemClicked.connect(self.navpick)
        self.nav.setContextMenuPolicy(Qt.CustomContextMenu);self.nav.customContextMenuRequested.connect(self.sidecontext)
        l.addWidget(self.nav)
        spl.addWidget(self.left)
        self.center=QFrame();self.center.setObjectName('collection');self.center.setMinimumWidth(376)
        m=QVBoxLayout(self.center);m.setContentsMargins(6,6,6,6);m.setSpacing(6)
        self.viewtitle=label('Materiały','title');self.viewtitle.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.find=tool('find','Szukaj   ·   Ctrl+F',self.togglefind,mint)
        self.showplayer=tool('view','Pokaż lub ukryj odtwarzacz',self.toggleplayer)
        self.sidebar=tool('side','Pokaż lub ukryj katalog',self.fliprail)
        self.filter=QComboBox();self.filter.addItems(['Filmy i zdjęcia','Filmy','Zdjęcia','Pomocnicze','Wszystkie pliki'])
        self.filter.currentIndexChanged.connect(self.filterrows)
        row(m,self.sidebar,(self.viewtitle,1),self.filter,self.find,self.showplayer).setSpacing(6)
        self.joinbar=QFrame();self.joinbar.setStyleSheet('QFrame {background:#162e31;border-radius:6px;}')
        strip=QHBoxLayout(self.joinbar);strip.setContentsMargins(8,3,5,3)
        self.joinhint=label('Wybierz skróty do połączenia','tag');self.joinhint.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.tripfilter=QComboBox();self.tripfilter.setFixedWidth(154);self.tripfilter.setToolTip('Wyprawa do połączenia')
        self.tripfilter.currentIndexChanged.connect(self.filterrows);strip.addWidget(self.tripfilter)
        self.alljoin=btn('Zaznacz wszystkie',self.checkjoin);strip.addWidget(self.joinhint,1);strip.addWidget(self.alljoin)
        m.addWidget(self.joinbar)
        self.search=QLineEdit();self.search.setPlaceholderText('Nazwa, data lub folder  ·  Esc zamyka');self.search.setClearButtonEnabled(True)
        self.search.setObjectName('find');self.search.setAcceptDrops(False);m.addWidget(self.search);self.search.hide();self.search.textChanged.connect(self.filterrows)
        self.search.installEventFilter(self)
        self.stack=QStackedWidget();m.addWidget(self.stack,1)
        self.table=t=QTableView();t.setShowGrid(False);t.setAlternatingRowColors(True)
        self.model=Model();t.setModel(self.model);t.verticalHeader().hide();self.applyThumbnails()
        self.sorter=ordering.By(self);t.setHorizontalHeader(self.sorter)
        self.sorter.moveSection(6,4)
        t.setItemDelegate(LibraryCell(self));t.setMouseTracking(True)
        t.setContextMenuPolicy(Qt.CustomContextMenu);t.customContextMenuRequested.connect(self.context)
        t.viewport().installEventFilter(self)
        t.clicked.connect(lambda i:self.rowmenu() if i.column()==5 else None)
        t.setAcceptDrops(False);self.nav.setAcceptDrops(False)
        t.setSelectionBehavior(QAbstractItemView.SelectRows);t.setSelectionMode(QAbstractItemView.ExtendedSelection)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
        t.horizontalHeader().setMinimumSectionSize(30)
        t.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        for i,width in enumerate([0,88,75,60,78,30,78]):
            if i:t.setColumnWidth(i,width)
        t.doubleClicked.connect(self.double)
        t.selectionModel().currentRowChanged.connect(self.changed)
        t.selectionModel().selectionChanged.connect(self.controls)
        self.stack.addWidget(t)
        self.empty=label('Najpierw wybierz archiwum.','meta');self.empty.setAlignment(Qt.AlignCenter);self.empty.setWordWrap(True)
        self.stack.addWidget(self.empty);self.stack.setCurrentIndex(1)
        self.countbar=label('','meta');self.countbar.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.countbar.setStyleSheet('background:#1b2b35;color:#a5dccc;border-radius:6px;padding:6px 9px;')
        m.addWidget(self.countbar)
        spl.addWidget(self.center);self.viewer=Viewer(self,btn,label,row,pretty);spl.addWidget(self.viewer)
        spl.setSizes([236,645,410])
        for i,k in enumerate([0,5,4]):spl.setStretchFactor(i,k)
        spl.splitterMoved.connect(self.adapt)
        self.summary=label('','meta')
        self.errors=btn('Uwagi',self.showerrors);self.pause=btn('Zatrzymaj',self.halt);self.resume=btn('Wznów skan',self.resumejob)
        self.bar=QProgressBar();self.bar.setTextVisible(False);b.addWidget(self.bar)
        self.status=label('','meta');self.status.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        footer=QFrame();footer.setObjectName('footer19')
        footer.setStyleSheet('QFrame#footer19{background:#151e29;border-top:1px solid #293847;}')
        b.addWidget(footer)
        bottom=QHBoxLayout(footer);bottom.setContentsMargins(11,3,10,3);bottom.setSpacing(12)
        bottom.addWidget(self.summary);bottom.addWidget(panels.separator())
        self.status.setStyleSheet('color:#a7d6d1;');bottom.addWidget(self.status,1)
        for action in (self.errors,self.resume,self.pause):bottom.addWidget(action)
        self.toast18=QFrame(self);self.toast18.hide();self.toast18.setObjectName('notice18')
        self.toast18.setStyleSheet('QFrame#notice18{background:#193534;border:1px solid #407a70;border-radius:10px;}QLabel{background:transparent;}')
        block=QHBoxLayout(self.toast18);block.setContentsMargins(15,9,10,9);block.setSpacing(12)
        block.addWidget(panels.smallIcon('check',mint))
        self.toastText=label('','strong16');block.addWidget(self.toastText,1)
        self.toastOpen=decorate(btn('Otwórz folder',self.openToast),'folder','Otwórz folder wynikowy',mint)
        block.addWidget(self.toastOpen);block.addWidget(tool('cross','Zamknij powiadomienie',self.toast18.hide))
        self.toastTimer=QTimer(self);self.toastTimer.setSingleShot(True);self.toastTimer.timeout.connect(self.toast18.hide)
        self.renav()
        stills.keys(self,self.viewer)
        self.shortcuts=[]
        for key,fn in [('Ctrl+F',self.togglefind),('Esc',self.escape),('F',self.fullscreen),('Space',self.viewer.toggle),('Left',lambda:self.step(-1)),('Right',lambda:self.step(1)),('Return',lambda:self.navpick(self.nav.currentItem()) if self.nav.hasFocus() else self.viewer.open()),('F5',self.reload),('M',self.viewer.mute),('F2',self.titlebox),('1',lambda:self.mark('keep',True)),('2',lambda:self.mark('later',True)),('3',lambda:self.mark('reject',True)),('0',lambda:self.mark('',True)),('Shift+Right',lambda:self.viewer.seek(self.viewer.slider.value()+5000)),('Shift+Left',lambda:self.viewer.seek(max(0,self.viewer.slider.value()-5000)))]:
            sc=QShortcut(QKeySequence(key),self);sc.activated.connect(lambda fn=fn,key=key:fn() if key in ['Esc','Ctrl+F'] or not self.search.hasFocus() else None);self.shortcuts.append(sc)
        self.controls();QTimer.singleShot(0,self.restorepanels);QTimer.singleShot(0,self.restore_archive)
    def thumb(self,x):
        key=x['path']
        if key not in self.cache:
            self.cache[key]=None
            self.pool.start(Thumbnail(key,key,x['kind'],self.signals))
        return self.cache[key]
    def gotthumb(self,key,img):
        if key not in self.cache:return
        self.cache[key]=img
        if len(self.cache)>400:self.cache.pop(next(iter(self.cache)))
        self.table.viewport().update()
    def fitcount(self):
        full=self.countbar.toolTip()
        room=max(40,self.countbar.width()-22)
        fm=self.countbar.fontMetrics()
        note=full if fm.horizontalAdvance(full)<=room else full.replace('Do zapisu    ·    ','').replace('Czas filmów','Czas').replace('    ','  ')
        if fm.horizontalAdvance(note)>room:note=note.partition('|')[0].rstrip()
        self.countbar.setText(fm.elidedText(note,Qt.ElideRight,room))
    def applyThumbnails(self):
        from handbook import flag
        self.largeThumbs=flag('large19')
        self.table.verticalHeader().setDefaultSectionSize(78 if self.largeThumbs else 54)
        self.table.viewport().update()
    def adapt(self,*args):
        if hasattr(self,'countbar'):self.fitcount()
        width=self.table.width()
        if hasattr(self,'titletext'):self.viewtitle.setText(self.viewtitle.fontMetrics().elidedText(self.titletext,Qt.ElideRight,self.viewtitle.width()-2))
        self.table.setColumnHidden(6,width<632)
        self.table.setColumnHidden(1,width<430)
        self.table.setColumnHidden(4,width<550)
        self.table.setColumnHidden(2,width<475)
        self.showplayer.setIcon(ico('view',mint if self.viewer.isVisible() else pale))
        self.sidebar.setIcon(ico('side',pale if self.compact else mint))
        self.sidebar.setToolTip('Rozwiń katalog' if self.compact else 'Zwiń katalog do ikon')
        self.showplayer.setToolTip('Pokaż podgląd' if self.viewer.isHidden() else 'Ukryj podgląd')
        if self.root:elide(self.archive,str(self.root))
    def resizeEvent(self,e):
        super().resizeEvent(e)
        if hasattr(self,'viewer'):QTimer.singleShot(0,self.adapt)
        if hasattr(self,'toast18') and self.toast18.isVisible():self.placeToast()
    def restorepanels(self):
        from handbook import preferences,flag
        p=preferences()
        self.compact=flag('railSmall')
        self.railwidth=max(196,min(640,p.value('railWidth',236,type=int)))
        self.closedViewer=flag('viewerHidden')
        self.left.setMinimumWidth(54 if self.compact else 196)
        self.left.setMaximumWidth(54 if self.compact else 900)
        self.catalog.setVisible(not self.compact)
        self.viewer.setVisible(not self.closedViewer)
        self.playerRatio=max(.15,min(.8,p.value('viewerRatio',.45,type=float)))
        self.rebalance()
        self.renav();self.adapt()
    def rebalance(self):
        left=54 if self.compact else min(self.railwidth,max(196,self.split.width()-678))
        rem=max(660,self.split.width()-left-18)
        right=round(rem*self.playerRatio)
        self.split.setSizes([left,rem-right,right] if not self.viewer.isHidden() else [left,rem,0])
    def savepanels(self):
        from handbook import preferences
        p=preferences();l,c,r=self.split.sizes()
        if not self.compact and l>=196:self.railwidth=l
        if r>=284 and c>=376:self.playerRatio=r/(c+r)
        for k,v in [('railSmall',self.compact),('railWidth',self.railwidth),('viewerRatio',self.playerRatio),('viewerHidden',self.viewer.isHidden())]:p.setValue(k,v)
        p.sync()
    def animate(self,idx,opening):
        from PySide6.QtCore import QVariantAnimation,QEasingCurve
        ctrl=self.left if idx==0 else self.viewer
        l,c,r=self.split.sizes();total=c+r
        begin=[l,c,r][idx] if not ctrl.isHidden() else 0
        target=(min(self.railwidth,max(196,self.split.width()-678)) if opening else 54) if not idx else (min(total-376,max(284,round(self.playerRatio*total))) if opening else 0)
        self.anim=QVariantAnimation(self);self.anim.setDuration(165);self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.setStartValue(begin);self.anim.setEndValue(target)
        self.sidebar.setEnabled(False);self.showplayer.setEnabled(False)
        def change(n):
            ctrl.setFixedWidth(max(1,n))
            if idx:self.split.setSizes([l,max(376,total-n),n])
            else:self.split.setSizes([n,max(376,c+l-n),r])
        def finish():
            if idx:
                if not opening:ctrl.hide()
                ctrl.setMaximumWidth(16777215);ctrl.setMinimumWidth(284)
            elif opening:
                ctrl.setMaximumWidth(900);ctrl.setMinimumWidth(196);self.catalog.show()
            self.sidebar.setEnabled(True);self.showplayer.setEnabled(True)
            self.rebalance();self.adapt();self.anim.deleteLater()
        change(begin);ctrl.show()
        self.anim.valueChanged.connect(change);self.anim.finished.connect(finish);self.anim.start()
    def toggleplayer(self):
        if self.big:self.fullscreen()
        self.savepanels();self.viewer.pause();self.animate(2,self.viewer.isHidden())
    def fliprail(self):
        self.savepanels();self.compact=not self.compact;self.catalog.hide()
        self.renav();self.animate(0,not self.compact)
    def titlebox(self):fields.destination_dialog(self)
    def summary17(self):
        import dialogs17
        dialogs17.summary(self)
    def daybox(self,x):
        if self.stills.pending:return self.message('Trwa zapis zdjęcia. Zaczekaj chwilę.')
        if not x or self.worker or not x.get('day') or x['hash'] not in self.groups:return
        folder,album=self.groups[x['hash']];day=x['day']
        d,b=fields.popup(self,'Nazwa folderu wynikowego',670)
        desc=label('Dodaj opis do daty. W tym folderze program zapisze skróty i kopie oryginałów z wybranego dnia.','meta')
        desc.setWordWrap(True);b.addWidget(desc)
        data=fields.card(b)
        fields.heading(data,'source','Folder źródłowy','#a5caff')
        source=label(str(folder));source.setWordWrap(True);source.setTextInteractionFlags(Qt.TextSelectableByMouse);data.addWidget(source)
        fields.heading(data,'folder','Folder wyprawy','#cfbdff',album)
        data=fields.card(b)
        folderpath=archive_path(self.root,album)
        existing=[p for p in folderpath.glob(day+'*') if p.is_dir() and (len(p.name)==10 or p.name[10] in ' _-–.')]
        before=existing[0].name if len(existing)==1 else workflow.daypath(self.c,folder,day)
        field=QLineEdit(before[10:].strip());field.setMaxLength(70);field.setPlaceholderText('Miejsce lub opis dnia')
        field.setPlaceholderText('np. Przeprawa przez rzekę')
        dateLabel=label('Data nagrania','meta');dateLabel.setFixedWidth(137)
        row(data,dateLabel,(label('Opis folderu (opcjonalnie)','meta'),1))
        value=label(day,'title');value.setFixedWidth(137);row(data,value,(field,1))
        data.addWidget(label('Docelowa lokalizacja','meta'))
        preview=label('','tag');preview.setTextInteractionFlags(Qt.TextSelectableByMouse);preview.setWordWrap(True);data.addWidget(preview)
        prompt=label('Zmiana nazwy obejmie cały folder wynikowy wraz z zawartością. Pliki źródłowe pozostaną bez zmian.' if existing else 'Data pochodzi z nagrania. Pliki źródłowe pozostaną bez zmian.','meta')
        prompt.setWordWrap(True);b.addWidget(prompt)
        ok=btn('Zapisz nazwę folderu',d.accept,True);row(b,None,btn('Anuluj',d.reject),ok)
        def update():
            try:
                name=(day+' '+workflow.clean(field.text())).strip()
                preview.setText(str(folderpath/name));ok.setEnabled(name!=before)
            except ValueError as ex:ok.setEnabled(False);preview.setText(str(ex))
        field.textChanged.connect(update);update();field.setFocus()
        if d.exec() and ok.isEnabled():
            self.viewer.clear();self.launch('day',None,(folder,album,day,field.text()))
    def commitChoice(self,y):
        if self.worker or not self.c:return
        x=self.viewer.current
        if not x or x['hash']!=y['hash']:return
        try:
            with self.c:outputs.save(self.c,y)
            for z in (x,self.byhash[x['hash']]):
                for k in ('want','original','outcopy','outclip','review','title'):z[k]=y[k]
            self.session.reviewed.add(y['hash'])
            self.renav();self.viewer.drawer.fill();self.table.viewport().update();self.controls()
            if self.mode in ('originals','reject','later') or self.mode=='keep' and not y['review']:self.filterrows()
            self.message('Zmieniono ustawienia. Pliki powstaną po zatwierdzeniu zapisu.')
        except Exception as e:self.viewer.stylepick();self.warning(e)
    def setOutput(self,on,key):
        x=self.viewer.current
        if not x or x['kind']!='Filmy' or self.worker:return
        y=dict(x);y[key]=on
        if on:
            y['review']='keep'
            if not x.get('want') and not x['clip'].get('dest') and x['review']!='keep':y['want']=True
        elif not y['want'] and not y['original'] and not (y['dest'] or y['clip'].get('dest')):y['review']=''
        self.commitChoice(y)
    def requestcopy(self,on):self.setOutput(on,'original')

    def togglejoin(self,x):
        if self.mode!='clips' or self.worker:return
        if x['review']=='reject':self.message('Najpierw zmień ocenę odrzuconego filmu.');return
        self.mergeids.symmetric_difference_update({x['hash']})
        self.table.viewport().update();self.controls()
    def checkjoin(self):
        rows=[x for x in self.model.rows if x['review']!='reject']
        keys={x['hash'] for x in rows}
        if keys<=self.mergeids:self.mergeids-=keys
        else:self.mergeids|=keys
        self.table.viewport().update();self.controls()
    def escape(self):
        if self.big:self.fullscreen()
        elif self.search.isVisible():self.togglefind()
        else:self.table.setFocus()
    def eventFilter(self,obj,e):
        from PySide6.QtCore import QEvent
        if obj is self.table.viewport() and self.mode=='clips' and e.type() in (QEvent.MouseButtonPress,QEvent.MouseButtonDblClick) and e.button()==Qt.LeftButton:
            index=self.table.indexAt(e.position().toPoint())
            if index.isValid() and index.column()==0 and e.position().x()<33:
                if e.type()==QEvent.MouseButtonPress:self.togglejoin(self.model.rows[index.row()])
                return True
        if obj is self.search and e.type()==QEvent.ShortcutOverride and e.key() not in (Qt.Key_Escape,Qt.Key_F if e.modifiers()==Qt.ControlModifier else -1):
            e.accept();return True
        return super().eventFilter(obj,e)
    def togglefind(self):
        if self.big:self.fullscreen()
        if self.search.isVisible():self.search.hide();self.search.clear();self.table.setFocus()
        else:self.search.show();self.search.setFocus()
    def controls(self,*_):
        if self.during:return
        active=bool(self.c);idle=not self.worker
        self.pickroot.setEnabled(idle);self.pickroot.setVisible(active)
        self.countbar.setVisible(active)
        self.selectbtn.setVisible(not active);self.selectbtn.setEnabled(idle)
        for w in (self.folderbtn,self.filesbtn,self.target,self.filter,self.find):w.setVisible(active)
        self.filter.setVisible(active and self.mode not in ('clips','batch','edited'))
        for w in (self.shorts,self.merge,self.copybtn):w.setVisible(active);w.setEnabled(idle and bool(self.model.rows))
        joining=active and self.mode=='clips'
        self.merge.setVisible(joining);self.joinbar.setVisible(joining)
        self.shorts.setVisible(active and not joining and self.mode!='originals')
        self.copybtn.setVisible(active and not joining)
        self.copybtn.setText('Kopiuj oryginały' if self.mode=='originals' else 'Kopiuj…')
        if joining:
            keys={x['hash'] for x in self.model.rows if x['review']!='reject'}
            n=len(self.mergeids & keys)
            self.merge.setText(f'Połącz skróty  ({n})');self.merge.setEnabled(idle and n>=2)
            self.merge.setIcon(ico('merge','#102926' if n>=2 and idle else pale))
            self.merge.setStyleSheet('background:#62deb9;color:#122820;' if n>=2 and idle else '')
            self.joinhint.setText(f'Do połączenia  {n}   ·   według daty' if n else 'Zaznacz skróty po lewej')
            self.alljoin.setText('Wyczyść wybór' if keys and keys<=self.mergeids else 'Zaznacz wszystkie')
            self.alljoin.setEnabled(bool(keys and idle))
        self.viewer.stylepick()
        self.viewer.edit.setEnabled(bool(idle and self.viewer.source and self.viewer.current and hl.supports(self.viewer.current) and self.viewer.current['duration']))
        self.pause.setVisible(not idle);self.bar.setVisible(not idle)
        self.pause.setEnabled(bool(self.worker and not self.worker.stopflag.is_set()))
        self.resume.setVisible(idle and bool(self.waiting))
        self.errors.setVisible(bool(self.errorslist));self.errors.setText(f'Uwagi ({len(self.errorslist)})')
        for action in self.menuacts:action.setEnabled(active and idle)
        if active:
            self.importTitle.setText('Przeciągnij tutaj foldery lub pliki')
            self.hint.setText('Skanowanie nie zmieni oryginałów.')
            rows=self.model.rows
            n=len(targetclips(rows));o=sum(bool(workflow.pending(x)) for x in rows)
            total=sum(x['duration'] or 0 for x in rows if x['kind']=='Filmy')
            note=f'Do zapisu    ·    Nowe skróty  {n}     ·     Pełne kopie  {o}     |     Czas filmów  '+pretty(total)
            if joining:note=f'Wybrane skróty  {len(keys & self.mergeids)}    ·    Czas filmu  '+pretty(sum(x['clip'].get('seconds') or 0 for x in rows if x['hash'] in self.mergeids))
            self.countbar.setToolTip(note);self.fitcount()
            self.shorts.setEnabled(bool(idle and any(x['kind']=='Filmy' for x in rows)))
            only=o and not n
            self.shorts.setText('Zapisz oryginały…' if only else 'Automatyczne skróty…')
            self.shorts.setIcon(ico('original' if only else 'auto','#112d24' if idle else pale))
            count=len(self.table.selectionModel().selectedRows())
            self.summary.setText(self.totals+(f'    ·    Zaznaczono {count}' if count>1 else ''))
    def oldtimes(self):
        token=self.timeToken=object()
        seen={(h,p):m for h,p,m in self.c.execute('select hash,path,mt from seen order by job')}
        old=[(x['hash'],Path(x['path']),x['n'],seen.get((x['hash'],x['path']))) for x in self.records if x['day'] and not x['timed'] and x['kind']!='Pomocnicze']
        self.toTime=old
        if old:self.nextTimes()
    def nextTimes(self):
        chunk=self.toTime[:40];del self.toTime[:40]
        self.pool.start(ordering.ReadTimes(chunk,self.timeToken,self.timeEvents))
    def gottimes(self,token,data):
        if self.timeToken!=token or not self.c:return
        if self.worker:
            QTimer.singleShot(500,lambda:self.gottimes(token,data));return
        try:
            with self.c:self.c.executemany('insert or ignore into camera16 values(?,?)',data.items())
        except sqlite3.Error:return
        for x in self.records+self.model.rows:
            if x['hash'] in data:x['clock']=data[x['hash']] or x.get('clock','')
        if self.viewer.current and self.viewer.current['hash'] in data:
            self.viewer.drawer.fill()
        if self.toTime:self.nextTimes()
        elif self.sorter.column==1:self.sorter.order()
        else:self.table.viewport().update()
    def reload(self):
        if self.c and not self.worker:self.cache.clear();self.jobs()
    def jobs(self,selected=None):
        self.waiting=[r[0] for r in self.c.execute("select id from jobs where state!='Zakończono' order by id desc")]
        self.records=overview(self.c,None);self.clipmap=hl.history(self.c);self.groups=trips.mapping(self.c)
        self.errorslist=issues(self.c,None)
        usage=shutil.disk_usage(self.root)
        self.space.setText(human(usage.free)+' wolne')
        self.capacity.show();self.capacity.setValue(round(100*usage.used/max(usage.total,1)))
        self.capacity.setToolTip('Zajęte  '+human(usage.used)+'   /   '+human(usage.total))
        with self.c:self.c.execute('create table if not exists camera16(hash text primary key,clock text)')
        clocks=dict(self.c.execute('select hash,clock from camera16'))
        self.totals=''
        self.paths=defaultdict(dict);self.aliases=trips.labels(self.c);self.allpaths=defaultdict(set)
        roots=defaultdict(set)
        for j,p in self.c.execute('select job,path from roots'):roots[j].add(Path(p))
        self.latest=self.c.execute("select max(id) from jobs where state='Zakończono'").fetchone()[0]
        self.lastpaths={}
        for h,j,p in self.c.execute('select hash,job,path from seen order by job'):
            f=Path(p);self.allpaths[h].add(p)
            folder=f.parent if f in roots[j] else next((d for d in f.parents if d in roots[j]),f.parent)
            self.paths[folder].setdefault(h,p)
            if j==self.latest:self.lastpaths.setdefault(h,p)
        self.online={p:p.is_dir() for p in self.paths}
        with self.c:self.c.execute("create table if not exists review13(hash text primary key,decision text,fav integer)")
        choices=workflow.setup(self.c);plans=outputs.setup(self.c);self.stills.refresh()
        reviews={row[0]:(row[1],row[2]) for row in self.c.execute("select * from review13")}
        self.byhash={r['hash']:r for r in self.records}
        self.sides=defaultdict(set)
        for x in self.records:
            h=x['hash'];x['clip']=self.clipmap.get(h,{})
            x['timed']=h in clocks
            x['clock']=clocks.get(h) or recorded_time(Path(x['path']),{},x['day'])
            x['trip']=self.groups.get(h,(None,Path(x['path']).parent.name))[1]
            x['review'],x['fav']=reviews.get(h,('',0))
            x['want'],x['outclip'],x['outcopy']=plans.get(h,(False,'',''))
            x['title'],x['original'],x['mutes']=choices.get(h,('',False,[]))
            if x['review']=='reject':self.mergeids.discard(h)
            if x['kind']=='Pomocnicze':
                for p in self.allpaths[h]:
                    self.sides[str(Path(p).with_suffix('')).casefold()].add(h)
        if selected and selected==self.latest:
            self.mode='last';self.group=None;self.resetfilters()
        self.resultdirs={}
        self.movies17=[self.root/p for p, in self.c.execute('select dest from combined17')]
        self.known18,self.stale18=outputs.movie_changes(self.root,self.c,self.clipmap)
        for x in self.records:
            for dest in (x['dest'],x['clip'].get('dest')):
                if dest:
                    folder=(self.root/dest).parent
                    self.resultdirs[folder]=self.resultdirs.get(folder,0)+1
        if self.group not in self.paths:self.group=None
        if not self.records:self.mode='all'
        previous=self.tripfilter.currentData()
        self.tripfilter.blockSignals(True);self.tripfilter.clear();self.tripfilter.addItem('Wszystkie wyprawy',None)
        readyids={x['hash'] for x in self.records if ready(x)}
        for path,files in sorted(self.paths.items(),key=lambda i:str(i[0]).casefold()):
            if readyids.intersection(files):
                self.tripfilter.addItem(self.aliases.get(path,trips.default(path)),str(path))
                self.tripfilter.setItemData(self.tripfilter.count()-1,str(path),Qt.ToolTipRole)
        self.tripfilter.setCurrentIndex(max(0,self.tripfilter.findData(previous)))
        self.tripfilter.setVisible(self.tripfilter.count()>2);self.tripfilter.blockSignals(False)
        self.mergeids.intersection_update({x["hash"] for x in self.records if ready(x)})
        self.renav()
        self.filterrows();self.adapt()
    def resetfilters(self):
        for w in (self.search,self.filter):w.blockSignals(True)
        self.search.clear();self.search.hide();self.filter.setCurrentIndex(0)
        for w in (self.search,self.filter):w.blockSignals(False)
    def renav(self):
        n=self.nav;scroll=n.verticalScrollBar().value();n.blockSignals(True);n.clear()
        def add(text,key,icon,count=None,co=pale,depth=0,kind='filter',tip=''):
            i=QListWidgetItem(text);i.setToolTip(tip or text)
            i.setData(Qt.UserRole,key)
            i.setData(Qt.UserRole+1,(icon,count,co,depth,kind))
            if self.compact:i.setToolTip(text+('  ·  '+str(count) if count is not None else '')+('\n'+tip if tip else ''))
            i.setSizeHint(QSize(29,(12 if self.compact else 39) if kind=='section' else 34))
            if kind=='progress':i.setFlags(Qt.NoItemFlags);i.setSizeHint(QSize(29,40))
            n.addItem(i)
            if key==(self.mode,self.group):n.setCurrentItem(i)
        def section(name):
            add(name,('fold',name),'right' if name in self.folds else 'down',kind='section')
            return name not in self.folds
        media=[x for x in self.records if x['kind']!='Pomocnicze']
        if section('Materiały'):
            add('Wszystkie materiały',('all',None),'library',len(media),tip='Filmy i zdjęcia. Filtr typów pokazuje również pliki pomocnicze.')
            add('Gotowe skróty',('clips',None),'clip',sum(map(ready,media)),'#8dbffe')
            add('Edytowane',('edited',None),'edited',sum(x['clip'].get('analysis')=='Ręcznie' for x in media),'#c4a4ff')
            if self.latest:add('Ostatni skan',('last',None),'scan',sum(x['hash'] in self.lastpaths for x in media))
            if self.batch:add('Ostatnie skróty',('batch',None),'cut',len(self.batch))


        if section('Foldery źródłowe'):
            kinds={r['hash']:r['kind'] for r in self.records};last=None
            for folder in sorted(self.paths,key=lambda q:(q.anchor,str(q).casefold())):
                disk=folder.drive or 'Dysk lokalny'
                if disk!=last:
                    add(disk,('fold',disk),('right' if disk in self.folds else 'down','disk'),kind='disk')
                    last=disk
                if disk in self.folds:continue
                title=self.aliases.get(folder,trips.default(folder))
                online=self.online.get(folder,False)
                howmany=sum(kinds.get(h)!='Pomocnicze' for h in self.paths[folder])
                add(title+('' if online else ' · offline'),('folder',folder),'folder' if online else 'offline',howmany,mint if online else '#7c8897',1,'folder',str(folder))
        if section('Foldery wynikowe'):
            warn=bool(getattr(self,'stale18',{}))
            add('Połączone filmy',('movies',None),'later' if warn else 'merge',len(self.movies17) or None,'#ffca81' if warn else '#c7adff',kind='movies',tip='W części filmów użyto wcześniejszych wersji skrótów.' if warn else 'Lista zapisanych filmów zbiorczych')
            add('Zdjęcia z filmów',('stills',None),'camera',self.stills.count,'#c7adff',tip='Zapisane klatki   ·   S zapisuje zdjęcie z filmu')
            for d,number in sorted(self.resultdirs.items(),key=lambda z:str(z[0]).casefold()):
                title=d.name if d.parent==self.root else d.name+'  ·  '+d.parent.name
                add(title,('results',d),'output',number,'#ceb4ff',tip=str(d))
        total=len(media);done=sum(bool(x['review'] or x.get('original')) for x in media)
        self.selectionCount=(done,total)
        if section('Twoja selekcja'):
            if not self.compact:
                add(f'Oceniono  {done} z {total}',('progress19',None),'check',kind='progress',
                    tip='Filmy i zdjęcia z przypisaną decyzją w całym archiwum, w tym „Do oceny”.')
            add('Bez decyzji',('unseen',None),'blank',sum(not x['review'] and not x.get('original') for x in media))
            for k,title in [('keep','Zachowane'),('later','Do oceny'),('reject','Do usunięcia')]:
                _,icon,color,_=marks[k]
                add(title,(k,None),icon,sum(x['review']==k or k=='keep' and bool(x.get('original')) for x in media),color)
        if section('Operacje'):
            add('Oryginały do kopii',('originals',None),'original',sum(bool(workflow.pending(x)) for x in media),mint,tip='Oryginały do skopiowania')
            bad=sum(problem(x) for x in self.records)
            if bad:add('Błędy i brak daty',('bad',None),'later',bad,'#f3c470')
        n.blockSignals(False);n.verticalScrollBar().setValue(scroll)
    def navpick(self,item):
        if not item or not self.c:return
        action,key=item.data(Qt.UserRole)
        if action=='progress19':return
        if action=='fold':
            self.folds.symmetric_difference_update({key});preferences().setValue('panels/folds',list(self.folds));self.renav();return
        if action=='results':self.renav();self.openpath(Path(key));return
        if action=='stills':
            import stills
            self.renav();stills.gallery(self);return
        if action=='movies':
            self.renav();self.moviesdialog();return
        menu=not self.compact and action=='folder' and self.nav.viewport().mapFromGlobal(QCursor.pos()).x()>self.nav.viewport().width()-27
        self.mode,self.group=action,key;self.resetfilters();self.message('') if not self.worker else None
        if self.mode=='bad':self.filter.setCurrentIndex(4)
        self.filterrows(autoplay=self.mode in ('clips','batch'))
        self.table.setFocus()
        if menu:self.foldermenu(key)
    def sidecontext(self,pos):
        item=self.nav.itemAt(pos)
        if not item:return
        act,key=item.data(Qt.UserRole)
        if act=='folder':self.foldermenu(key)
    def foldermenu(self,key):
        m=QMenu(self)
        m.addAction(ico('folder'),'Otwórz folder źródłowy',lambda:self.openpath(key))
        out=archive_path(self.root,self.aliases.get(key,trips.default(key)))
        m.addAction(ico('open'),'Otwórz folder wyprawy',lambda:self.openpath(out)).setEnabled(out.is_dir())
        def rename():
            self.group=key;self.mode='folder';self.resetfilters();self.renav();self.filterrows();self.albumdialog()
        m.addAction(ico('edit'),'Zmień nazwę wyprawy…',rename).setEnabled(not self.worker and any(g[0]==key for g in self.groups.values()))
        m.addAction(ico('refresh'),'Skanuj ponownie',lambda:self.add([key])).setEnabled(key.is_dir())
        m.exec(QCursor.pos());m.deleteLater()
    def reveal(self,p):
        if not p or not p.exists():self.warning('Brak pliku. Podłącz dysk źródłowy.');return
        try:
            if os.name=='nt':subprocess.Popen([str(Path(os.environ['WINDIR'])/'explorer.exe'),'/select,',str(p)])
            else:self.openpath(p.parent)
        except Exception as e:self.warning(e)
    def mark(self,k,bulk=False,retain=False):
        if not self.c or not self.viewer.current or k not in ('','reject','later','keep'):return
        if self.worker:self.message('Poczekaj na zakończenie zadania, aby zmienić decyzję.');return
        selected=self.table.selectionModel().selectedRows()
        rows=[self.model.rows[r.row()] for r in selected] if bulk and selected else [self.viewer.current]
        rows=[x for x in rows if x['kind']!='Pomocnicze']
        if not rows:return
        try:
            with self.c:
                for x in rows:
                    y=dict(x,review=k,want=k=='keep' and x['kind']=='Filmy',original=bool(k=='keep' and x.get('original')))
                    outputs.save(self.c,y)
            for x in rows:
                for z in (x,self.byhash[x['hash']]):
                    z.update(review=k,want=k=='keep' and x['kind']=='Filmy',original=bool(k=='keep' and x.get('original')))
                self.session.reviewed.add(x['hash'])
                if k=='reject':self.mergeids.discard(x['hash'])
            self.controls();self.renav();self.table.viewport().update();self.viewer.drawer.fill()
            if self.mode in ('originals','unseen',*marks) and not (self.mode=='unseen' and k=='keep' and retain):
                pos=self.table.currentIndex().row()
                self.filterrows()
                if self.model.rows and not any(r['hash']==rows[0]['hash'] for r in self.model.rows):
                    self.table.selectRow(min(pos,len(self.model.rows)-1))
                    if self.big and self.viewer.autostart and self.viewer.video and not self.viewer.player.isPlaying():self.viewer.toggle()
            note='Tylko oznaczenie. Pliki pozostają na dysku.' if k=='reject' else 'Zapisano wybór.'
            self.message(note)
        except Exception as exc:self.warning(exc)
    def context(self,pos):
        idx=self.table.indexAt(pos)
        if not idx.isValid():return
        if not self.table.selectionModel().isRowSelected(idx.row(),QModelIndex()):self.table.selectRow(idx.row())
        elif idx.row()!=self.table.currentIndex().row():
            self.table.selectionModel().setCurrentIndex(idx,QItemSelectionModel.NoUpdate)
        self.rowmenu()
    def rowmenu(self):
        x=self.viewer.current
        if not x:return
        v=self.viewer;m=QMenu(self);count=len(self.table.selectionModel().selectedRows())
        def add(ic,txt,fn,on=True,color=pale):
            a=m.addAction(ico(ic,color),txt,fn);a.setEnabled(bool(on))
        if count<=1:
            add('open','Otwórz oryginał',lambda:self.openoriginal(x),v.source)
            add('source','Pokaż oryginał w Eksploratorze',lambda:self.reveal(v.source),v.source)
            if v.cut:
                add('clip','Otwórz skrót',lambda:self.openpath(v.cut))
                add('output','Pokaż skrót w Eksploratorze',lambda:self.reveal(v.cut))
                add('compare','Porównaj ujęcia',v.compareBoth,v.source)
            if x['kind']=='Filmy':
                add('edit','Edytuj ujęcia…',self.edit,v.edit.isEnabled(),mint)

            m.addSeparator()
            if x['kind']=='Filmy':
                add('edit','Tytuł i nazwa skrótu…    F2',self.titlebox,not self.worker)
                if self.mode=='clips':add('merge','Odznacz z łączenia' if x['hash'] in self.mergeids else 'Dodaj do łączenia',lambda:self.togglejoin(x),x['review']!='reject')
            if x.get('day'):add('folder','Nazwa folderu wynikowego…',lambda:self.daybox(x),not self.worker)
        else:m.addAction('Zaznaczono  '+str(count)).setEnabled(False)
        for k,(t,ic,col,bg) in (marks.items() if count>1 or x['kind']!='Pomocnicze' else []):
            add(ic,'Oznacz do usunięcia' if k=='reject' else t,lambda _=False,k=k:self.mark(k,True),True,col)
        add('clear','Wyczyść decyzję',lambda:self.mark('',True))
        m.exec(QCursor.pos());m.deleteLater()
    def edit(self):
        if self.worker:return
        x=self.viewer.current
        if not x or not self.viewer.edit.isEnabled():return
        from editor import Editor
        self.viewer.pause()
        try:d=Editor(self,x,self.viewer.source)
        except Exception as exc:self.warning(exc);return
        try:
            if d.exec() and d.save.isEnabled():
                y=d.settings17()
                self.viewer.clear()
                self.launch('edit',None,(y,d.parts,d.title.text(),d.mutes))
        except (ValueError,OSError) as exc:self.warning(str(exc))
        finally:d.shutdown();d.deleteLater()
    def fullscreen(self):
        if self.big:self.cinema.reject();return
        if not self.viewer.current or not self.viewer.path or self.viewer.current['kind']=='Pomocnicze':return
        self.big=True
        self.cinema=Cinema(self)
        self.cinema.showFullScreen()
        if self.viewer.autostart and self.viewer.video and not self.viewer.player.isPlaying():self.viewer.toggle()
    def clearview(self):
        self.mode='all';self.group=None;self.resetfilters();self.jobs()
    def filterrows(self,*_,autoplay=False):
        if not self.c:return
        mode=self.mode;group=self.group
        current=self.currentrow()
        paths=self.paths.get(group,{}) if group else self.lastpaths if mode=='last' else None
        if mode=='batch':paths=self.batchpaths
        if mode=='clips' and self.tripfilter.currentData():paths=self.paths.get(Path(self.tripfilter.currentData()),{})
        self.localpaths=paths
        title={'keep':'Zachowane','later':'Do oceny','reject':'Do usunięcia','edited':'Edytowane','unseen':'Bez decyzji','originals':'Oryginały do kopii','all':'Materiały','clips':'Gotowe skróty','last':'Ostatnio dodane','bad':'Do sprawdzenia','batch':'Ostatnie skróty'}.get(mode,'Folder')
        if group:title=self.aliases.get(group,trips.default(group))
        self.viewtitle.setToolTip(str(group or title));self.viewtitle.setText(title)
        self.titletext=title
        QTimer.singleShot(0,self.adapt)
        self.filter.setVisible(mode not in ('clips','batch','edited'))
        rows=[];query=self.search.text().casefold().strip();k=self.filter.currentIndex()
        for x in self.records:
            h=x['hash']
            if paths is not None:
                if h not in paths:continue
                x=dict(x,path=paths[h])
                if group:x['trip']=self.aliases.get(group,trips.default(group))
            if mode in marks and x['review']!=mode and not (mode=='keep' and x.get('original')) or mode=='unseen' and (x['review'] or x.get('original')) or mode=='originals' and not workflow.pending(x) or mode=='edited' and x['clip'].get('analysis')!='Ręcznie':continue
            if mode=='clips' and not ready(x) or mode=='batch' and (not ready(x) or h not in self.batch) or mode=='bad' and not problem(x):continue
            if (not k and x['kind']=='Pomocnicze') or (0<k<4 and x['kind']!=self.filter.itemText(k)):continue
            if query:
                corpus=[x.get('title',''),x['path'],x['day'] or '',self.groups.get(h,(None,''))[1],title]
                if paths is None:corpus.extend(self.allpaths[h])
                if query not in ' '.join(corpus).casefold():continue
            rows.append(x)
        self.sorter.sortrows(rows)
        self.during=True;self.model.set(rows);self.stack.setCurrentIndex(0 if rows else 1)
        self.empty.setText('Przeciągnij folder z filmami do okna.\nPo skanie zaznacz skrót lub oryginał i kliknij „Automatyczne skróty”.' if not self.records else 'Brak pasujących plików.' if mode!='clips' else 'Tu pojawią się utworzone skróty.')
        i=0 if autoplay or not current else next((i for i,x in enumerate(rows) if x['hash']==current['hash']),0)
        if rows:self.table.selectRow(i);self.table.scrollTo(self.model.index(i,0))
        self.during=False
        films=[x for x in rows if x['kind']=='Filmy']
        self.totals=f'Filmy  {len(films)}   ·   Zdjęcia  {sum(x["kind"]=="Zdjęcia" for x in rows)}   ·   Skróty  {sum(map(ready,films))}   ·   Razem  {human(sum(x["n"] for x in rows))}'
        if mode=='reject':self.message('Oznaczone do usunięcia. Pliki wciąż są na dysku.')
        self.controls();self.filter.setVisible(mode not in ('clips','batch','edited'))
        if autoplay and self.viewer.isHidden():autoplay=False
        self.bindrow(autoplay and self.viewer.autostart)
    def bindrow(self,play=False):
        i=self.table.currentIndex().row()
        x=self.model.rows[i] if 0<=i<len(self.model.rows) else None
        self.viewer.bind(x,self.mode in ('clips','batch','edited') or bool(x and getattr(self,'afteredit',None)==x['hash']),play)
        self.viewer.previous.setEnabled(i>0);self.viewer.next.setEnabled(0<=i<len(self.model.rows)-1)
        self.controls()
    def changed(self,*_):
        if self.during:return
        self.bindrow(self.viewer.autostart and not self.viewer.isHidden())
    def step(self,delta,auto=False):
        i=self.table.currentIndex().row()+delta
        while 0<=i<len(self.model.rows):
            x=self.model.rows[i]
            if not auto or ready(x) and self.clipfile(x):
                clip=auto or self.mode in ('clips','batch') or self.viewer.mode=='clip' and ready(x)
                self.during=True;self.table.selectRow(i);self.table.scrollTo(self.model.index(i,0));self.during=False
                self.viewer.bind(x,clip,bool(auto or self.viewer.autostart or self.viewer.player and self.viewer.player.isPlaying()))
                self.viewer.previous.setEnabled(i>0);self.viewer.next.setEnabled(i<len(self.model.rows)-1)
                return
            i+=delta
    def double(self,index):
        if index.column()==5:return
        self.viewer.show()
        self.viewer.load('clip' if ready(self.model.rows[index.row()]) and index.column() in (3,4) else self.viewer.mode,True)
    def sidesfor(self,x):
        p=Path(x['path']);key=str(p.with_suffix('')).casefold()
        sides=set(self.sides.get(key,()))
        if re.fullmatch('g[hx][0-9]{6}',p.stem,re.I):
            sides.update(self.sides.get(str(p.with_name('GL'+p.stem[2:])).casefold(),()))
        return sides
    def openToast(self):
        self.toast18.hide();self.openpath(self.toastPath)
    def placeToast(self):
        width=min(self.width()-36,max(420,self.toast18.sizeHint().width()))
        self.toast18.setGeometry((self.width()-width)//2,self.height()-98,width,59)
    def notifySave(self,title,folder):
        self.toastPath=folder
        self.toastOpen.setToolTip(str(folder))
        self.toastText.setText(title)
        self.toast18.show();self.toast18.raise_();self.placeToast()
        self.toastTimer.start(6000)
    def notifyResult(self,w):
        if w.paused or w.op not in ('edit','clips','join','copy','rename','day'):return
        if w.op=='join' and getattr(w,'result',None):
            self.notifySave('Połączony film został zapisany',w.result.parent);return
        if w.op=='edit' and getattr(w,'result',None):
            h=w.kinds[0]['hash']
            count=sum(h in ids for ids in self.stale18.values())
            msg='Zastąpiono skrót' if w.kinds[0].get('replace18') else 'Zapisano nowy skrót'
            if count:msg+='   ·   Wcześniejsza wersja w połączonych filmach ('+str(count)+')'
            self.notifySave(msg,w.result.parent);return
        if w.op=='rename':
            if w.kinds[0]['clip'].get('dest'):self.notifySave('Zapisano nazwę i folder skrótu',w.kinds[2].parent)
            return
        if w.op=='day':
            folder,album,day,caption=w.kinds
            dest=self.root/album/workflow.daypath(self.c,folder,day)
            if dest.is_dir():self.notifySave('Zapisano nazwę folderu',dest)
            return
        dirs=set();n=0
        for x in self.records:
            before,check=self.session.before.get(x['hash'],(None,None))
            for path,new in [(x['dest'],not before),(x['clip'].get('dest'),check!=x['clip'].get('checksum'))]:
                if path and new:dirs.add((self.root/path).parent);n+=1
        if n:
            folder=next(iter(dirs)) if len(dirs)==1 else self.root
            if len(dirs)>1:
                try:folder=Path(os.path.commonpath(list(dirs)))
                except ValueError:pass
            self.notifySave('Zapisano pliki ('+str(n)+')'+('   ·   Foldery ('+str(len(dirs))+')' if len(dirs)>1 else ''),folder)
    def finished(self):
        w=self.worker;self.worker=None;w.deleteLater()
        if w.paused:self.pending=[]
        self.message(w.note)
        try:
            if w.op=='join' and getattr(w,'result',None):self.mergeids.clear()
            if w.op=='clips':
                saved=hl.history(self.c)
                self.batchpaths={x['hash']:x['path'] for x in targetclips(w.kinds[0])}
                self.batchfolder=self.group
                self.batch={h for h in self.batchpaths if saved.get(h,{}).get('dest')}
                if self.batch:self.mode='batch';self.group=None;self.resetfilters()
            self.afteredit=w.kinds[0]['hash'] if w.op=='edit' and not w.paused else None
            self.jobs(w.j if w.op=='scan' else None)
            self.afteredit=None
            self.session.note(self,w)
            self.notifyResult(w)
        except Exception as e:self.controls();self.warning(e);return
        if w.problem:self.warning(w.problem)
        if self.pending:self.nextjob()
    def ranges(self,d,b,skip=False):
        sel=[self.model.rows[idx.row()] for idx in sorted(self.table.selectionModel().selectedRows(),key=lambda i:i.row())]
        a=QRadioButton(f'Widoczne ({len(self.model.rows)})')
        s=QRadioButton(f'Zaznaczone ({len(sel)})');s.setEnabled(bool(sel))
        group=QButtonGroup(d);group.addButton(a);group.addButton(s)
        (s if len(sel)>1 else a).setChecked(True)
        row(b,a,s,None)
        self.skipDecision=QCheckBox('Pomiń oznaczone do usunięcia',d)
        self.skipDecision.setChecked(skip)
        if skip and any(x['review']=='reject' for x in self.model.rows):b.addWidget(self.skipDecision)
        else:self.skipDecision.hide()
        def subset():
            items=sel if s.isChecked() else self.model.rows
            return [x for x in items if x['review']!='reject'] if self.skipDecision.isChecked() else items
        return a,subset
    def taskdialog(self,title):
        d=QDialog(self);d.setWindowTitle('RUBICK Media   /   '+title);d.setMinimumWidth(555)
        b=QVBoxLayout(d);b.setContentsMargins(22,20,22,20);b.setSpacing(14)
        b.addWidget(label(title,'brand'))
        desc=label('Zakres   /   '+str(self.group or self.titletext),'tag');desc.setWordWrap(True);b.addWidget(desc)
        return d,b
    def clipdialog(self):
        if self.worker or not self.c or self.mode=='clips':return
        import dialogs17
        dialogs17.automatic(self)
    def moviesdialog(self):
        try:
            movies=[p for p in self.movies17 if p.is_file() and p.suffix.lower() in ('.mp4','.mkv','.mov')]
            for sub in self.root.iterdir():
                if sub.name=='_SYSTEM' or link(sub) or not sub.is_dir():continue
                for item in sub.glob('*.mp4'):
                    if re.search(r' - (Całość|Skróty)_[0-9a-f]{10}\.mp4$',item.name) and not link(item) and item.is_file():
                        movies.append(item)
            if not movies:
                QMessageBox.information(self,'Połączone filmy','Tu znajdziesz filmy zapisane przez „Połącz skróty”.');return
            d=QDialog(self);d.setWindowTitle('Połączone filmy');d.resize(665,390)
            b=QVBoxLayout(d);b.addWidget(label('Połączone filmy','brand'))
            listing=QListWidget();b.addWidget(listing)
            for item in sorted(set(movies),key=lambda q:q.stat().st_mtime_ns,reverse=True):
                changed=self.stale18.get(item)
                info='Starsze wersje skrótów ('+str(len(changed))+') · Połącz ponownie, aby uwzględnić zmiany' if changed else 'Brak danych o składzie' if item not in self.known18 else 'Zapisano skład filmu'
                it=QListWidgetItem(item.name+'    ·    '+human(item.stat().st_size)+'\n'+info)
                it.setSizeHint(QSize(0,59))
                it.setIcon(ico('later' if changed else 'merge','#ffca81' if changed else '#9ac2ff'))
                if changed:it.setForeground(QColor('#ffcf89'))
                it.setData(Qt.UserRole,str(item))
                names=[Path(self.byhash[h]['path']).name for h in sorted(changed or ()) if h in self.byhash]
                it.setToolTip('\n'.join([str(item)]+names));listing.addItem(it)
            listing.setCurrentRow(0)
            def selected():return Path(listing.currentItem().data(Qt.UserRole))
            def play():self.viewer.pause();self.openpath(selected())
            listing.itemDoubleClicked.connect(lambda *_:play())
            row(b,btn('Zamknij',d.reject),None,btn('Pokaż folder',lambda:self.openpath(selected().parent)),btn('Otwórz film',play,True))
            d.exec()
        except (ValueError,OSError) as exc:self.warning(exc)
    def joindialog(self):
        if self.mode!='clips' or self.worker:return
        import joiner
        rows=[x for x in self.model.rows if x['hash'] in self.mergeids and x['review']!='reject']
        if len(rows)<2:self.message('Zaznacz przynajmniej dwa skróty w pierwszej kolumnie.');return
        common=[f for f,paths in self.paths.items() if all(x['hash'] in paths for x in rows)]
        if self.tripfilter.currentData() and Path(self.tripfilter.currentData()) in common:common=[Path(self.tripfilter.currentData())]
        if len(common)!=1:
            self.warning('Zaznacz skróty z jednej wyprawy.' if not common else 'Te same nagrania są w kilku folderach. Wybierz wyprawę z listy nad tabelą.');return
        title=self.aliases.get(common[0],trips.default(common[0]))
        import dialogs17
        info=[];mixed=False;ref=None;profiles={}
        import convert20
        for x in rows:
            try:
                p=self.clipfile(x)
                if not p:raise ValueError('Brak pliku skrótu.')
                with hl.media(p) as c:
                    _,sig=joiner.profile(c)
                    if ref is None:ref=sig
                    profiles[x['hash']]=convert20.describe(c)
                    if ref!=sig:mixed=True
                    key=workflow.sequence(x,c.metadata.get('creation_time',''))
                info.append((key,x))
            except Exception as e:
                self.warning(Path(x['path']).name+'   ·   '+str(e)+'\nOdznacz ten skrót lub sprawdź plik.');return
        info.sort(key=lambda t:t[0])
        try:dialogs17.combine(self,info,title,mixed,[profiles[x['hash']] for _,x in info])
        except (ValueError,OSError) as exc:self.warning(str(exc))
    def help(self):
        from handbook import Guide
        self.viewer.pause();d=Guide(self);d.exec();d.deleteLater()
    def options(self):
        from handbook import Options
        d=Options(self);d.exec();d.deleteLater()
    def restore_archive(self):
        if self.c is not None or not self.isVisible():
            return
        try:
            state = json.loads(settings_path().read_text(encoding='utf-8'))
            p = Path(state['folder'])
            if not p.is_absolute() or not re.fullmatch('[a-f0-9]{32}', state['id']):
                raise ValueError('Nieprawidłowe ustawienia')
        except FileNotFoundError:
            return
        except (TypeError, KeyError, OSError, ValueError, RuntimeError):
            self.message('Nie udało się odczytać ustawień. Wybierz archiwum ręcznie.')
            return
        try:
            self.attach(p, expected=state['id'])
        except Exception as e:
            elide(self.archive, 'Ostatnie archiwum niedostępne    /    ' + str(p))
            self.empty.setText('Podłącz dysk i kliknij „Wybierz archiwum”.')
            self.message(str(e))


    def message(self,msg):elide(self.status,msg)
    def warning(self,msg):QMessageBox.warning(self,'RUBICK Media',str(msg))
    def select(self):
        p=QFileDialog.getExistingDirectory(self,'Wskaż pusty folder lub archiwum RUBICK')
        if p:self.attach(Path(p))
    def attach(self,p,expected=None):
        if self.stills.pending:return self.message('Trwa zapis zdjęcia. Zaczekaj chwilę.')
        c = lock = None
        try:
            p = p.resolve(strict=True)
            if p == self.root:
                return
            if any((v/'_SYSTEM/indeks.db').is_file() for v in p.parents):
                raise ValueError('Wybierz główny folder archiwum.')
            if expected is not None:
                db = archive_path(p,'_SYSTEM/indeks.db')
                if not db.is_file():
                    raise ValueError('Nie znaleziono zapamiętanego indeksu.')
                with closing(sqlite3.connect(db.as_uri()+'?mode=ro', uri=True, timeout=1)) as check:
                    if ident(check) != expected:
                        raise ValueError('Pod tą ścieżką jest inne archiwum. Wybierz właściwy folder.')
            c = connect(p,init=expected is None)
            identity = ident(c)
            if expected is not None and identity != expected:
                raise ValueError('Zmieniono dysk. Wybierz archiwum ręcznie.')
            lock = QLockFile(str(archive_path(p,'_SYSTEM/otwarte.lock')))
            lock.setStaleLockTime(0)
            if not lock.tryLock(100):
                raise ValueError('Archiwum otwarte w innym oknie. Zamknij je i spróbuj ponownie.')
            c.execute('select * from jobs limit 1').fetchone()
            c.execute('select hash from items join seen using(hash) limit 1').fetchone()
        except Exception as e:
            if lock and lock.isLocked():
                lock.unlock()
            if c is not None:
                c.close()
            if expected is not None:
                raise
            self.warning(e)
            return
        if self.c is not None:
            self.c.close()
            self.lock.unlock()
        self.mergeids.clear();self.tripfilter.blockSignals(True);self.tripfilter.clear();self.tripfilter.blockSignals(False)
        self.root,self.c,self.lock = p,c,lock
        self.group=None;self.mode='all';self.batch=set();self.resetfilters();self.cache.clear()
        self.toast18.hide();self.identity = identity;self.session=outputs.Session()
        self.pending = []
        self.jobs()
        self.oldtimes()
        self.message('Otwarto ostatnie archiwum.' if expected is not None else 'Otwarto archiwum. Możesz dodawać materiały.')
        if expected is None:
            try:
                remember_archive(p,identity)
            except (OSError,ValueError,RuntimeError):
                self.message('Archiwum otwarte. Nie udało się zapamiętać folderu na następny raz.')
    def explore(self):QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.root)))
    def showerrors(self):details(self,'Uwagi do skanowania','\n\n'.join(f'#{r[0]}   {r[1]}\n{r[2]}' for r in self.errorslist))
    def showsources(self):
        rows=self.c.execute('select id,state,skipped,started,path from jobs join roots on jobs.id=roots.job'+(' where id=?' if self.scope else '')+' order by id desc',(self.scope,) if self.scope else ())
        details(self,'Źródła i historia','\n\n'.join(f'#{r[0]}    {r[3]}    {r[1]}    Pominięto w partii: {r[2]}\n{r[4]}' for r in rows))
    def export(self):
        try:
            p=report(self.c,self.root,self.scope)
            QMessageBox.information(self,'Zapisano raport',f'Raport obejmuje całe archiwum i historię skanów.\n\n{p}')
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(p.parent)))
        except Exception as e:self.warning(e)
    def pickdir(self):
        s=QFileDialog.getExistingDirectory(self,'Dodaj folder razem z podfolderami')
        if s:self.add([s])
    def pickfiles(self):
        paths,_=QFileDialog.getOpenFileNames(self,'Dodaj pliki','','Multimedia ('+' '.join('*.'+s for s in sorted(EXTS))+');;Wszystkie pliki (*)')
        if paths:self.add(paths)
    def dragGlow(self,on):
        self.zone.setProperty('over',on);self.zone.style().unpolish(self.zone);self.zone.style().polish(self.zone);self.zone.update()
    def dragLeaveEvent(self,e):
        self.dragGlow(False);e.accept()
    def dragEnterEvent(self,e):
        if self.c and e.mimeData().hasUrls() and all(u.isLocalFile() for u in e.mimeData().urls()):self.dragGlow(True);e.setDropAction(Qt.CopyAction);e.accept()
    def dropEvent(self,e):
        self.dragGlow(False)
        if self.c:
            e.setDropAction(Qt.CopyAction);e.accept()
            self.add([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])
    def add(self,paths):
        try:
            pp=[Path(p).absolute() for p in paths]
            if any(p.resolve().is_relative_to(self.root) for p in pp):raise ValueError('Archiwum docelowe nie może być źródłem.')
            if not pp:return

            j=newjob(self.c,pp);self.pending.append(j)
            if not self.worker:self.nextjob()
            else:self.message(f'Dodano partię {j} do kolejki.')
        except Exception as e:self.warning(e)
    def nextjob(self):
        if self.pending and not self.worker:
            j=self.pending.pop(0)
            self.launch('scan',j)
    def resumejob(self):
        self.pending=list(reversed(self.waiting));self.nextjob()
    def launch(self,op,j=None,kinds=()):
        if self.worker:return
        self.toast18.hide()
        self.session.snapshot(self)
        self.viewer.pause();self.worker=Worker(self.root,self.identity,op,j,kinds)
        self.worker.update.connect(self.progress);self.worker.finished.connect(self.finished)
        self.progress('Uruchamianie…',0,0);self.controls();self.worker.start()
    def progress(self,msg,n,total):
        self.bar.setRange(0,1000 if total else 0)
        if total:self.bar.setValue(round(n/total*1000))
        self.message(msg+(f'   ·   W kolejce {len(self.pending)}' if self.pending else ''))
    def halt(self):
        self.worker.stopflag.set();self.pause.setEnabled(False);self.message('Zatrzymywanie…')
    def verifyall(self):
        if not any(z.get('dest') for z in self.clipmap.values()) and not self.c.execute('select 1 from items where dest is not null limit 1').fetchone():
            QMessageBox.information(self,'Sprawdź archiwum','Nie zapisano jeszcze żadnej kopii. Wybierz „Kopiuj nowe…”, aby zobaczyć plan.')
            return
        self.launch('verify')
    def openpath(self,p):
        try:
            if not p or not p.exists():raise ValueError('Plik jest niedostępny. Podłącz właściwy dysk.')
            if p.is_file() and p.suffix[1:].lower() not in EXTS:
                raise ValueError('Nieobsługiwany typ pliku.')
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(p))):
                raise ValueError('Windows nie znalazł programu do otwarcia tego pliku.')
        except (OSError,ValueError) as e:self.warning(e)
    def currentrow(self):
        idx=self.table.currentIndex()
        if idx.isValid() and self.table.selectionModel().isRowSelected(idx.row(),QModelIndex()) and idx.row()<len(self.model.rows):
            return self.model.rows[idx.row()]
    def clipfile(self,x):
        h=self.clipmap.get(x['hash'],{})
        if not h.get('dest'):return None
        try:
            p=Engine(self.root,self.c).locate(dict(h,day=x['day']))
            if p.suffix.lower()=='.mp4':return p
        except (OSError,ValueError):pass
    def openoriginal(self,x,directory=False):
        if not x:return
        p=trips.by_row(self.c,x)
        if p:self.openpath(p.parent if directory else p)
        elif directory and Path(x['path']).parent.is_dir():self.openpath(Path(x['path']).parent)
        else:self.warning('Nie znaleziono pasującego oryginału. Podłącz dysk źródłowy lub ponownie dodaj folder.')
    def compare(self,x):
        if not x:return
        p=trips.by_row(self.c,x)
        q=self.clipfile(x)
        if not p or not q:
            self.warning('Do porównania podłącz dysk z oryginałem i dysk z archiwum.')
            return
        try:
            from compare import Compare
            segs=json.loads(self.clipmap[x['hash']]['segments'])
            view=Compare(self,p,q,segs,x['duration'])
            try:view.exec()
            finally:view.stop()
        except Exception as e:self.warning(e)
    def albumdialog(self):
        if self.stills.pending:return self.message('Trwa zapis zdjęcia. Zaczekaj chwilę.')
        import collections
        d=QDialog(self);d.setWindowTitle('RUBICK Media   /   Foldery')
        d.resize(855,549)
        b=QVBoxLayout(d);b.setContentsMargins(23,18,23,20);b.setSpacing(12)
        items=overview(self.c,None)
        groups=collections.defaultdict(list)
        for x in items:
            group=self.groups.get(x['hash'],(Path(x['path']).parent,''))[0]
            groups[group].append(x)
        if not groups:
            QMessageBox.information(self,'Foldery','Dodaj najpierw folder z materiałami.')
            return
        b.addWidget(label('Foldery i wyprawy','brand'))
        top=QComboBox()
        top.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        titles=trips.labels(self.c)
        active=self.currentrow()
        initial=self.group or (self.groups.get(active['hash'],(None,))[0] if active else None)
        ordered=sorted(groups,key=lambda p:titles.get(p,trips.default(p)).casefold())
        for k,p in enumerate(ordered):
            top.addItem(f'{titles.get(p,trips.default(p))}    ·    {len(groups[p])} plików    /    {p}')
            top.setItemData(k,str(p),Qt.ToolTipRole)
            if p==initial:top.setCurrentIndex(k)
        def folder():return ordered[top.currentIndex()]
        b.addWidget(label('Dodany folder wraz z podfolderami','meta'))
        row(b,(top,1),btn('Otwórz źródło',lambda:self.openpath(folder())))
        title=QLineEdit();title.setMaxLength(90);title.setPlaceholderText('np. Letnia wyprawa')
        b.addWidget(label('Nazwa wyprawy na dysku docelowym','meta'))
        dest=label('','tag')
        dest.setMinimumWidth(280)
        summary=QPlainTextEdit();summary.setReadOnly(True)
        def preview(*_):
            group=folder()
            try:
                name=trips.valid(title.text())
                target=archive_path(self.root,name)
                elide(dest,'WYNIKI    /    '+str(target))
                openout.setEnabled(target.is_dir())
                byday=collections.defaultdict(list)
                for x in groups[group]:byday[x['day'] or 'Do sprawdzenia'].append(x)
                lines=[]
                for day,files in sorted(byday.items()):
                    num=lambda kind:sum(x['kind']==kind for x in files)
                    cuts=sum(bool(self.clipmap.get(x['hash'],{}).get('dest')) for x in files)
                    lines.append(f"{day}     /     Filmy  {num('Filmy')}     ·     Zdjęcia  {num('Zdjęcia')}     ·     Pomocnicze  {num('Pomocnicze')}     ·     Skróty  {cuts}")
                summary.setPlainText('\n\n'.join(lines))
                save.setEnabled(True)
            except Exception as e:
                dest.setText('Wpisz poprawną nazwę folderu.')
                summary.setPlainText(str(e))
                openout.setEnabled(False);save.setEnabled(False)
        def choose(*_):
            title.setText(titles.get(folder(),trips.default(folder())))
            preview()
        def apply():
            group=folder()
            try:
                name=trips.valid(title.text())
                destpath=archive_path(self.root,name)
                if destpath.exists() and not destpath.is_dir():raise ValueError('Nazwa jest już zajęta przez plik.')
                jobs=trips.refile_plan(self.root,self.c,group,name)
                move=False
                if jobs:
                    question=QMessageBox(d)
                    question.setWindowTitle('Dotychczasowe wyniki')
                    question.setText(f'Przenieść też istniejące wyniki ({len(jobs)}) do folderu „{name}” z podziałem na dni?')
                    question.setInformativeText('Program sprawdzi zgodność plików przed przeniesieniem. Nie zmieni oryginałów ani nie nadpisze innych plików.')
                    yes=question.addButton('Przenieś wyniki',QMessageBox.AcceptRole)
                    no=question.addButton('Tylko nowe',QMessageBox.ActionRole)
                    question.addButton('Anuluj',QMessageBox.RejectRole)
                    question.setDefaultButton(no);question.exec()
                    if question.clickedButton() not in (yes,no):return
                    move=question.clickedButton()==yes
                trips.set_label(self.c,group,name)
                d.accept()
                self.resetfilters()
                self.group=group
                self.mode='folder';self.jobs()
                if move:self.launch('refile',None,(group,name))
                else:self.message('Wybrano folder  ·  '+name)
            except Exception as e:self.warning(e)
        openout=btn('Otwórz wyniki',lambda:self.openpath(archive_path(self.root,trips.valid(title.text()))))
        row(b,(title,1),openout)
        b.addWidget(dest);b.addWidget(summary,1)
        tip=label('Jeden folder wyprawy, w nim osobny katalog na każdy dzień. Nazwa dotyczy całego wybranego źródła.','meta')
        tip.setWordWrap(True);b.addWidget(tip)
        save=btn('Zapisz i pokaż pliki',apply,True)
        row(b,btn('Wszystkie foldery',lambda:(self.clearview(),d.accept())),None,btn('Anuluj',d.reject),save)
        top.currentIndexChanged.connect(choose);title.textChanged.connect(preview)
        choose();d.exec()
    def resetdialog(self):
        if self.stills.pending:return self.message('Trwa zapis zdjęcia. Zaczekaj chwilę.')
        if not self.c or self.worker:return
        total=self.c.execute('select count(*) from items').fetchone()[0]
        jobs=self.c.execute('select count(*) from jobs').fetchone()[0]
        q=QMessageBox(self)
        q.setWindowTitle('RUBICK Media   /   Reset indeksu')
        q.setIcon(QMessageBox.Warning)
        q.setText(f'Zacząć od pustego indeksu?\n\nPliki w indeksie  {total}     •     Partie  {jobs}')
        q.setInformativeText('Wyczyścisz też wybory oryginałów, decyzje, źródła, opisy wypraw i historię skanów. Najpierw powstanie kopia bazy w _SYSTEM/Przed_resetem.\n\nWszystkie pliki na dyskach i wybrane archiwum zostają. Po ponownym skanie program rozpozna zachowane wyniki po treści źródła.')
        cancel=q.addButton('Anuluj',QMessageBox.RejectRole)
        yes=q.addButton('Wyzeruj indeks',QMessageBox.DestructiveRole)
        q.setDefaultButton(cancel);q.setEscapeButton(cancel);q.exec()
        if q.clickedButton()!=yes:return
        try:
            if ident(self.c)!=self.identity:raise ValueError('Dysk został zmieniony.')
            self.timeToken=None
            saved=reset_index(self.root,self.c);self.session=outputs.Session()
            self.pending=[];self.waiting=[];self.group=None
            self.batch=set();self.cache.clear();self.clearview()
            self.bar.setRange(0,1000);self.bar.setValue(0)
            self.search.hide()
            self.message('Indeks wyzerowany. Dodaj pierwszy folder.')
            self.status.setToolTip('Kopia bazy  /  '+str(saved))
        except Exception as e:self.warning(e)
    def copydialog(self):
        if self.mode=='originals':
            rows=[x for x in self.model.rows if workflow.pending(x)]
            if rows and QMessageBox.question(self,'Pełne kopie',f'Skopiować i sprawdzić oryginały widoczne na tej liście?   {len(rows)}   ·   '+human(sum(x['n'] for x in rows)))==QMessageBox.Yes:
                self.launch('copy',None,(['Filmy'],{x['hash'] for x in rows}))
            return
        d=QDialog(self);d.setWindowTitle('Kopiowanie bez zmian');d.setMinimumWidth(530)
        b=QVBoxLayout(d);b.setContentsMargins(23,21,23,21);b.setSpacing(12)
        a,get=self.ranges(d,b)
        subset=set()
        def fillsubset():
            subset.clear();subset.update(x['hash'] for x in get())
            if self.filter.currentIndex()!=3:
                for x in get():
                    if x['kind']!='Pomocnicze':subset.update(self.sidesfor(x))
        fillsubset()
        b.addWidget(label('Tylko unikalne pliki bez zapisanej wcześniej kopii.','meta'))
        checks={}
        for k,title in [('Zdjęcia','Zdjęcia w oryginalnej jakości'),('Filmy','Pełne filmy, również krótsze niż 10 sekund'),('Pomocnicze','Powiązane lub widoczne pliki pomocnicze')]:
            n=len(plan(self.c,self.scope,[k],subset))
            cb=QCheckBox(f'{title}   ({n})');checks[k]=cb;b.addWidget(cb)
            cb.setEnabled(n>0);cb.setChecked(k=='Zdjęcia' and n>0)
        note=label('','meta');note.setWordWrap(True);b.addWidget(note)
        b.addWidget(label('Brak daty → Do sprawdzenia. Źródła pozostaną bez zmian.','meta'))
        confirm=btn('Kopiuj i sprawdź',d.accept,True)
        row(b,None,btn('Anuluj',d.reject),confirm)
        def selected():return [k for k,v in checks.items() if v.isChecked()]
        def update():
            data=plan(self.c,self.scope,selected(),subset)
            size=sum(x['n'] for x in data)
            try:free=shutil.disk_usage(self.root).free
            except OSError:free=0
            ok=free>=size+64*1024**2
            note.setText(f'Wybrano {len(data)} plików  ·  {human(size)}    /    Wolne {human(free)}'+('' if ok else '\nZa mało miejsca. Wybierz mniejszą partię.'))
            confirm.setEnabled(bool(data) and ok)
        for cb in checks.values():cb.toggled.connect(update)
        def scopechange():
            fillsubset()
            for k,cb in checks.items():
                n=len(plan(self.c,None,[k],subset))
                cb.setText(cb.text().rsplit('   (',1)[0]+f'   ({n})')
                cb.setEnabled(n>0)
                if not n:cb.setChecked(False)
            update()
        a.toggled.connect(scopechange)
        update()
        if d.exec():self.launch('copy',self.scope,(selected(),subset))
    def closeEvent(self,e):
        if self.stills.pending:e.ignore();QTimer.singleShot(150,self,self.close);return
        if self.worker:
            self.halt();e.ignore();self.message('Zatrzymuję pracę. Po zatrzymaniu zamknij okno ponownie.');return
        self.savepanels()
        self.timeToken=None
        self.viewer.clear();self.pool.clear();self.pool.waitForDone()
        if self.c:self.c.close();self.lock.unlock();self.c=None
        e.accept()

class ButtonCursor(QObject):
    def eventFilter(self,obj,event):
        if event.type() in (QEvent.Show,QEvent.EnabledChange) and isinstance(obj,QPushButton):
            obj.setCursor(Qt.PointingHandCursor if obj.isEnabled() else Qt.ArrowCursor)
        return False

def make_app():
    app=QApplication.instance() or QApplication(sys.argv)
    if not hasattr(app,'cursor18'):
        app.cursor18=ButtonCursor(app);app.installEventFilter(app.cursor18)
    app.setStyle('Fusion');app.setWindowIcon(brand())
    qm=Path(sys.executable).parent/'PySide6/translations/qtbase_pl.qm'
    if qm.is_file():
        app.translator=QTranslator(app)
        if app.translator.load(str(qm)):app.installTranslator(app.translator)
    pal=app.palette()
    for role,colour in [(QPalette.Window,'#10151d'),(QPalette.Text,'#e8eff6'),(QPalette.WindowText,'#e8eff6'),(QPalette.Base,'#16202c'),(QPalette.Button,'#1c2633'),(QPalette.ButtonText,'#edf4ff'),(QPalette.Highlight,'#276251'),(QPalette.PlaceholderText,'#a5b6c8')]:
        pal.setColor(role,QColor(colour))
    app.setPalette(pal);app.setStyleSheet(STYLE+THEME)
    return app
