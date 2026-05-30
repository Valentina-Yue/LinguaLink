"""
向量数据库客户端 - 封装 ChromaDB 操作
用于语义检索和跨文本链接
"""
import os
from pathlib import Path
from typing import List, Dict, Optional
import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer


class VectorStore:
    """ChromaDB 向量存储客户端"""
    
    def __init__(self, persist_dir: str = None):
        if persist_dir is None:
            persist_dir = Path(__file__).parent.parent / "chroma_db"
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        
        # 初始化 ChromaDB 客户端（本地持久化）
        self.client = chromadb.PersistentClient(
            path=str(self.persist_dir),
            settings=Settings(anonymized_telemetry=False)
        )
        
        # 创建或获取集合
        self.collection = self.client.get_or_create_collection(
            name="lingualink_notes",
            metadata={"hnsw:space": "cosine"}  # 使用余弦相似度
        )
        
        # 加载句子嵌入模型（德语优化模型）
        print("🧠 加载向量模型...")
        self.model = SentenceTransformer(
            "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"  # 多语言模型，德语效果好
        )
        print(f"✅ 向量存储已初始化 (持久化目录: {self.persist_dir})")
    
    def add_notes(self, notes: List[Dict]):
        """
        批量添加笔记到向量库
        
        Args:
            notes: 列表，每个元素包含:
                - id: 唯一标识（如文件路径）
                - text: 笔记全文（用于生成向量）
                - metadata: 元数据（类型、标签、来源等）
        """
        if not notes:
            return
        
        ids = [n["id"] for n in notes]
        texts = [n["text"] for n in notes]
        metadatas = [n.get("metadata", {}) for n in notes]
        
        # 生成向量
        embeddings = self.model.encode(texts).tolist()
        
        self.collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=texts,
            metadatas=metadatas
        )
        print(f"   📊 已添加 {len(notes)} 条笔记到向量库")
    
    def search_similar(
        self,
        query_text: str,
        top_k: int = 5,
        filter_type: Optional[str] = None
    ) -> List[Dict]:
        """
        搜索语义相似的笔记
        
        Args:
            query_text: 查询文本
            top_k: 返回最相似的数量
            filter_type: 可选过滤，如 "word", "sentence"
        
        Returns:
            相似笔记列表，每个包含 id, distance, metadata
        """
        where_filter = None
        if filter_type:
            # ChromaDB 的 where 语法：字段必须是字符串值
            where_filter = {"type": {"$eq": filter_type}}
        
        results = self.collection.query(
            query_texts=[query_text],
            n_results=top_k,
            where=where_filter,
            include=["metadatas", "distances"]
        )
        
        if not results["ids"][0]:
            return []
        
        similar = []
        for i, note_id in enumerate(results["ids"][0]):
            distance = results["distances"][0][i]
            similarity = 1 - distance
            if similarity > 0.35:  # 只保留中等以上相似度
                similar.append({
                    "id": note_id,
                    "similarity": round(similarity, 3),
                    "metadata": results["metadatas"][0][i]
                })
        
        return similar
    
    def update_note(self, note_id: str, new_text: str, new_metadata: Dict = None):
        """更新已有笔记的向量和内容"""
        # ChromaDB 不支持直接更新，需先删除再添加
        try:
            self.collection.delete(ids=[note_id])
        except Exception:
            pass
        
        embedding = self.model.encode([new_text]).tolist()
        self.collection.add(
            ids=[note_id],
            embeddings=embedding,
            documents=[new_text],
            metadatas=[new_metadata or {}]
        )
    
    def count(self) -> int:
        """返回存储的笔记数量"""
        return self.collection.count()