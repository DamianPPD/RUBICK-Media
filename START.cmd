@echo off
setlocal
pushd "%~dp0" || exit /b 1
if exist "runtime\.rubick-2.0.0" if exist "runtime\pythonw.exe" if exist "exiftool\exiftool.exe" goto ready
echo RUBICK Media 2.0.0 - Windows x64
echo Pierwszy start pobierze ok. 300 MB z python.org, PyPI i SourceForge.
echo First launch downloads about 300 MB. Your media stays on this computer.
echo Uzyj osobnego folderu aplikacji. / Use a separate application folder.
choice /C YN /M "Pobrac zaleznosci / Download dependencies?"
if errorlevel 2 goto cancel
call tools\setup.cmd
if errorlevel 1 goto failed
:ready
start "" "runtime\pythonw.exe" -B "src\start.py"
:cancel
popd
exit /b 0
:failed
echo Sprawdz polaczenie i wolne miejsce. / Check connection and disk space.
pause
popd
exit /b 1
