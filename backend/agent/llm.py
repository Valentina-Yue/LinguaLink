"""
LLM 调用模块 - 封装 DeepSeek API 调用
支持同步输出，自动处理错误重试和 JSON 修复（含截断修复）
"""
import os
import json
import time
import re
from pathlib import Path
from typing import Dict, List, Optional, Any
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()


class DeepSeekClient:
    """DeepSeek API 客户端封装"""
    
    def __init__(self):
        api_key = os.getenv("DEEPSEEK_API_KEY")
        base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1")
        
        if not api_key:
            raise ValueError(
                "❌ 未找到 DEEPSEEK_API_KEY！\n"
                "请在 backend/.env 文件中设置: DEEPSEEK_API_KEY=sk-your-key"
            )
        
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.model = "deepseek-chat"
        self.max_retries = 3
        self.retry_delay = 2
        
        print(f"✅ DeepSeek 客户端已初始化 (模型: {self.model})")
    
    def chat(
        self,
        system_prompt: str,
        user_message: str,
        temperature: float = 0.3,
        max_tokens: int = 8192,
        response_format: Optional[str] = None,
    ) -> str:
        """发送聊天请求（非流式）"""
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ]
        
        for attempt in range(self.max_retries):
            try:
                kwargs = {
                    "model": self.model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                }
                
                if response_format == "json_object":
                    kwargs["response_format"] = {"type": "json_object"}
                
                response = self.client.chat.completions.create(**kwargs)
                content = response.choices[0].message.content
                
                print(f"   📥 收到响应: {len(content)} 字符")
                return content
                
            except Exception as e:
                print(f"⚠️ 第 {attempt + 1} 次调用失败: {e}")
                if attempt < self.max_retries - 1:
                    print(f"   {self.retry_delay} 秒后重试...")
                    time.sleep(self.retry_delay)
                else:
                    raise RuntimeError(f"❌ DeepSeek API 调用失败: {e}")
    
    def _extract_json(self, text: str) -> str:
        """从文本中提取 JSON 字符串"""
        match = re.search(r'```json\s*\n(.*?)\n```', text, re.DOTALL)
        if match:
            return match.group(1).strip()
        
        match = re.search(r'```\s*\n(.*?)\n```', text, re.DOTALL)
        if match:
            return match.group(1).strip()
        
        start = text.find('{')
        if start == -1:
            return text
        
        depth = 0
        in_string = False
        escape_next = False
        
        for i in range(start, len(text)):
            char = text[i]
            if escape_next:
                escape_next = False
                continue
            if char == '\\':
                escape_next = True
                continue
            if char == '"' and not escape_next:
                in_string = not in_string
                continue
            if not in_string:
                if char == '{':
                    depth += 1
                elif char == '}':
                    depth -= 1
                    if depth == 0:
                        return text[start:i+1]
        
        return text[start:]
    
    def _repair_truncated_json(self, json_str: str) -> str:
        """
        修复被截断的 JSON：
        1. 移除最后一行如果包含未闭合字符串
        2. 补全缺失的括号
        3. 如果仍然无效，逐字符回退找到合法结尾
        """
        # 策略1：移除最后一行（如果引号不匹配）
        lines = json_str.split('\n')
        if len(lines) > 1:
            last_line = lines[-1]
            quote_count = last_line.count('"') - last_line.count('\\"')
            if quote_count % 2 != 0:
                # 未闭合字符串，移除最后一行
                json_str = '\n'.join(lines[:-1])
        
        # 去除尾部逗号
        json_str = json_str.rstrip()
        if json_str.endswith(','):
            json_str = json_str[:-1].rstrip()
        
        # 补全缺失的 }, ] 括号
        open_braces = json_str.count('{') - json_str.count('}')
        open_brackets = json_str.count('[') - json_str.count(']')
        json_str += '}' * open_braces
        json_str += ']' * open_brackets
        
        # 尝试解析，如果失败，逐渐回退
        return json_str

    def _repair_json(self, json_str: str) -> str:
        """尝试修复 JSON，包括截断和多层提取"""
        repaired = self._repair_truncated_json(json_str)
        # 移除尾部多余的逗号
        repaired = re.sub(r',\s*([}\]])', r'\1', repaired)
        # 尝试解析
        try:
            json.loads(repaired)
            return repaired
        except json.JSONDecodeError:
            # 如果失败，从尾部逐渐删除字符，直到找到合法的 JSON
            for i in range(len(repaired), 0, -1):
                truncated = repaired[:i].rstrip()
                if truncated.endswith(','):
                    truncated = truncated[:-1].rstrip()
                # 补全括号
                open_b = truncated.count('{') - truncated.count('}')
                open_br = truncated.count('[') - truncated.count(']')
                truncated += '}' * open_b + ']' * open_br
                try:
                    json.loads(truncated)
                    return truncated
                except json.JSONDecodeError:
                    continue
        raise ValueError("无法修复 JSON")
    
    def chat_json(
        self,
        system_prompt: str,
        user_message: str,
        temperature: float = 0.1,
    ) -> Dict[str, Any]:
        """发送请求并解析为 JSON（增强版）"""
        response_text = self.chat(
            system_prompt=system_prompt,
            user_message=user_message,
            temperature=temperature,
            max_tokens=8192,
        )
        
        # 保存原始响应用于调试
        debug_path = Path(__file__).parent.parent / "debug_last_response.json"
        with open(debug_path, 'w', encoding='utf-8') as f:
            f.write(response_text)
        
        errors = []
        
        # 尝试1：直接解析
        try:
            return json.loads(response_text)
        except json.JSONDecodeError as e:
            errors.append(f"直接解析失败: {e}")
        
        # 尝试2：提取后解析
        try:
            extracted = self._extract_json(response_text)
            return json.loads(extracted)
        except json.JSONDecodeError as e:
            errors.append(f"提取后解析失败: {e}")
        
        # 尝试3：修复截断后解析（增强版）
        try:
            extracted = self._extract_json(response_text)
            repaired = self._repair_json(extracted)
            return json.loads(repaired)
        except (json.JSONDecodeError, ValueError) as e:
            errors.append(f"修复后解析失败: {e}")
        
        # 尝试4：更激进的修复——找到最后一个完整的 "key": "value" 对，截断并闭合
        try:
            extracted = self._extract_json(response_text)
            # 找到最后一个完整的 "key": "value" 或 "key": {...}
            # 简单方法：找最后一个 }, 或 ], 或 "key": "value" 后跟逗号
            # 从后往前扫描，找到最后一个完整的结构
            # 这里我们采用简单策略：找到最后一个成功的 "}," 或 "]," 或 "}" 
            # 然后截断到那里并补全
            # 但为了通用，使用 _repair_truncated_json 已经做了一些补全，如果仍失败则放弃
            pass
        except Exception:
            pass
        
        # 全部失败
        print(f"\n{'='*60}")
        print(f"❌ JSON 解析全部失败")
        print(f"   响应长度: {len(response_text)} 字符")
        print(f"   错误详情:")
        for err in errors:
            print(f"   - {err}")
        print(f"\n   响应尾部 500 字符:")
        print(f"   {response_text[-500:]}")
        print(f"\n   完整响应已保存至: {debug_path}")
        print(f"{'='*60}")
        
        raise RuntimeError(
            f"❌ 无法解析 AI 返回的 JSON（已尝试 3 种方式）\n"
            f"请检查 {debug_path} 查看原始响应"
        )


if __name__ == "__main__":
    print("=" * 60)
    print("🧠 DeepSeek 客户端测试")
    print("=" * 60)
    
    try:
        client = DeepSeekClient()
        
        print("\n--- 测试德语处理能力 ---")
        
        system_prompt = """你是一位专业的德语教师。请用中文回复。
用户会给你一个德语单词，请解释它的：
1. 中文意思
2. 词性（名词要注明 der/die/das）
3. 复数形式（如果是名词）
4. 一个例句（带中文翻译）

请以 JSON 格式返回：
{{
  "word": "原词",
  "meaning": "中文意思",
  "gender": "der/die/das 或 无",
  "plural": "复数 或 无",
  "example": {{"de": "德语例句", "zh": "中文翻译"}}
}}"""
        
        user_msg = "der Augenblick"
        
        result = client.chat_json(system_prompt, user_msg)
        
        print(f"\n📖 单词: {result.get('word')}")
        print(f"📝 意思: {result.get('meaning')}")
        print(f"🏷️ 词性: {result.get('gender')}")
        print(f"📚 复数: {result.get('plural')}")
        print(f"💬 例句: {result['example']['de']}")
        print(f"   翻译: {result['example']['zh']}")
        
        print("\n✅ DeepSeek 客户端测试成功！")
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")