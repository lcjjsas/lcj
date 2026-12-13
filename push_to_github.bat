@echo off
chcp 65001 >nul
title 推送 toutun-hydro 到 GitHub

set "GIT=C:\Users\21483\Documents\deepseek-harness\default-workspace\tools\mingit\cmd\git.exe"
set "HOME=C:\Users\21483\Documents\deepseek-harness\default-workspace\_githome"
set "GIT_SSL_NO_VERIFY=1"
set "GIT_TERMINAL_PROMPT=0"
cd /d "%~dp0"

echo ============================================
echo   推送仓库到 https://github.com/lcjjsas/toutun-hydro
echo ============================================
echo.
echo 前提：已在 GitHub 上创建空仓库 toutun-hydro（不要勾 README）
echo.

set /p TOKEN=请粘贴 GitHub Token（ghp_ 开头）后回车：

if "%TOKEN%"=="" (
  echo 没有输入 Token，退出。
  pause
  exit /b 1
)

"%GIT%" remote remove origin >nul 2>&1
"%GIT%" remote add origin https://%TOKEN%@github.com/lcjjsas/toutun-hydro.git

echo.
echo 正在推送，大约 55 MB，请耐心等待……
"%GIT%" -c http.sslBackend=openssl -c http.postBuffer=524288000 push -u origin main

if errorlevel 1 (
  echo.
  echo 推送失败。常见原因：
  echo   1. 仓库还没创建，或名字不是 toutun-hydro
  echo   2. Token 权限不够（需要 repo 或 Contents: Read and write）
  echo   3. Token 已过期
) else (
  echo.
  echo 推送成功！打开 https://github.com/lcjjsas/toutun-hydro 查看
  echo 建议推送完成后到 GitHub 设置里把该 Token 删除。
)

rem 清掉带 Token 的远程地址，避免留在配置里
"%GIT%" remote set-url origin https://github.com/lcjjsas/toutun-hydro.git >nul 2>&1

pause
