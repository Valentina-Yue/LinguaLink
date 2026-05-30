import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# 确保能找到 agent 模块
sys.path.insert(0, str(Path(__file__).parent))

from agent.core import LinguaLinkAgent

load_dotenv()

app = FastAPI(title="LinguaLink Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class ProcessRequest(BaseModel):
    article_path: str

@app.get("/health")
def health():
    return {"status": "ok", "model_ready": bool(os.getenv("DEEPSEEK_API_KEY"))}

@app.post("/process")
async def process_article_endpoint(req: ProcessRequest):
    """
    接收文章路径，调用 Agent 处理，返回统计信息。
    """
    article_path = Path(req.article_path)
    if not article_path.exists():
        raise HTTPException(status_code=404, detail=f"文件不存在: {article_path}")
    
    try:
        agent = LinguaLinkAgent()
        stats = agent.process_article(str(article_path))
        return {"status": "success", "stats": stats}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))