# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DamianPPD
"""Common controls for viewing and editing output locations."""
from design import *
from panels import tag,smallIcon
from PySide6.QtWidgets import QLineEdit,QWidget,QFileDialog,QMessageBox
from PySide6.QtCore import Signal
import workflow,outputs,shutil,os

def heading(layout,icon,title,tone=mint,aside=''):
    r=QHBoxLayout();r.setSpacing(7);layout.addLayout(r);r.addWidget(smallIcon(icon,tone,18))
    lab=tag(title);lab.setStyleSheet('font-size:13px;font-weight:600;color:'+tone);r.addWidget(lab);r.addStretch()
    z=tag(aside);r.addWidget(z);return z

def card(box):
    f=QFrame();f.setObjectName('card');box.addWidget(f);b=QVBoxLayout(f);b.setContentsMargins(14,11,14,11);b.setSpacing(7);return b

def popup(w,name,width=640):
    d=QDialog(w);d.setWindowTitle('RUBICK Media   /   '+name)
    d.setMinimumWidth(min(width,w.screen().availableGeometry().width()-55))
    b=QVBoxLayout(d);b.setContentsMargins(19,16,19,15);b.setSpacing(10)
    b.addWidget(tag(name,'brand'));return d,b

def compact(button):
    button.setFixedSize(26,26);button.setIconSize(QSize(16,16));return button

class Volume(QWidget):
    def __init__(self,viewer):
        super().__init__();self.v=viewer
        r=QHBoxLayout(self);r.setSpacing(4);r.setContentsMargins(0,0,0,0)
        self.slider=QSlider(Qt.Horizontal);self.slider.setRange(0,100);self.slider.setFixedWidth(72)
        self.slider.setValue(viewer.level);self.slider.setToolTip('Głośność odsłuchu')
        self.pct=tag('');self.pct.setFixedWidth(37);self.pct.setAlignment(Qt.AlignCenter)
        r.addWidget(self.slider);r.addWidget(self.pct)
        self.slider.valueChanged.connect(viewer.volumeChange)
        viewer.levelChanged.connect(self.sync);self.sync()
    def sync(self):
        v=self.v
        self.slider.blockSignals(True);self.slider.setValue(v.level);self.slider.blockSignals(False)
        muted=hasattr(v,'audio') and v.audio.isMuted()
        self.pct.setText('0%' if muted else str(v.level)+'%')
        self.pct.setToolTip('Wyciszono · M włącza dźwięk' if muted else 'Poziom odsłuchu')
        self.pct.setStyleSheet('color:'+('#ff9ca8' if muted else '#bcd6e9'))

class PathField(QWidget):
    changed=Signal()
    def __init__(self,root,default,make,caption='',initial=None,existing=None,copy=False):
        super().__init__();self.root=root;self.default=default;self.make=make;self.existing=existing
        self.ext=default.suffix;self.copy=copy
        p=initial or default
        self.manual=bool(initial and p.name!=default.name)
        b=QVBoxLayout(self);b.setContentsMargins(0,0,0,0);b.setSpacing(4)
        self.title=QLineEdit(caption);self.title.setMaxLength(70)
        self.title.setPlaceholderText('Opcjonalny tytuł filmu')
        self.name=QLineEdit(p.stem);self.name.setPlaceholderText('Nazwa pliku')
        self.folder=QLineEdit(str(p.parent));self.folder.setCursorPosition(0)
        def line(s,*items):
            r=QHBoxLayout();r.setSpacing(6);b.addLayout(r)
            lab=tag(s);lab.setFixedWidth(87);r.addWidget(lab)
            for it in items:r.addWidget(it,1 if isinstance(it,QLineEdit) else 0)
        self.setStyleSheet('QLineEdit{padding:4px 8px;min-height:19px;border-radius:6px;border:1px solid #334455;background:#101721;} QLineEdit:focus{border:1px solid #65dabd;}')
        if not copy:line('Tytuł',self.title)
        else:self.title.setParent(self);self.title.hide()
        self.extLabel=tag(self.ext,'tag')
        line('Nazwa pliku',self.name,self.extLabel,compact(tool('copy','Kopiuj nazwę pliku',lambda:QApplication.clipboard().setText(self.name.text()+self.ext))),compact(tool('undo','Przywróć automatyczną nazwę',self.resetname)))
        line('Folder',self.folder,compact(tool('folder','Wybierz folder docelowy',self.choose)),compact(tool('reset','Przywróć domyślny folder',lambda:self.folder.setText(str(default.parent)))))
        self.preview=tag('');self.preview.setWordWrap(True);self.preview.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.preview.setMinimumWidth(40);self.preview.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        r=QHBoxLayout();b.addLayout(r);r.addWidget(self.preview,1)
        r.addWidget(compact(tool('copy','Kopiuj pełną ścieżkę',lambda:QApplication.clipboard().setText(str(self.path())))))
        self.title.textChanged.connect(self.auto);self.name.textEdited.connect(self.override)
        self.folder.textChanged.connect(self.updatePath);self.name.textChanged.connect(self.updatePath);self.updatePath()
    def path(self):
        return Path(self.folder.text().strip())/(self.name.text()+self.ext)
    def validate(self):
        workflow.clean(self.title.text())
        outputs.validpart(self.name.text())
        return outputs.destination(self.root,self.path(),self.ext,False,self.existing)
    def resetname(self):
        self.manual=False;self.auto()
    def auto(self):
        if not self.manual:
            try:self.name.setText(Path(self.make(workflow.clean(self.title.text()))).stem)
            except ValueError:pass
        self.updatePath()
    def override(self):
        self.manual=True
    def choose(self):
        path=QFileDialog.getExistingDirectory(self,'Wybierz folder docelowy',self.folder.text())
        if path:self.folder.setText(str(Path(path)))
    def updatePath(self,*_):
        try:
            path=self.validate();self.error='';s=str(path);colour=mint
        except (ValueError,OSError) as exc:self.error=str(exc);s=self.error;colour='#ffad90'
        self.preview.setStyleSheet('color:'+colour+';font-size:12px;')
        self.preview.setText(s);self.preview.setToolTip(str(self.path()));self.changed.emit()

def field(w,x,copy=False,new=False):
    key='outcopy' if copy else 'outclip'
    exists=x.get('dest') if copy else x['clip'].get('dest')
    p=outputs.target(w,x,copy,new)
    current=(w.root/exists) if exists and not new else None
    original=Path(x['path'])
    def make(t):
        if copy:return original.name
        name=workflow.filename(x,t)
        if new and exists:return workflow.vacant(p.parent/name).name
        return name
    default=outputs.folder(w,x)/make(x.get('title',''))
    return PathField(w.root,default,make,x.get('title',''),p,current,copy)

def destination_dialog(w,copy=False):
    from ui import btn,row
    x=w.viewer.current
    if w.worker or not x or x['kind']!='Filmy' or (copy and x['dest']):return
    try:f=field(w,x,copy)
    except (ValueError,OSError) as exc:w.warning(str(exc));return
    d,b=popup(w,'Pełna kopia oryginału' if copy else 'Nazwa i lokalizacja skrótu')
    heading(b,'source','Źródło',pale,Path(x['path']).name)
    card(b).addWidget(f)
    saved=bool(not copy and x['clip'].get('dest'))
    note=tag('Zmiana folderu zapisze kopię skrótu w nowym miejscu. W tym samym folderze zmieni się nazwa.' if saved else 'Ustawienia dotyczą tego filmu. Plik powstanie po uruchomieniu zapisu.')
    note.setWordWrap(True);b.addWidget(note)
    ok=btn('Zapisz nazwę i folder' if saved else 'Zapisz ustawienia',d.accept,True)
    row(b,None,btn('Anuluj',d.reject),ok)
    def validate():ok.setEnabled(not f.error)
    f.changed.connect(validate);validate()
    if not d.exec():return
    try:
        dest=f.validate()
        if copy:
            w.commitChoice(dict(x,outcopy=outputs.relative(w.root,dest)))
        else:
            w.viewer.clear();w.launch('rename',None,(x,f.title.text(),dest))
    except (ValueError,OSError) as ex:w.warning(str(ex))
