import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

import requests
import json

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python trigger.py <文章路径>")
        sys.exit(1)

    article_path = sys.argv[1]
    print(f"[处理] 文章: {article_path}")

    try:
        resp = requests.post(
            "http://127.0.0.1:8000/process",
            json={"article_path": article_path},
            timeout=600
        )
        if resp.status_code == 200:
            result = resp.json()
            print("[完成] 处理成功！")
            print(json.dumps(result.get("stats", {}), indent=2, ensure_ascii=False))
        else:
            print(f"[失败] HTTP {resp.status_code}: {resp.text}")
    except Exception as e:
        print(f"[错误] 请求失败: {e}")