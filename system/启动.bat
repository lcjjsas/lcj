@echo off
chcp 65001 >nul
cd /d %~dp0
set PYTHONPATH=%~dp0..\pylibs
echo [1/2] 初始化数据库与模拟数据...
python seed.py
echo [2/2] 启动 Web 服务 http://127.0.0.1:5000
python app.py
pause
