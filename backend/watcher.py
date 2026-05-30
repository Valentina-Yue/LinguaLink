"""
自动监听 Inbox 文件夹，发现新文章立即处理
"""
import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

import time
import subprocess
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler


INBOX_DIR = Path(__file__).parent / "lingualink_vault" / "Inbox"
TRIGGER_SCRIPT = Path(__file__).parent / "trigger.py"
PYTHON_EXE = Path(__file__).parent / "venv" / "Scripts" / "python.exe"


class ArticleHandler(FileSystemEventHandler):
    def on_created(self, event):
        """文件被创建或移动进来时触发"""
        if event.is_directory:
            return
        file_path = Path(event.src_path)
        if file_path.suffix.lower() in ['.md', '.txt']:
            print(f"\n[新文件] {file_path.name}")
            time.sleep(1)
            self.process(file_path)

    def process(self, file_path: Path):
        """调用 trigger.py 处理文章"""
        cmd = [str(PYTHON_EXE), str(TRIGGER_SCRIPT), str(file_path)]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
            print(result.stdout)
            if result.returncode != 0:
                print(f"[错误] {result.stderr}")
        except Exception as e:
            print(f"[异常] {e}")


def main():
    INBOX_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[监听] 文件夹: {INBOX_DIR}")
    print("拖入德语文章即可自动处理。按 Ctrl+C 停止。")

    event_handler = ArticleHandler()
    observer = Observer()
    observer.schedule(event_handler, str(INBOX_DIR), recursive=False)
    observer.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
        print("\n[停止] 监听已结束")
    observer.join()


if __name__ == "__main__":
    main()