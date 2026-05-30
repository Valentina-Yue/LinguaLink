"""
链接引擎 v2.0 - 支持词形还原的内联链接
"""
import re
import spacy
from pathlib import Path
from typing import List, Dict, Set


class Linker:
    """管理所有笔记之间的内联链接"""
    
    def __init__(self, vault_path: Path):
        self.vault = Path(vault_path)
        self.woerter_dir = self.vault / "Woerter"
        self.saetze_dir = self.vault / "Saetze"
        self.quellen_dir = self.vault / "Quellen"
        
        # 加载德语 NLP 模型
        print("   📚 加载德语 NLP 模型...")
        try:
            self.nlp = spacy.load("de_core_news_sm")
        except OSError:
            print("   ⚠️ 未找到德语模型，正在下载...")
            import subprocess
            subprocess.run(["python", "-m", "spacy", "download", "de_core_news_sm"])
            self.nlp = spacy.load("de_core_news_sm")
        
        # 已知词汇：{原形: 文件名}
        self.word_index: Dict[str, str] = {}
        self._load_word_index()
    
    def _load_word_index(self):
        """从 Woerter 文件夹加载所有已知词汇，建立原形→文件名映射"""
        if not self.woerter_dir.exists():
            return
        
        self.word_index.clear()
        for md_file in self.woerter_dir.glob("*.md"):
            name = md_file.stem
            if name.startswith("Wort_"):
                raw_word = name[5:]  # 去掉 "Wort_" 前缀
                
                # 用 spaCy 获取原形
                doc = self.nlp(raw_word)
                lemma = doc[0].lemma_ if len(doc) > 0 else raw_word.lower()
                
                # 存储：原形 → 文件名，原始形式 → 文件名
                self.word_index[lemma.lower()] = name
                self.word_index[raw_word.lower()] = name
        
        print(f"   📚 已加载 {len(self.word_index)} 个词汇索引（含原形映射）")
    
    def scan_note_for_word_links(self, note_path: Path) -> int:
        """
        扫描一篇笔记的正文，用词形还原匹配已知词汇并替换为 [[链接]]
        保护 <!-- USER_EDIT_START --> ... <!-- USER_EDIT_END --> 区域不被修改
        """
        if not note_path.exists():
            return 0
        
        with open(note_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # 1. 提取并移除所有用户编辑区域（用占位符替换）
        user_sections = []
        def save_user_section(match):
            user_sections.append(match.group(0))
            placeholder = f'<!-- USER_SECTION_{len(user_sections)-1} -->'
            return placeholder
        
        pattern = r'<!-- USER_EDIT_START -->.*?<!-- USER_EDIT_END -->'
        content_without_user = re.sub(pattern, save_user_section, content, flags=re.DOTALL)
        
        # 2. 分离 frontmatter 和正文
        parts = content_without_user.split('---', 2)
        if len(parts) >= 3:
            frontmatter = parts[0] + '---' + parts[1] + '---'
            body = parts[2]
        else:
            frontmatter = ''
            body = content_without_user
        
        # 3. 用 spaCy 处理正文
        doc = self.nlp(body)
        
        # 4. 收集需要替换的位置（从后往前替换）
        replacements = []
        for token in doc:
            lemma = token.lemma_.lower()
            text = token.text
            
            if not token.is_alpha or len(text) < 2:
                continue
            
            # 跳过已在 [[ ]] 内的 token
            if self._is_inside_link(body, token.idx, token.idx + len(text)):
                continue
            
            match_key = None
            if lemma in self.word_index:
                match_key = lemma
            elif text.lower() in self.word_index:
                match_key = text.lower()
            
            if match_key:
                target_file = self.word_index[match_key]
                target_name = target_file.replace('.md', '')
                if target_name == note_path.stem:
                    continue
                replacements.append((token.idx, token.idx + len(text), target_name, text))
        
        # 5. 从后往前替换
        replacements.sort(key=lambda x: x[0], reverse=True)
        for start, end, target_name, original_text in replacements:
            body = body[:start] + f'[[{target_name}|{original_text}]]' + body[end:]
        
        links_added = len(replacements)
        
        # 6. 重组内容（frontmatter + 修改后的正文）
        new_content = frontmatter + body if frontmatter else body
        
        # 7. 把用户编辑区域放回去
        for i, section in enumerate(user_sections):
            placeholder = f'<!-- USER_SECTION_{i} -->'
            new_content = new_content.replace(placeholder, section)
        
        if links_added > 0:
            with open(note_path, 'w', encoding='utf-8') as f:
                f.write(new_content)
        
        return links_added
    
    def _is_inside_link(self, text: str, start: int, end: int) -> bool:
        """检查位置 [start:end] 是否已在 [[ ]] 内部"""
        before = text[max(0, start-15):start]
        after = text[end:min(len(text), end+15)]
        # 向前找到最近的 [[，向后找到最近的 ]]
        last_open = before.rfind('[[')
        last_close = before.rfind(']]')
        # 如果 [[ 在 ]] 之后，说明在链接内
        return last_open > last_close and ']]' not in before[last_open:]
    
    def _preserve_user_edits(self, old_content: str, new_content: str) -> str:
        """
        从旧内容中提取所有用户编辑区域，确保它们完整保留到新内容中。
        如果新内容中缺少对应的编辑区域，则在末尾追加。
        """
        import re
        
        pattern = r'<!-- USER_EDIT_START -->(.*?)<!-- USER_EDIT_END -->'
        old_matches = re.findall(pattern, old_content, re.DOTALL)
        
        if not old_matches:
            return new_content
        
        # 检查新内容中是否已有相同数量的编辑区域
        new_matches = re.findall(pattern, new_content, re.DOTALL)
        
        if len(new_matches) >= len(old_matches):
            # 新内容中区域数量足够，直接替换
            def replace_user_section(match, old_sections=iter(old_matches)):
                try:
                    user_content = next(old_sections)
                    return f'<!-- USER_EDIT_START -->\n{user_content.strip()}\n<!-- USER_EDIT_END -->'
                except StopIteration:
                    return match.group(0)
            
            new_content = re.sub(pattern, replace_user_section, new_content, flags=re.DOTALL)
        else:
            # 新内容中区域不足，替换已有的，然后追加剩余的
            new_content = self._preserve_user_edits(old_content, new_content)  # 递归替换已有的
            # 追加剩余的用户区域
            remaining = old_matches[len(new_matches):]
            extra_section = "\n\n## 📝 用户笔记\n"
            for user_content in remaining:
                extra_section += f'<!-- USER_EDIT_START -->\n{user_content.strip()}\n<!-- USER_EDIT_END -->\n'
            new_content += extra_section
        
        return new_content
    
    def scan_new_notes(self, new_note_paths: list) -> int:
        """
        增量扫描：只处理新增的笔记，并反向更新受影响的旧笔记。
        
        Args:
            new_note_paths: 新增笔记的文件路径列表
        
        Returns:
            建立的链接总数
        """
        # 记录处理前的词汇标题
        old_titles = set(self.word_index.keys())
        
        # 重新加载词汇索引（包含新笔记的词汇）
        self._load_word_index()
        
        # 找出新增的词汇标题
        new_titles = set(self.word_index.keys()) - old_titles
        
        total_links = 0
        
        # 1. 扫描新增的笔记本身
        for note_path in new_note_paths:
            if note_path.exists():
                count = self.scan_note_for_word_links(note_path)
                if count > 0:
                    print(f"   ✅ {note_path.name}: +{count} 个链接（新笔记）")
                total_links += count
        
        # 2. 反向更新受影响的旧笔记
        if new_titles:
            print(f"   📝 检测到 {len(new_titles)} 个新增词汇，更新受影响的旧笔记...")
            affected = self._find_affected_notes(new_titles)
            for old_note_path in affected:
                if old_note_path.exists() and old_note_path not in new_note_paths:
                    count = self.scan_note_for_word_links(old_note_path)
                    if count > 0:
                        print(f"   ✅ {old_note_path.name}: +{count} 个链接（反向更新）")
                    total_links += count
        
        print(f"🔗 增量扫描完成，共建立 {total_links} 个内联链接")
        return total_links
    
    def _find_affected_notes(self, new_titles: set) -> list:
        """
        找出包含新增词汇标题的旧笔记。
        用 spaCy 对每篇旧笔记正文做词形还原，检查是否包含 new_titles。
        """
        affected = []
        all_notes = []
        for d in [self.woerter_dir, self.saetze_dir, self.quellen_dir]:
            if d.exists():
                all_notes.extend(list(d.glob("*.md")))
        
        for note_path in all_notes:
            try:
                with open(note_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                # 只取正文（跳过 frontmatter）
                parts = content.split('---', 2)
                body = parts[2] if len(parts) >= 3 else content
                # 用 spaCy 做词形还原
                doc = self.nlp(body[:2000])  # 只取前 2000 字符加速
                lemmas = {t.lemma_.lower() for t in doc if t.is_alpha and len(t.text) > 1}
                # 检查是否与新增词汇有交集
                if lemmas & new_titles:
                    affected.append(note_path)
            except Exception:
                continue
        
        return affected    
    
    def full_rescan_all_notes(self) -> int:
        """全量扫描所有笔记，建立内联链接"""
        print("🔗 开始全量内联链接扫描（含词形还原）...")
        
        self._load_word_index()
        
        all_notes = []
        for d in [self.woerter_dir, self.saetze_dir, self.quellen_dir]:
            if d.exists():
                all_notes.extend(list(d.glob("*.md")))
        
        total_links = 0
        for note_path in all_notes:
            count = self.scan_note_for_word_links(note_path)
            if count > 0:
                print(f"   ✅ {note_path.name}: +{count} 个链接")
            total_links += count
        
        print(f"🔗 全量扫描完成，共建立 {total_links} 个内联链接")
        return total_links