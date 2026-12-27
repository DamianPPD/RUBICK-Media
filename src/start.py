# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DamianPPD
import os,sys,traceback
from pathlib import Path
if __name__=='__main__':
    try:
        if os.name=='nt':
            qt=Path(sys.executable).parent/'PySide6'
            if qt.exists():
                os.environ['QT_PLUGIN_PATH']=str(qt/'plugins')
                os.environ['QT_QPA_PLATFORM_PLUGIN_PATH']=str(qt/'plugins'/'platforms')
                dirs=[os.add_dll_directory(str(d)) for d in (qt,qt.parent/'shiboken6')]
        from ui import make_app,Window
        app=make_app()
        window=Window()
        window.show()
        sys.exit(app.exec())
    except Exception:
        if os.name=='nt':
            import ctypes
            ctypes.windll.user32.MessageBoxW(0,'Rozpakuj cały ZIP i uruchom START.cmd.\n\n'+traceback.format_exc(),'RUBICK Media',16)
        raise
