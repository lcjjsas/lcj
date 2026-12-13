@echo off
rem 平台守护脚本：以无控制台方式启动网站与采集服务（可重复执行，不重复启动）
cd /d "C:\Users\21483\Documents\deepseek-harness\default-workspace\toutun_hydro\platform"
set "PYTHONPATH=C:\Users\21483\Documents\deepseek-harness\default-workspace\toutun_hydro\platform;..\pylibs"
set "PYW=C:\Users\21483\AppData\Local\Programs\Python\Python39\pythonw.exe"
if not exist logs mkdir logs

rem 等 Docker 里的 PostgreSQL 起来（最多 90 秒）
set /a n=0
:waitdb
netstat -ano | findstr ":5432" | findstr "LISTENING" >nul
if not errorlevel 1 goto dbok
set /a n+=1
if %n% GEQ 45 goto dbok
timeout /t 2 >nul
goto waitdb
:dbok

rem 8000 端口没在监听才启动网站
netstat -ano | findstr ":8000" | findstr "LISTENING" >nul
if errorlevel 1 (
  start "" "%PYW%" -u app.py >> logs\web.log 2>&1
)

rem 采集服务用命令行参数判断是否已在运行
wmic process where "name='pythonw.exe' and commandline like '%%collector_provider%%'" get processid 2>nul | findstr /r "[0-9]" >nul
if errorlevel 1 (
  start "" "%PYW%" -u collector_provider.py >> logs\collector.log 2>&1
)
exit /b 0
