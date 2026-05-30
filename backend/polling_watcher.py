"""
轮询监听 Inbox 文件夹，自动处理新文章（修复编码和超时）
"""
import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

import time
import subprocess
import threading
from pathlib import Path

INBOX_DIR = Path(__file__).parent / "lingualink_vault" / "Inbox"
TRIGGER_SCRIPT = Path(__file__).parent / "trigger.py"
PYTHON_EXE = Path(__file__).parent / "venv" / "Scripts" / "python.exe"

INBOX_DIR.mkdir(parents=True, exist_ok=True)
print(f"[监听] 文件夹: {INBOX_DIR}")
print("拖入德语文章即可自动处理。按 Ctrl+C 停止。")

processed_files = set()

def process_article(file_path: Path):
    """在新线程中处理文章，完成后移动到 Archiv"""
    print(f"\n[开始] {file_path.name}")
    cmd = [str(PYTHON_EXE), str(TRIGGER_SCRIPT), str(file_path)]
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            encoding='utf-8',
            errors='replace',
            timeout=1200
        )
        print(result.stdout)
        if result.returncode != 0:
            print(f"[错误] {result.stderr}")
        else:
            # 处理成功，移动到 Archiv
            archiv_dir = INBOX_DIR.parent / "Archiv"
            archiv_dir.mkdir(parents=True, exist_ok=True)
            target = archiv_dir / file_path.name
            # 如果 Archiv 中已有同名文件，加序号
            if target.exists():
                stem = file_path.stem
                suffix = file_path.suffix
                counter = 1
                while target.exists():
                    target = archiv_dir / f"{stem}_{counter}{suffix}"
                    counter += 1
            file_path.rename(target)
            print(f"[完成] {file_path.name} → Archiv")
    except subprocess.TimeoutExpired:
        print(f"[超时] {file_path.name} 处理超过20分钟，跳过")
    except Exception as e:
        print(f"[异常] {e}")

while True:
    try:
        for f in INBOX_DIR.glob("*"):
            if f.suffix.lower() in ['.md', '.txt'] and f.is_file():
                if f not in processed_files:
                    processed_files.add(f)
                    # 启动新线程处理，避免阻塞监听循环
                    t = threading.Thread(target=process_article, args=(f,), daemon=True)
                    t.start()
        time.sleep(3)
    except KeyboardInterrupt:
        print("\n[停止] 监听已结束")
        break