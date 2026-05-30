@echo off
echo 正在启动 LinguaLink 后端服务...
start "LinguaLink-API" cmd /k "cd /d D:\Dev\LinguaLink\backend && venv\Scripts\activate && python run_server.py"
timeout /t 2 /nobreak >nul
echo 正在启动文件监听器...
start "LinguaLink-Watcher" cmd /k "cd /d D:\Dev\LinguaLink\backend && venv\Scripts\activate && python polling_watcher.py"
echo LinguaLink 已启动！
echo 将德语文章拖入 lingualink_vault\Inbox 即可自动处理。