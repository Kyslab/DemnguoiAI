@echo off
rem ===========================================================================
rem  Bam dup vao file nay de bat dau dem nguoi qua cong.
rem
rem  Khong can go lenh gi ca. Cua so den nay cu de yen - tat no la tat luon
rem  chuong trinh. Muon dung thi bam phim q tren cua so theo doi, hoac dong
rem  cua so do.
rem ===========================================================================
chcp 65001 >nul
cd /d "%~dp0"
title Dem nguoi qua cong - de yen cua so nay

echo.
echo   Dang khoi dong, cho vai giay...
echo.

if not exist ".venv\Scripts\python.exe" (
  echo   KHONG TIM THAY .venv\Scripts\python.exe
  echo   Thu muc chuong trinh co the da bi di chuyen hoac thieu file.
  echo.
  pause
  exit /b 1
)

rem %* : cho phep them tham so khi can, vi du:  "CHAY DEM NGUOI.bat" --thu-tuc 1
".venv\Scripts\python.exe" theo_doi.py %*
set MA=%ERRORLEVEL%

if not "%MA%"=="0" (
  echo.
  echo   ===============================================================
  echo    CHUONG TRINH DUNG DO LOI. Doc dong bao loi ngay phia tren.
  echo.
  echo    Hay gap nhat:
  echo      - "could not open port"  : dang co mot ban khac chay roi,
  echo                                 hoac chua cam cap USB cua Wemos.
  echo      - "Khong tim thay cong"  : cam lai cap USB roi chay lai.
  echo   ===============================================================
  echo.
  pause
)
