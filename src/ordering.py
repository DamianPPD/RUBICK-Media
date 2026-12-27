# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DamianPPD
"""Stable table ordering independent of the export timeline."""
from design import *
from PySide6.QtWidgets import QHeaderView
from PySide6.QtCore import QItemSelectionModel,QRunnable,QObject,Signal
from handbook import preferences,flag
import re
from engine import readtags,recorded_time

def natural(s):
    return tuple(int(k) if k.isdecimal() else k.casefold() for k in re.split(r'(\d+)',s))

class By(QHeaderView):
    def __init__(self,w):
        super().__init__(Qt.Horizontal,w.table)
        self.host=w
        self.column=preferences().value('table/column',1,type=int)
        if self.column not in (0,1,2,3,4,6):self.column=1
        self.desc=flag('table/desc')
        self.setSectionsClickable(True);self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(35);self.sectionClicked.connect(self.order)
    def paintSection(self,p,r,i):
        p.save();p.setClipRect(r);active=i==self.column
        p.fillRect(r,QColor('#223c42' if active else '#1e2b39'))
        if i!=5:
            ink(p,12,mint if active else '#bdcadb',True)
            title=self.host.model.head[i]
            offset=7 if active else 0
            text(p,r.adjusted(0,0,-2*offset,0),title,Qt.AlignCenter)
            if active:
                x=r.center().x()+min(r.width()//2-14,p.fontMetrics().horizontalAdvance(title)//2-4)
                ico('down' if self.desc else 'up',mint).paint(p,x,r.center().y()-7,14,14)
                p.fillRect(r.left(),r.bottom()-1,r.width(),2,QColor(mint))
        p.restore()
    def sortrows(self,rows):
        col=self.column
        def value(x):
            if col==1:return (x['day'],x.get('clock') or '99:99:99') if x['day'] else None
            if col==0:return natural(Path(x['path']).name)
            if col==2:return x['duration']
            if col==3:return x['clip'].get('seconds')
            if col==6:return x['n']
            return marks[x['review']][0].casefold() if x['review'] else 'bez decyzji'
        rows.sort(key=lambda x:(natural(Path(x['path']).name),x['path'].casefold()))
        if col==1:
            rows.sort(key=lambda x:x.get('clock') or '',reverse=self.desc)
            rows.sort(key=lambda x:not bool(x.get('clock')))
            rows.sort(key=lambda x:x['day'] or '',reverse=self.desc)
            rows.sort(key=lambda x:not bool(x['day']))
        else:
            good=[x for x in rows if value(x) is not None]
            good.sort(key=value,reverse=self.desc)
            rows[:]=good+[x for x in rows if value(x) is None]
    def order(self,col=None):
        if col==5:return
        if col is not None:
            self.desc=not self.desc if self.column==col else False
            self.column=col
            opts=preferences();opts.setValue('table/column',col);opts.setValue('table/desc',self.desc)
        w=self.host;t=w.table;m=w.model
        if w.during:return
        selected={m.rows[i.row()]['hash'] for i in t.selectionModel().selectedRows()}
        focus=m.rows[t.currentIndex().row()]['hash'] if t.currentIndex().isValid() else None
        rows=list(m.rows);self.sortrows(rows);w.during=True
        try:
            m.set(rows);sel=t.selectionModel()
            for n,x in enumerate(rows):
                idx=m.index(n,0)
                if x['hash'] in selected:sel.select(idx,QItemSelectionModel.Select|QItemSelectionModel.Rows)
                if x['hash']==focus:sel.setCurrentIndex(idx,QItemSelectionModel.NoUpdate)
            if focus:t.scrollTo(t.currentIndex())
        finally:w.during=False
        if focus:
            w.viewer.previous.setEnabled(t.currentIndex().row()>0)
            w.viewer.next.setEnabled(t.currentIndex().row()<len(rows)-1)
        self.viewport().update();w.controls()

class Events(QObject):
    done=Signal(object,object)
class ReadTimes(QRunnable):
    def __init__(self,rows,token,events):
        super().__init__();self.rows=rows;self.token=token;self.events=events
    def run(self):
        result={}
        try:
            paths={}
            for h,p,size,mt in self.rows:
                try:
                    stat=p.stat()
                    if stat.st_size==size and stat.st_mtime_ns==mt and '\n' not in str(p) and '\r' not in str(p):paths[p]=h
                except OSError:continue
            for path,tags in readtags(list(paths)).items():
                if path in paths and 'Error' not in tags:result[paths[path]]=recorded_time(path,tags)
        except Exception:pass
        self.events.done.emit(self.token,result)
