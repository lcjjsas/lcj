@echo off
chcp 65001 >nul
cd /d %~dp0
title 头屯河水文测报平台 启动器

set "PY=C:\Users\21483\AppData\Local\Programs\Python\Python39\python.exe"
set "PYTHONPATH=%~dp0..\pylibs"

echo ============================================
echo   头屯河上游流域水文自动测报系统
echo ============================================
echo.

echo [1/4] 检查 Docker ...
docker info >nul 2>&1
if errorlevel 1 (
  echo    Docker 没启动，正在尝试打开 Docker Desktop ...
  start "" "C:\Program Files\Docker\Docker\Docker Desktop.exe"
  echo    等待 Docker 就绪（约 40 秒）...
  timeout /t 40 >nul
)

echo [2/4] 启动 PostgreSQL 与 Mosquitto ...
docker compose up -d
timeout /t 6 >nul

echo [3/4] 启动 MQTT 采集服务 ...
start "采集服务" cmd /k ""%PY%" collector_provider.py"

echo [4/4] 启动网站 ...
start "网站" cmd /k ""%PY%" app.py"

timeout /t 5 >nul
start http://127.0.0.1:8000

echo.
echo 已完成。浏览器应自动打开 http://127.0.0.1:8000
echo 账号 admin  密码 admin123
echo 关闭本窗口不会停止服务；要停止请关掉"采集服务"和"网站"两个黑窗口。
echo.
pause
