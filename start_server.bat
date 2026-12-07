@echo off
setlocal
title SLSM - Stremio Local Subtitles Manager

rem Always run from the folder that contains this .bat file.
cd /d "%~dp0"

rem Keep UTF-8 logs readable and avoid Python encoding surprises on Windows.
chcp 65001 >nul
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

rem Default storage folder: <repo>\subtitles_data
rem Any extra argument is forwarded, e.g.:
rem   start_server.bat --port 8080
rem   start_server.bat --storage-path "D:\My_Series\CustomSubs"
set "STORAGE=%~dp0subtitles_data"

where slsm-server >nul 2>nul
if not errorlevel 1 (
    echo Iniciando SLSM via slsm-server...
    slsm-server --storage-path "%STORAGE%" %*
    goto :finished
)

where python >nul 2>nul
if not errorlevel 1 (
    echo Iniciando SLSM via python -m slsm.server...
    python -m slsm.server --storage-path "%STORAGE%" %*
    goto :finished
)

where py >nul 2>nul
if not errorlevel 1 (
    echo Iniciando SLSM via py -3 -m slsm.server...
    py -3 -m slsm.server --storage-path "%STORAGE%" %*
    goto :finished
)

echo.
echo Python nao foi encontrado no PATH.
echo Instale o Python 3 e rode: pip install -e .
echo.
pause
exit /b 1

:finished
if errorlevel 1 (
    echo.
    echo O servidor terminou com erro.
    echo Se as dependencias ainda nao estiverem instaladas, rode: pip install -e .
    echo.
    pause
)
endlocal
