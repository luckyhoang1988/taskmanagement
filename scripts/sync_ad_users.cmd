@echo off
REM Wrapper cho Task Scheduler: đồng bộ nhân viên từ AD vào ITTMS.
REM Tự xác định thư mục dự án từ vị trí script (scripts\..), ép UTF-8, ghi log.
setlocal
cd /d "%~dp0.."
set PYTHONUTF8=1
if not exist "logs" mkdir "logs"
echo ============================================================ >> "logs\sync_ad_users.log"
echo [%date% %time%] Bat dau dong bo AD >> "logs\sync_ad_users.log"
"venv\Scripts\python.exe" manage.py sync_ad_users >> "logs\sync_ad_users.log" 2>&1
echo [%date% %time%] Ket thuc (exit %errorlevel%) >> "logs\sync_ad_users.log"
endlocal
