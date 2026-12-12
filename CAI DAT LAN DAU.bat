@echo off
rem ===========================================================================
rem  Chay file nay MOT LAN tren may moi, truoc khi dung "CHAY DEM NGUOI.bat".
rem
rem  No tao moi truong Python rieng cho chuong trinh (thu muc .venv) roi tai
rem  cac thu vien can thiet. Can mang Internet, mat khoang 1-3 phut.
rem ===========================================================================
chcp 65001 >nul
cd /d "%~dp0"
title Cai dat lan dau - Dem nguoi qua cong

echo.
echo   ======================================================
echo    CAI DAT LAN DAU
echo    Thu muc: %CD%
echo   ======================================================
echo.

rem --- Tim Python. Uu tien bo khoi dong "py" vi no biet moi ban da cai. ---
set PY=
py -3 --version >nul 2>&1
if not errorlevel 1 set PY=py -3
if defined PY goto :co_python
python --version >nul 2>&1
if not errorlevel 1 set PY=python
:co_python

if not defined PY (
  echo   KHONG TIM THAY PYTHON TREN MAY NAY.
  echo.
  echo   Hay tai ban 3.9 tro len tai  https://www.python.org/downloads/
  echo   Luc cai NHO TICH o "Add python.exe to PATH" o man hinh dau tien,
  echo   roi chay lai file nay.
  echo.
  pause
  exit /b 1
)

echo   Dung Python: %PY%
%PY% --version
echo.

if exist ".venv\Scripts\python.exe" (
  echo   Da co san moi truong .venv - chi cap nhat thu vien.
) else (
  echo   Dang tao moi truong rieng .venv ...
  %PY% -m venv .venv
  if errorlevel 1 (
    echo.
    echo   KHONG TAO DUOC .venv. Kiem tra lai ban Python vua cai.
    pause
    exit /b 1
  )
)

echo.
echo   Dang tai thu vien, cho mot chut...
echo.
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo   TAI THU VIEN THAT BAI. Thuong la do mang. Thu chay lai file nay.
  pause
  exit /b 1
)

echo.
echo   ======================================================
echo    XONG. Tu gio chi can bam dup "CHAY DEM NGUOI.bat".
echo.
echo    Con mot viec nua phai lam bang tay: cai driver cho
echo    cap USB cua Wemos (CH340). Xem muc "Cai driver" trong
echo    file README.md.
echo   ======================================================
echo.
pause
