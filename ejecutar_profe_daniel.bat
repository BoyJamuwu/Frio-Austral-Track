@echo off
REM ==========================================================================
REM  Frio-Austral Track - Ejecucion con doble clic (revision del profesor Daniel)
REM
REM  Instala las dependencias, crea la base de datos SQLite con datos de prueba,
REM  levanta la API (Django) y el panel web (React) y abre el navegador.
REM
REM  Usa SQLite SOLO en esta ejecucion (variable DB_ENGINE=sqlite en este
REM  proceso). La configuracion oficial del proyecto sigue siendo MySQL:
REM  ver README.md, seccion 2.
REM
REM  Requisitos: Python 3.10 o superior y Node.js 20 o superior.
REM ==========================================================================
setlocal EnableExtensions
chcp 65001 >nul
title Frio-Austral Track - Instalacion y ejecucion
cd /d "%~dp0"

set "BACK=%~dp0backend"
set "FRONT=%~dp0frontend"
set "VPY=%BACK%\.venv\Scripts\python.exe"
set "DB_ENGINE=sqlite"

echo.
echo  ==============================================================
echo    FRIO-AUSTRAL TRACK - Instalacion y ejecucion automatica
echo    Base de datos: SQLite (no requiere MySQL)
echo  ==============================================================
echo.

REM --- 1. Python --------------------------------------------------------------
echo [1/6] Buscando Python...
set "PY="
py -3 --version >nul 2>&1 && set "PY=py -3"
if not defined PY (
    python --version >nul 2>&1 && set "PY=python"
)
if not defined PY goto :falta_python
%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if errorlevel 1 goto :falta_python
for /f "delims=" %%V in ('%PY% --version') do echo       %%V encontrado.

REM --- 2. Node.js -------------------------------------------------------------
echo [2/6] Buscando Node.js...
where npm >nul 2>&1
if errorlevel 1 goto :falta_node
for /f "delims=" %%V in ('node --version') do echo       Node.js %%V encontrado.

REM --- 3. Dependencias del backend ---------------------------------------------
echo [3/6] Instalando dependencias del backend (la primera vez tarda unos minutos)...
if not exist "%VPY%" (
    %PY% -m venv "%BACK%\.venv"
    if errorlevel 1 goto :error
)
"%VPY%" -m pip install --disable-pip-version-check -q -r "%BACK%\requirements-alternativo.txt"
if errorlevel 1 goto :error

REM Archivo .env del backend: se crea solo si no existe (no pisa uno propio).
if not exist "%BACK%\.env" (
    for /f "delims=" %%K in ('"%VPY%" -c "import secrets; print(secrets.token_urlsafe(50))"') do set "CLAVE=%%K"
    call :crear_env
)

REM --- 4. Base de datos SQLite ------------------------------------------------
echo [4/6] Preparando la base de datos SQLite...
pushd "%BACK%"
"%VPY%" manage.py migrate --noinput -v 0
if errorlevel 1 (popd & goto :error)
"%VPY%" manage.py shell -c "import sys; from core.models import Usuario; sys.exit(0 if Usuario.objects.filter(username='admin').exists() else 1)" >nul 2>&1
if errorlevel 1 (
    echo       Cargando usuarios y datos de prueba...
    "%VPY%" manage.py seed_demo
    if errorlevel 1 (popd & goto :error)
) else (
    echo       La base ya tiene datos de prueba.
)
popd

REM --- 5. Dependencias del frontend --------------------------------------------
echo [5/6] Instalando dependencias del panel web (la primera vez tarda unos minutos)...
if not exist "%FRONT%\.env" copy /y "%FRONT%\.env.example" "%FRONT%\.env" >nul
pushd "%FRONT%"
call npm install --no-audit --no-fund --loglevel=error
if errorlevel 1 (popd & goto :error)
popd

REM --- 6. Levantar los servidores ----------------------------------------------
echo [6/6] Iniciando la API y el panel web...
netstat -ano | findstr /r /c:":8000 .*LISTENING" >nul
if errorlevel 1 (
    start "Frio-Austral API - NO CERRAR" /D "%BACK%" cmd /k ""%VPY%" manage.py runserver 127.0.0.1:8000"
) else (
    echo       La API ya estaba en ejecucion.
)
netstat -ano | findstr /r /c:":5173 .*LISTENING" >nul
if errorlevel 1 (
    start "Frio-Austral Panel web - NO CERRAR" /D "%FRONT%" cmd /k "npm run dev"
) else (
    echo       El panel web ya estaba en ejecucion.
)

echo       Esperando que los servidores respondan...
where curl >nul 2>&1
if errorlevel 1 (
    timeout /t 15 /nobreak >nul
    goto :abrir
)
set /a INTENTOS=0
:esperar
set /a INTENTOS+=1
curl -s -o nul http://127.0.0.1:8000/api/salud/ && curl -s -o nul http://localhost:5173 && goto :abrir
if %INTENTOS% geq 90 goto :abrir
timeout /t 1 /nobreak >nul
goto :esperar

:abrir
start "" http://localhost:5173
echo.
echo  ==============================================================
echo    LISTO. El panel se abrio en el navegador:
echo       http://localhost:5173
echo.
echo    Usuarios de prueba (contrasena de todos: FrioAustral2026!)
echo       admin          Administrador
echo       operaciones    Encargado de operaciones
echo       calidad        Encargado de calidad
echo       conductor1     Conductor
echo       cliente_hotel  Cliente
echo.
echo    Para detener el sistema cierre las dos ventanas negras
echo    "NO CERRAR" (API y Panel web).
echo    Para volver a los datos iniciales borre el archivo
echo    backend\db_pruebas.sqlite3 y ejecute de nuevo este archivo.
echo  ==============================================================
echo.
pause
exit /b 0

REM ---------------------------------------------------------------------------
:crear_env
> "%BACK%\.env" echo # Creado por ejecutar_profe_daniel.bat (revision con SQLite). Ver .env.example.
>>"%BACK%\.env" echo DJANGO_SECRET_KEY=%CLAVE%
>>"%BACK%\.env" echo DJANGO_DEBUG=False
>>"%BACK%\.env" echo DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost
>>"%BACK%\.env" echo DB_ENGINE=sqlite
>>"%BACK%\.env" echo CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
>>"%BACK%\.env" echo FRONTEND_URL=http://localhost:5173
>>"%BACK%\.env" echo DEMO_PASSWORD=FrioAustral2026!
exit /b 0

:falta_python
echo.
echo  [X] No se encontro Python 3.10 o superior.
echo      Descarguelo de https://www.python.org/downloads/
echo      IMPORTANTE: marque "Add Python to PATH" al instalar.
echo      Luego ejecute de nuevo este archivo.
start "" https://www.python.org/downloads/
goto :fin_error

:falta_node
echo.
echo  [X] No se encontro Node.js.
echo      Descargue la version LTS de https://nodejs.org/
echo      Luego ejecute de nuevo este archivo.
start "" https://nodejs.org/
goto :fin_error

:error
echo.
echo  [X] Ocurrio un error en el paso anterior (revise el mensaje de arriba).
echo      Verifique su conexion a internet y ejecute de nuevo este archivo.

:fin_error
echo.
pause
exit /b 1
