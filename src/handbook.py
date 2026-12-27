# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DamianPPD
from design import *
from PySide6.QtWidgets import QGridLayout,QTabWidget,QWidget,QCheckBox,QButtonGroup,QRadioButton
from PySide6.QtCore import QSettings

def preferences():
    from ui import settings_path
    return QSettings(str(settings_path().parent/'odtwarzacz.ini'),QSettings.IniFormat)
def flag(key):
    return preferences().value(key,False,type=bool)

sheet="""
QTabWidget::pane{border:none;background:#10141b;}
QTabBar::tab{background:#1b2431;color:#c0ccdb;padding:10px 18px;margin-right:4px;border-radius:6px;}
QTabBar::tab:selected{background:#21453f;color:#83ebcc;}
QTabBar::tab:hover{color:white;}

QLabel#heading{font-size:11px;letter-spacing:1px;color:#90a6c1;font-weight:650;}
QLabel#tiny{color:#99acc1;font-size:12px;}
QFrame#entry{border:1px solid #263344;border-radius:8px;background:#17202b;}

QLabel#keycap{background:#202d40;border:1px solid #334661;border-radius:5px;font-weight:600;color:#c6d9f0;padding:4px;}
"""
def caption(value,style=''):
    z=QLabel(value);z.setObjectName(style);z.setTextFormat(Qt.PlainText);return z
def symbol(key,color,size=22):
    z=QLabel();z.setFixedSize(size,size);z.setPixmap(ico(key,color).pixmap(size,size));return z
def page(tabs,name):
    content=QWidget();layout=QVBoxLayout(content);layout.setSpacing(7);layout.setContentsMargins(0,8,0,4)
    tabs.addTab(content,name);return layout
def section(layout,title):
    layout.addSpacing(5);layout.addWidget(caption(title.upper(),'heading'))
    grid=QGridLayout();grid.setSpacing(6);layout.addLayout(grid);return grid
def tile(grid,number,columns,key,title,hint='',color=None):
    f=QFrame();f.setObjectName('entry');row=QHBoxLayout(f);row.setContentsMargins(12,7,10,7);row.setSpacing(10)
    row.addWidget(symbol(key,color))
    c=QVBoxLayout();c.setSpacing(3);c.addWidget(caption(title))
    if hint:
        lab=caption(hint,'tiny');lab.setWordWrap(True);c.addWidget(lab)
    row.addLayout(c,1);grid.addWidget(f,number//columns,number%columns)

class Guide(QDialog):
    def __init__(self,w):
        super().__init__(w)
        self.setWindowTitle('RUBICK Media   /   Pomoc i legenda')
        self.setStyleSheet(sheet);self.resize(min(836,w.screen().availableGeometry().width()-40),min(632,w.screen().availableGeometry().height()-52))
        layout=QVBoxLayout(self);layout.setContentsMargins(21,17,21,17);layout.setSpacing(9)
        top=QHBoxLayout();layout.addLayout(top)
        logo=QLabel();logo.setPixmap(brand().pixmap(44,44));top.addWidget(logo)
        top.addWidget(caption('RUBICK Media','brand'));top.addWidget(caption('2.0.0','tag'));top.addStretch()
        top.addWidget(caption('Pomoc','meta'))
        tabs=QTabWidget();self.tabs=tabs;layout.addWidget(tabs)
        b=page(tabs,'Legenda')
        g=section(b,'Twoje decyzje')
        for n,(k,t,h) in enumerate([('blank','Bez decyzji','Brak oceny lub wyczyszczona ocena'),('check','Zachowaj','Zaznacza film do zapisu lub oznacza zdjęcie.'),('clock','Do oceny','Wróć do tego pliku później.'),('reject','Do usunięcia','Tylko oznaczenie. Plik zostaje na dysku.')]):
            tile(g,n,2,k,t,h)
        g=section(b,'Stan materiału')
        for n,(k,t,h) in enumerate([('clip','Gotowy','Utworzono automatyczny skrót.'),('edited','Edytowany','Zapisano ręczną wersję skrótu.'),('original','Zachowaj również oryginał','Dodaje pełną kopię do planu zapisu.'),('later','Wymaga uwagi','Sprawdź datę lub szczegóły błędu.')]):
            tile(g,n,2,k,t,h)
        g=section(b,'Podczas pracy')
        for n,(k,t,h) in enumerate([('source','Źródło','Pokaż oryginał w Eksploratorze.'),('output','Wynik','Pokaż skrót albo kopię w Eksploratorze.'),('trash','Usuń ujęcie','Usuwa zaznaczenie z montażu.'),('mute','Wycisz podgląd','Dźwięk w pliku pozostaje bez zmian.')]):
            tile(g,n,2,k,t,h)
        b.addStretch()
        b=page(tabs,'Skróty klawiaturowe')
        for title,rows in [
            ('Przeglądanie',[('1','Zachowaj'),('2','Do oceny'),('3','Oznacz do usunięcia'),('0','Wyczyść decyzję'),('F2','Tytuł, nazwa i folder skrótu'),('Ctrl + F','Wyszukiwanie'),('F5','Odśwież katalog'),('Enter','Otwórz plik w systemie')]),
            ('Odtwarzacz',[('Spacja','Odtwórz lub wstrzymaj'),('M','Wycisz lub włącz dźwięk'),('S','Zapisz zdjęcie'),(',   /   .','Klatka wstecz / do przodu'),('←   →','Poprzedni lub następny plik'),('Shift + ← / →','Przewiń o 5 sekund'),('F','Pełny ekran'),('Esc','Wróć do okna')]),
            ('Edycja ujęć',[('I','Początek nowego ujęcia'),('O','Koniec nowego ujęcia'),('Del','Usuń ujęcie lub wyciszenie'),('Ctrl + Z','Cofnij zmianę')])]:
            g=section(b,title)
            for i,(key,t) in enumerate(rows):
                keycap=caption(key,'keycap');keycap.setAlignment(Qt.AlignCenter);keycap.setMinimumWidth(76)
                g.addWidget(keycap,i//2,2*(i%2));g.addWidget(caption(t),i//2,2*(i%2)+1)
        b.addStretch()
        b=page(tabs,'Jak pracować')
        steps=QGridLayout();steps.setVerticalSpacing(7);b.addLayout(steps)
        for i,(k,title,hint) in enumerate([
            ('archive','Wybierz archiwum','Otwórz istniejące archiwum lub wskaż pusty folder, w którym chcesz zapisywać wyniki.'),
            ('add','Dodaj materiały','Przeciągnij folder z wyprawy do okna. Skanowanie obejmuje podfoldery i nie zmienia plików.'),
            ('check','Oceń nagrania','„Zachowaj” wybiera film do skrócenia. Jeśli chcesz też pełną kopię, zaznacz „Zachowaj również oryginał”.'),
            ('auto','Utwórz automatyczne skróty','W „Pliki i lokalizacja” zmień nazwę lub folder ołówkiem. Sprawdź plan zapisu i zatwierdź montaż.'),
            ('edit','Popraw ujęcia i dźwięk','W „Edytuj ujęcia” wybierz fragmenty obrazu i wycisz rozmowy na fali. Zastąp skrót lub zapisz nową wersję.'),
            ('merge','Połącz wybrane skróty','W „Gotowych skrótach” zaznacz co najmniej dwa filmy z jednej wyprawy. Sprawdź kolejność, nazwę i folder.')]):
            tile(steps,i,1,k,str(i+1)+'.  '+title,hint,('#9fc5ff','#9fc5ff',mint,mint,'#d1b3ff','#d1b3ff')[i])
        b.addStretch()
        b=page(tabs,'O programie')
        hero=QFrame();hero.setObjectName('entry');r=QHBoxLayout(hero);r.setSpacing(22);r.setContentsMargins(18,12,16,12)
        emblem=QLabel();emblem.setPixmap(brand().pixmap(72,72));r.addWidget(emblem)
        text=QVBoxLayout();r.addLayout(text,1);text.setSpacing(7)
        text.addWidget(caption('RUBICK Media   2.0.0','brand'))
        text.addWidget(caption('DamianPPD     /     Windows x64     /     Offline','tag'))
        desc=caption('Przejrzyj nagrania z wyprawy, wybierz najlepsze ujęcia i połącz je w film. Wszystko odbywa się lokalnie na Twoim komputerze.')
        desc.setWordWrap(True);text.addWidget(desc);b.addWidget(hero)
        g=section(b,'Historia zmian')
        for n,(k,title,hint) in enumerate([
            ('camera','2.0    Zdjęcia z filmów i eksport','Klawisz S zapisuje klatkę. Przy łączeniu można dopasować różne nagrania.'),
            ('folder','1.9    Porządek w archiwum','Postęp selekcji, większe miniatury i edycja ścieżek w sekcji „Pliki i lokalizacja”.'),
            ('save','1.8    Kolejne wersje skrótów','Bezpieczna zamiana pliku, ostrzeżenia o zmianach i prostszy panel oceny.')]):tile(g,n,1,k,title,hint)
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        base='https://github.com/DamianPPD/RUBICK-Media'
        links=QHBoxLayout();b.addLayout(links);links.setSpacing(6)
        for label,key,path in [('GitHub','open',''),('Wydania','archive','/releases'),('Instrukcja','guide','/blob/main/docs/PL.md'),('Zgłoś błąd','report','/issues/new?template=bug.yml')]:
            link=decorate(QPushButton(label),key,base+path,mint)
            link.clicked.connect(lambda checked=False,url=base+path:QDesktopServices.openUrl(QUrl(url)))
            links.addWidget(link)
        folder=ASSETS.parent/'licencje'
        def licenses():
            from PySide6.QtWidgets import QPlainTextEdit
            d=QDialog(self);d.setWindowTitle('RUBICK Media   /   Składniki i licencje');d.resize(680,470)
            layout=QVBoxLayout(d);info=QPlainTextEdit();info.setReadOnly(True)
            info.setPlainText((folder/'SKLADNIKI.txt').read_text(encoding='utf-8-sig'));layout.addWidget(info)
            close=QPushButton('Zamknij');close.setCursor(Qt.PointingHandCursor);close.clicked.connect(d.accept);layout.addWidget(close,0,Qt.AlignRight);d.exec()
        b.addSpacing(6);actions=QHBoxLayout();b.addLayout(actions)
        for k,t,fn in [('info','GPL v3+ i składniki',licenses),('folder','Otwórz folder licencji',lambda:w.openpath(folder))]:
            button=QPushButton(t);button.setCursor(Qt.PointingHandCursor);button.setIcon(ico(k));button.clicked.connect(fn);actions.addWidget(button)
        b.addStretch()
        bottom=QHBoxLayout();layout.addLayout(bottom)
        bottom.addWidget(caption('F1   ·   Pomoc dostępna offline','tiny'));bottom.addStretch()
        close=QPushButton('Zamknij');close.setCursor(Qt.PointingHandCursor);close.clicked.connect(self.accept);bottom.addWidget(close)
class Options(QDialog):
    def __init__(self,w):
        super().__init__(w)
        self.setWindowTitle('RUBICK Media   /   Ustawienia')
        self.setStyleSheet(sheet);self.setMinimumWidth(445)
        b=QVBoxLayout(self);b.setContentsMargins(23,20,23,20);b.setSpacing(13)
        b.addWidget(caption('Ustawienia','brand'))
        tabs=QTabWidget();self.tabs=tabs;b.addWidget(tabs)
        main=b;b=page(tabs,'Odtwarzanie i tabela')
        b.setSpacing(11);b.addWidget(caption('Odtwarzanie','heading'))
        self.setMinimumWidth(574)
        self.fields={}
        for k,t in [('start','Odtwarzaj film po wybraniu w tabeli'),('next','Po zakończeniu skrótu odtwarzaj kolejny'),('quiet','Uruchamiaj program z wyciszonym podglądem')]:
            c=QCheckBox(t);c.setChecked(flag(k));b.addWidget(c);self.fields[k]=c
        b.addWidget(caption('Przyciski na obrazie','heading'))
        for k,t in [('hide','Ukryj środkowe sterowanie'),('still','Ukrywaj przyciski również podczas pauzy')]:
            c=QCheckBox(t);c.setChecked(flag(k));b.addWidget(c);self.fields[k]=c
        self.fields['hide'].toggled.connect(self.fields['still'].setDisabled)
        self.fields['still'].setDisabled(self.fields['hide'].isChecked())
        b.addWidget(caption('Tabela materiałów','heading'))
        c=QCheckBox('Większe miniatury w tabeli');c.setChecked(flag('large19'));b.addWidget(c);self.fields['large19']=c
        b.addStretch()
        from exportui import extra
        resetMore,saveMore=extra(tabs)
        b=main
        actions=QHBoxLayout();b.addLayout(actions)
        reset=QPushButton('Domyślne');actions.addWidget(reset)
        reset.clicked.connect(lambda:[c.setChecked(False) for c in self.fields.values()]);reset.clicked.connect(resetMore)
        actions.addStretch()
        cancel=QPushButton('Anuluj');cancel.clicked.connect(self.reject);actions.addWidget(cancel)
        save=QPushButton('Zapisz');save.setObjectName('primary');actions.addWidget(save)
        def apply():
            prefs=preferences();saveMore(prefs)
            for k,c in self.fields.items():prefs.setValue(k,c.isChecked())
            prefs.sync()
            if prefs.status()!=QSettings.NoError:
                w.warning('Nie udało się zapisać ustawień.');return
            w.viewer.settings();w.applyThumbnails();self.accept()
        save.clicked.connect(apply)
