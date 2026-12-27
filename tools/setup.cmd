@echo off
setlocal
pushd "%~dp0.." || exit /b 1
set "BOOT=%TEMP%\rubick-%RANDOM%-%RANDOM%-%RANDOM%"
mkdir "%BOOT%" || exit /b 1
echo [1/6] CPython 3.13.12 x64
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $p=Join-Path $env:BOOT 'python.zip'; Invoke-WebRequest -UseBasicParsing -Uri 'https://www.python.org/ftp/python/3.13.12/python-3.13.12-embed-amd64.zip' -OutFile $p; if ((Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash -ne '76f238f606250c87c6beac75dccd35ee99070a13490555936abb6cb64ecce3d0') {throw 'Python SHA256 mismatch'}; Expand-Archive -LiteralPath $p -DestinationPath (Join-Path $env:BOOT 'py')"
if errorlevel 1 goto failed
"%BOOT%\py\python.exe" -B "tools\install.py" "%BOOT%"
if errorlevel 1 goto failed
rmdir /s /q "%BOOT%"
popd
exit /b 0
:failed
echo Installation stopped. Temporary files in "%BOOT%".
popd
exit /b 1
