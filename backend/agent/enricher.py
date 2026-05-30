"""
深度增强器 - 为高价值词汇和佳句生成详细解析
单独调用 DeepSeek，不受主流程 token 限制
"""
import time
from pathlib import Path
from .llm import DeepSeekClient

class Enricher:
    def __init__(self, llm_client=None):
        self.llm = llm_client or DeepSeekClient()
        # 加载增强专用 Prompt
        prompt_path = Path(__file__).parent.parent / "prompts" / "enricher_de.txt"
        with open(prompt_path, 'r', encoding='utf-8') as f:
            self.word_prompt = f.read()

    def enrich_word(self, word_info: dict, source_article: str) -> str:
        """为单个高价值词生成深度分析，返回 Markdown 片段"""
        word = word_info.get('word', '')
        prompt = self.word_prompt.replace('{word}', word)
        prompt = prompt.replace('{context_sentence}', word_info.get('context_sentence', ''))
        prompt = prompt.replace('{meaning_in_context}', word_info.get('meaning_in_context', ''))

        for attempt in range(2):
            try:
                response = self.llm.chat(
                    system_prompt=prompt,
                    user_message=f"请为 {word} 生成深度语言分析。",
                    temperature=0.3,
                    max_tokens=2048
                )
                return response
            except Exception as e:
                if attempt == 1:
                    print(f"   ⚠️ 深度分析生成失败 ({word}): {e}")
                    return ""
                time.sleep(2)
        return ""

    def enrich_sentence(self, sent_info: dict) -> str:
        """为佳句生成深度赏析"""
        sentence = sent_info.get("sentence", "")
        sent_type = sent_info.get("type", "")
        
        prompt = f"""你是顶级德语文学评论家和语言学家。请为以下德语佳句撰写深度赏析。

句子：{sentence}
类型：{sent_type}

请用中文撰写，包含以下部分（Markdown 格式，每个部分用 ## 标题）：

## 🎨 美学解析
- 修辞手法分析（隐喻、排比、倒装等）
- 节奏与韵律
- 意象与画面感

## 🧩 思维标本
- 这个句式反映了德语怎样的认知模式？
- 与中文/英语表达习惯的根本差异

## 💫 不可译之美
- 翻译成中文会丢失什么？
- 如何用中文迂回传达类似的韵味？

## 📊 语域变体
- 口语说法：
- 书面说法：
- 学术说法：
- 文学说法：

## ✨ 高水平仿写
- 原句美学核心：
- 仿写例句：
- 仿写说明：

请直接输出 Markdown，不要加任何前缀。"""

        for attempt in range(2):
            try:
                response = self.llm.chat(
                    system_prompt="你是德语文学分析专家。",
                    user_message=prompt,
                    temperature=0.4,
                    max_tokens=2048,
                )
                return response
            except Exception as e:
                if attempt == 1:
                    print(f"   ⚠️ 句子增强失败: {e}")
                    return ""
                time.sleep(2)
        return ""