# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DamianPPD
"""One shared profile editor for settings and the per-job override."""
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QComboBox,QSpinBox,
    QLabel,QFrame,QDialog,QPushButton,QCheckBox)
from PySide6.QtCore import Qt
from design import ico,mint,decorate
from handbook import caption,page,tile,preferences,sheet
from fields import card
import convert20 as cv
class Profile(QWidget):
    def __init__(self,values,profiles=None):
        super().__init__()
        self.fields={};self.profiles=profiles
        b=QVBoxLayout(self);b.setContentsMargins(0,0,0,0);b.setSpacing(10)
        desc=caption('Te ustawienia działają dopiero po wybraniu konwersji przy łączeniu skrótów. Zgodne nagrania domyślnie łączą się bez utraty jakości.','meta')
        desc.setWordWrap(True);b.addWidget(desc)
        self.setStyleSheet('QComboBox,QSpinBox{min-height:21px;padding:4px 8px;border:1px solid #35475b;border-radius:6px;background:#111a25;} QComboBox:hover,QSpinBox:focus{border-color:#5ecab3;} QSpinBox:disabled{color:#657482;}')
        def group(title):
            box=card(b);box.addWidget(caption(title,'heading'))
            grid=QGridLayout();box.addLayout(grid);grid.setHorizontalSpacing(14);grid.setVerticalSpacing(6)
            grid.setColumnStretch(1,1);grid.setColumnMinimumWidth(0,130)
            return grid
        def choice(g,k,title,options):
            cb=QComboBox()
            for label,val in options:cb.addItem(label,val)
            cb.setCurrentIndex(max(0,cb.findData(values[k])))
            row=g.rowCount();g.addWidget(caption(title),row,0);g.addWidget(cb,row,1);self.fields[k]=cb
            cb.currentIndexChanged.connect(self.updateResult)
        g=group('OBRAZ')
        choice(g,'container','Format pliku',[('MP4','mp4'),('MKV','mkv'),('MOV','mov')])
        choice(g,'video','Kodek',[('H.264   ·   AVC','h264'),('H.265   ·   HEVC','hevc')])
        choice(g,'resolution','Rozdzielczość',[('Jak w pierwszym skrócie',0),('4K UHD   ·   3840 × 2160',2160),('QHD   ·   2560 × 1440',1440),('Full HD   ·   1920 × 1080',1080),('HD   ·   1280 × 720',720)])
        choice(g,'fps','Klatki na sekundę',[('Jak w pierwszym skrócie',0)]+[(str(n)+' fps',n) for n in (24,25,30,50,60)])
        choice(g,'quality','Jakość',[('Wysoka','high'),('Standardowa','normal'),('Ekonomiczna','small'),('Własny bitrate','custom')])
        spin=QSpinBox();spin.setRange(1,300);spin.setSuffix(' Mb/s');spin.setValue(values['bitrate'])
        self.fields['bitrate']=spin;row=g.rowCount();g.addWidget(caption('Bitrate obrazu'),row,0);g.addWidget(spin,row,1)
        spin.valueChanged.connect(self.updateResult)
        g=group('KODOWANIE I DŹWIĘK')
        choice(g,'encoder','Kodowanie',[('Automatyczne   ·   NVIDIA lub procesor','auto'),('Procesor','cpu'),('NVIDIA NVENC','nvenc')])
        choice(g,'audio','AAC   ·   stereo',[(str(i)+' kb/s',i) for i in (128,160,192,256,320)])
        self.result=caption('','tag' if profiles else 'tiny');self.result.setWordWrap(True);b.addWidget(self.result)
        self.updateResult()
    def values(self):
        return {k:cb.value() if k=='bitrate' else cb.currentData() for k,cb in self.fields.items()}
    def updateResult(self,*_):
        if not hasattr(self,'result'):return
        options=self.values()
        self.fields['bitrate'].setEnabled(options['quality']=='custom')
        self.result.setText(cv.summary(cv.plan(options,self.profiles)) if self.profiles else 'Proporcje obrazu zostają zachowane. Przy różnych proporcjach program doda czarne pasy.')
    def reset(self):
        for k,cb in self.fields.items():
            if k=='bitrate':cb.setValue(cv.DEFAULT[k])
            else:cb.setCurrentIndex(cb.findData(cv.DEFAULT[k]))

def extra(tabs):
    b=page(tabs,'Zdjęcia z filmów')
    top=card(b)
    top.addWidget(caption('ZAPIS KLATKI','heading'))
    r=QHBoxLayout();top.addLayout(r);r.addWidget(caption('Format zdjęcia'));r.addStretch()
    fmt=QComboBox();fmt.addItems(['JPG','PNG']);fmt.setCurrentText(preferences().value('stillFormat','JPG'));r.addWidget(fmt)
    q=QSpinBox();q.setRange(60,100);q.setSuffix(' %');q.setValue(preferences().value('stillQuality',95,type=int))
    r=QHBoxLayout();top.addLayout(r);r.addWidget(caption('Jakość JPG'));r.addStretch();r.addWidget(q)
    fmt.currentTextChanged.connect(lambda t:q.setEnabled(t=='JPG'));q.setEnabled(fmt.currentText()=='JPG')
    label=caption('Zdjęcie zachowuje rozdzielczość klatki. PNG jest bezstratny, JPG zwykle zajmuje mniej miejsca.','meta');label.setWordWrap(True);top.addWidget(label)
    grid=QGridLayout();b.addLayout(grid)
    for i,(icon,title,note) in enumerate([
        ('camera','S   ·   Zapisz klatkę','Podczas odtwarzania lub pauzy. Przecinek i kropka przesuwają film o klatkę.'),
        ('folder','Wyprawa  /  Dzień  /  Zdjęcia z filmów','Nazwa zawiera datę, nazwę nagrania i czas klatki.'),
        ('edit','F2   ·   Zmień nazwę lub folder','Otwórz „Zdjęcia z filmów” w katalogu. Możesz też wrócić do tej klatki w filmie.')]):
        tile(grid,i,1,icon,title,note)
    b.addStretch()
    panel=Profile(cv.load());page(tabs,'Eksport wideo').addWidget(panel)
    def reset():panel.reset();fmt.setCurrentIndex(0);q.setValue(95)
    def save(prefs):
        prefs.setValue('stillFormat',fmt.currentText());prefs.setValue('stillQuality',q.value())
        for k,val in panel.values().items():prefs.setValue('export20/'+k,val)
    return reset,save

def change(d,options,profiles):
    pop=QDialog(d);pop.setWindowTitle('RUBICK Media   /   Parametry połączenia');pop.setStyleSheet(sheet)
    b=QVBoxLayout(pop);b.setContentsMargins(18,16,18,16);b.addWidget(caption('Parametry tego filmu','title'))
    panel=Profile(options,profiles);b.addWidget(panel)
    r=QHBoxLayout();b.addLayout(r);r.addStretch()
    for title,fn in [('Anuluj',pop.reject),('Zastosuj',pop.accept)]:
        button=QPushButton(title);button.clicked.connect(fn);r.addWidget(button)
    button.setObjectName('primary')
    pop.resize(580,pop.sizeHint().height())
    if pop.exec():return panel.values()
    return None

class Mode:
    def __init__(self,d,b,mixed,profiles):
        self.options=cv.load();self.cfg=None;self.profiles=profiles
        self.row=QHBoxLayout();b.addLayout(self.row);self.row.setSpacing(12)
        self.check=QCheckBox('Dopasuj różne nagrania' if mixed else 'Konwertuj przy łączeniu')
        self.check.setChecked(mixed);self.check.setEnabled(not mixed)
        if mixed:
            title=caption('Różne parametry nagrań','tag');title.setStyleSheet('color:#ffcb83;font-weight:600;')
            self.row.addWidget(title)
        else:self.row.addWidget(self.check)
        self.status=caption('','meta');self.status.setWordWrap(True)
        self.row.addWidget(self.status,1)
        self.edit=decorate(QPushButton('Parametry…'),'settings','Zmień parametry tylko tego filmu',mint)
        self.row.addWidget(self.edit)
        def adjust():
            new=change(d,self.options,profiles)
            if new is not None:self.options=new;self.sync()
        self.edit.clicked.connect(adjust);self.check.toggled.connect(self.sync)
        self.sync()
    def sync(self,*_):
        self.cfg=cv.plan(self.options,self.profiles) if self.check.isChecked() else None
        self.edit.setVisible(bool(self.cfg))
        self.status.setText(cv.summary(self.cfg) if self.cfg else 'MP4   ·   Bez ponownego kodowania')
        if hasattr(self,'changed'):self.changed()
    def suffix(self):
        return '.'+self.cfg['container'] if self.cfg else '.mp4'
