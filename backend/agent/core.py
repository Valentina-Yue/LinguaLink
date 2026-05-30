"""
LinguaLink 核心 Agent
串联用户画像、LLM、向量数据库、模板引擎
实现"扔进文章 → 自动产出所有标注和笔记"
"""
import json
import re
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional

try:
    from .enricher import Enricher
except ImportError:
    from enricher import Enricher

try:
    from .memory import UserProfile
    from .llm import DeepSeekClient
except ImportError:
    from memory import UserProfile
    from llm import DeepSeekClient

from vector_store.chroma_client import VectorStore

try:
    from .linker import Linker
except ImportError:
    from linker import Linker

class LinguaLinkAgent:
    """
    LinguaLink 核心智能体
    
    工作流程:
    1. 读取文章
    2. 结合用户画像调用 LLM 进行深度标注
    3. 解析标注结果
    4. 生成原子笔记（生词卡片、佳句卡片等）
    5. 生成标注后的原文（带高亮和链接）
    6. 更新用户画像和词汇库
    """
    
    def __init__(self, user_profile: UserProfile = None):
        """
        初始化 Agent
        
        参数:
            user_profile: 用户画像实例，如果为 None 则自动创建
        """
        self.profile = user_profile or UserProfile()
        self.llm = DeepSeekClient()
        # 初始化向量存储
        self.vector_store = VectorStore()
        
        # 设置输出目录
        self.vault_dir = Path(__file__).parent.parent / "lingualink_vault"
        
        # 加载系统提示词模板
        prompt_path = Path(__file__).parent.parent / "prompts" / "annotator_de.txt"
        with open(prompt_path, 'r', encoding='utf-8') as f:
            self.system_prompt_template = f.read()
        
        # 加载笔记模板
        templates_dir = Path(__file__).parent.parent / "templates"
        with open(templates_dir / "word_card_de.md", 'r', encoding='utf-8') as f:
            self.word_template = f.read()
        with open(templates_dir / "sentence_card_de.md", 'r', encoding='utf-8') as f:
            self.sentence_template = f.read()
        
        print("✅ LinguaLink Agent 已初始化")
    
    def process_article(self, article_path: str, output_dir: str = None) -> Dict[str, Any]:
        """
        处理一篇文章：完整流程
        
        参数:
            article_path: 文章文件路径（.txt 或 .md）
            output_dir: 输出目录，默认为 article_path 的父目录
            
        返回:
            处理统计信息
        """
        article_path = Path(article_path)
        if not article_path.exists():
            raise FileNotFoundError(f"❌ 文章不存在: {article_path}")
        
        print(f"\n{'='*60}")
        print(f"📄 开始处理文章: {article_path.name}")
        print(f"{'='*60}")
        
        # 1. 读取文章
        print("📖 读取文章...")
        with open(article_path, 'r', encoding='utf-8') as f:
            article_text = f.read()
        print(f"   文章长度: {len(article_text)} 字符")
        
        # 2. 构建 Prompt（包含文章内容）
        print("🧠 构建分析 Prompt...")
        system_prompt = self._build_system_prompt(article_text)
        
        # 3. 调用 LLM
        system_prompt = self._build_system_prompt(article_text)
        print("🤖 调用 DeepSeek 进行深度分析...")
        try:
            annotation = self.llm.chat_json(
                system_prompt=system_prompt,
                user_message="请返回完整JSON。",
                temperature=0.2,
            )
        except Exception as e:
            raise RuntimeError(f"❌ LLM 分析失败: {e}")
        
        # 4. 解析和验证结果
        print("🔍 解析标注结果...")
        stats = self._parse_annotation_stats(annotation)
        print(f"   生词: {stats['new_words']} | 佳句: {stats['sentences']} | 语法: {stats['grammar']} | 习语: {stats['idioms']}")
        
        # 5. 生成原子笔记
        print("📝 生成原子笔记...")
        article_name = article_path.stem  # 不含扩展名的文件名
        generated_notes = self._generate_notes(annotation, article_name)
        print(f"   生成了 {len(generated_notes)} 条笔记")
        
        # 6. 更新用户画像
        print("📊 更新用户画像...")
        self._update_profile(annotation, article_name)
        
        # 7. 生成标注后的原文
        print("✨ 生成标注后原文...")
        annotated_text = self._generate_annotated_text(article_text, annotation)
        
        # 8. 保存所有文件（统一输出到扁平化 vault）
        vault_dir = self.vault_dir
        quellen_dir = vault_dir / "Quellen"
        woerter_dir = vault_dir / "Woerter"
        saetze_dir = vault_dir / "Saetze"
        
        for d in [quellen_dir, woerter_dir, saetze_dir]:
            d.mkdir(parents=True, exist_ok=True)
        
        output_dir = vault_dir  # 后面会用这个变量传递给 _save_results
        
        self._save_results(article_name, annotated_text, generated_notes, output_dir)
        
        # 9. 深度增强高价值词汇
        # ===== 新增：深度增强高价值词汇 =====
        print("🧠 开始深度增强高价值词汇...")
        enricher = Enricher(self.llm)
        enriched_count = 0

        for note in generated_notes:
            if note["type"] == "word" and note.get("is_high_value"):
                word_info = note.get("raw_info")
                if not word_info:
                    continue

                # 调用增强器生成深度分析
                enrichment = enricher.enrich_word(word_info, article_name)
                if not enrichment:
                    continue

                # 读取已保存的笔记文件，将内容插入到 ## 📚 补充信息 之前
                note_path = output_dir / "Woerter" / note["filename"]
                try:
                    with open(note_path, "r", encoding="utf-8") as f:
                        content = f.read()

                    # 定位插入点
                    placeholder = "## 📚 补充信息"
                    if placeholder in content:
                        content = content.replace(
                            placeholder,
                            enrichment + "\n" + placeholder,
                        )
                    else:
                        # 如果没有占位符，追加到末尾
                        content += "\n" + enrichment

                    # 写回文件
                    with open(note_path, "w", encoding="utf-8") as f:
                        f.write(content)

                    enriched_count += 1
                except Exception as e:
                    print(f"   ⚠️ 增强笔记失败 ({note['filename']}): {e}")

        print(f"   ✅ 已增强 {enriched_count} 个高价值词汇")
        
        # ===== 增强佳句 =====
        print("🧠 开始增强佳句赏析...")
        sent_enriched = 0
        for note in generated_notes:
            if note["type"] == "sentence":
                sent_info = note.get("raw_info")
                if not sent_info:
                    continue
                enrichment = enricher.enrich_sentence(sent_info)
                if not enrichment:
                    continue
                note_path = output_dir / "Saetze" / note["filename"]
                try:
                    with open(note_path, "r", encoding="utf-8") as f:
                        content = f.read()
                    placeholder = "<!-- SENTENCE_ENRICHMENT_PLACEHOLDER -->"
                    if placeholder in content:
                        content = content.replace(placeholder, enrichment)
                    else:
                        content += "\n" + enrichment
                    with open(note_path, "w", encoding="utf-8") as f:
                        f.write(content)
                    sent_enriched += 1
                except Exception as e:
                    print(f"   ⚠️ 增强句子失败 ({note['filename']}): {e}")
        print(f"   ✅ 已增强 {sent_enriched} 个佳句")
        
        
        # ===== 跨文本链接：检索相似笔记并建立双向链接 =====
        print("🔗 建立跨文本链接...")
        crosslinks = self._build_crosslinks(generated_notes, output_dir, article_name)
        print(f"   ✅ 已建立 {crosslinks} 个跨文本链接")
        
        # 将新笔记索引到向量库（供后续文章检索）
        vec_notes = []
        for note in generated_notes:
            if note["type"] == "word":
                note_path = output_dir / "Woerter" / note["filename"]
            else:
                note_path = output_dir / "Saetze" / note["filename"]
            
            if note_path.exists():
                with open(note_path, "r", encoding="utf-8") as f:
                    content = f.read()
                # 全局唯一 ID: "文章名/笔记文件名"
                unique_id = f"{article_name}/{note['filename']}"
                vec_notes.append({
                    "id": unique_id,
                    "text": content[:1000],
                    "metadata": {
                        "type": note["type"],
                        "source": article_name,
                        "filename": note["filename"]
                    }
                })
        
        if vec_notes:
            self.vector_store.add_notes(vec_notes)
            print(f"   📊 已将 {len(vec_notes)} 条新笔记索引到向量库")
        
        # 10. 记录处理历史
        self.profile.add_processed_article(str(article_path), {
            "new_words_count": stats['new_words'],
            "sentences_count": stats['sentences'],
            "grammar_count": stats['grammar'],
            "idioms_count": stats['idioms'],
        })
        
        print(f"\n✅ 处理完成！输出目录: {output_dir}")
        
        # 11. 增量内联链接扫描
        print("🔗 开始增量内联链接扫描...")
        try:
            linker = Linker(self.vault_dir)
            # 收集本次新增的所有笔记路径
            new_paths = []
            for note in generated_notes:
                if note["type"] == "word":
                    new_paths.append(woerter_dir / note["filename"])
                else:
                    new_paths.append(saetze_dir / note["filename"])
            # 原文也加入
            new_paths.append(quellen_dir / f"Quelle_{article_name}.md")
            
            total_links = linker.scan_new_notes(new_paths)
            print(f"   ✅ 增量链接扫描完成，共建立/更新 {total_links} 个内联链接")
        except Exception as e:
            print(f"   ⚠️ 内联链接扫描失败: {e}")
        
        return stats
    
    def _build_system_prompt(self, article_text: str) -> str:
        """构建系统提示词并填入文章"""
        profile_summary = self.profile.get_profile_summary()
        preferred_types = ', '.join(self.profile.data['preferences']['favorite_sentence_types'])
        blind_spots = ', '.join(self.profile.data['blind_spots'])
        return self.system_prompt_template.format(
            user_profile=profile_summary,
            preferred_types=preferred_types,
            blind_spots=blind_spots,
            article_text=article_text,
        )
        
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
    
    def _parse_annotation_stats(self, annotation: Dict) -> Dict[str, int]:
        """从标注结果中提取统计数据"""
        return {
            "new_words": len(annotation.get("new_words", [])),
            "sentences": len(annotation.get("highlighted_sentences", [])),
            "grammar": len(annotation.get("grammar_points", [])),
            "idioms": len(annotation.get("idioms", [])),
            "difficulty": annotation.get("summary", {}).get("article_difficulty_for_user", "unknown"),
        }
    
    def _generate_notes(
        self, annotation: Dict, source_article: str
    ) -> List[Dict[str, str]]:
        """
        根据标注结果生成所有原子笔记
        
        返回: [{"filename": "xxx.md", "content": "..."}, ...]
        """
        notes = []
        today = datetime.now().strftime("%Y-%m-%d")
        
        # 生成生词卡片
        for word_info in annotation.get("new_words", []):
            word = word_info.get("word", "")
            word_clean = re.sub(r'^(der|die|das)\s+', '', word)
            
            # 获取学习状态
            status = self.profile.get_word_status(word_clean)
            encounter_count = status.get("encounters", 0) if status else 1
            mastery_level = status.get("mastery_level", 0.1) if status else 0.1
            
            # 性别行
            gender = word_info.get("gender", "")
            gender_line = f"*{gender}*" if gender else ""
            
            # 遇见表格
            contexts = status.get("contexts", [source_article]) if status else [source_article]
            encounter_table = ""
            for i, ctx in enumerate(contexts[-5:], 1):  # 只显示最近5次
                encounter_table += f"| {i} | - | [[{ctx}]] | - |\n"
            
            # 相关词汇链接
            related = word_info.get("related_words", [])
            related_links = ""
            for rw in related:
                related_links += f"- [[{rw}]]\n"
            
                        # 提取深度字段
            etymology = word_info.get("etymology", "暂无词源信息")
            cultural_note = word_info.get("cultural_note", "暂无文化注释")
            closest_en = word_info.get("closest_en_equivalent", "暂无")
            common_mistakes = word_info.get("common_mistakes_chinese", "暂无")
            if isinstance(common_mistakes, list):
                common_mistakes = common_mistakes[0] if common_mistakes else "暂无"
            
            # 近义词矩阵转字符串
            syn_matrix = word_info.get("synonym_matrix", [])
            if syn_matrix:
                syn_lines = []
                for syn in syn_matrix[:2]:  # 最多显示2个
                    syn_lines.append(f"- **{syn.get('word','')}**: {syn.get('difference','')} (使用场景: {syn.get('when_to_use','')})")
                synonym_text = '\n'.join(syn_lines)
            else:
                synonym_text = "无"
            
            # 例句
            extra_example_de = word_info.get("extra_example", {}).get("de", "")
            extra_example_zh = word_info.get("extra_example", {}).get("zh", "")
            
            # 特殊变化
            special_parts = []
            if word_info.get("verb_conjugation"):
                special_parts.append(f"动词变位: {word_info['verb_conjugation']}")
            if word_info.get("adj_comparison"):
                special_parts.append(f"比较级/最高级: {word_info['adj_comparison']}")
            if word_info.get("noun_declension"):
                special_parts.append(f"特殊变格: {word_info['noun_declension']}")
            if word_info.get("particle_type"):
                special_parts.append(f"情态小品词: {word_info.get('tone_spectrum','')}")
            if word_info.get("es_type"):
                special_parts.append(f"es用法: {word_info['es_type']}")
            special_forms = '\n'.join(special_parts) if special_parts else "无特殊变化"
            
            gender = word_info.get("gender", "")
            gender_line = f"*{gender}*" if gender else ""
            
            # 填充模板
            content = self.word_template.format(
                word=word_info.get("word", ""),
                word_clean=word_clean,
                cefr_level=word_info.get("cefr_level", "?"),
                pos=word_info.get("pos", ""),
                gender=gender,
                plural=word_info.get("plural", ""),
                date=today,
                source_article=f"Quelle_{source_article}",
                encounter_count=encounter_count,
                mastery_level=f"{mastery_level:.0%}",
                meaning_in_context=word_info.get("meaning_in_context", ""),
                etymology=etymology,
                cultural_note=cultural_note,
                closest_en_equivalent=closest_en,
                synonym_matrix=synonym_text,
                common_mistakes_chinese=common_mistakes,
                context_sentence=word_info.get("context_sentence", ""),
                extra_example_de=extra_example_de,
                extra_example_zh=extra_example_zh,
                special_forms=special_forms,
                gender_line=gender_line,
                related_words_links=related_links,
                extra_info="",
            )
            
            
            safe_filename = re.sub(r'[<>:"/\\|?*]', '_', word_clean)
            notes.append({
                "filename": f"Wort_{safe_filename}.md",
                "content": content,
                "type": "word",
                "is_high_value": word_info.get("is_high_value", False),
                "raw_info": word_info,   # 保留原始信息，供增强器使用
            })
        
        # 生成佳句卡片
        for sent_info in annotation.get("highlighted_sentences", []):
            sentence = sent_info.get("sentence", "")
            sent_type = sent_info.get("type", "")
            type_map = {
                "metaphor": "暗喻",
                "idiom": "习语",
                "elegant_expression": "优美表达",
                "colloquial_phrase": "口语地道说法",
                "quotation": "名言引用",
                "complex_structure": "复杂结构",
            }
            
            content = self.sentence_template.format(
                sentence=sent_info.get("sentence", ""),
                sentence_type=sent_type,
                sentence_type_cn=type_map.get(sent_type, sent_type),
                beauty_analysis=sent_info.get("beauty_analysis", "（等待深度分析）"),
                grammar_breakdown=sent_info.get("grammar_breakdown", "无需特别拆解"),
                emotional_tone=sent_info.get("emotional_tone", "未指定"),
                can_be_memorized=sent_info.get("can_be_memorized", False),
                date=today,
                source_article=f"Quelle_{source_article}",
                imitation_example=sent_info.get("imitation_example", "*（模仿这个句式，写下你自己的句子）*"),
            )
            
            # 用句子前30个字符作为文件名
            safe_name = re.sub(r'[<>:"/\\|?*]', '_', sentence[:30])
            notes.append({
                "filename": f"Satz_{safe_name}.md",
                "content": content,
                "type": "sentence",
                "raw_info": sent_info,   # 保留句子原始信息
            })
        
        return notes
    
    def _generate_annotated_text(
        self, original_text: str, annotation: Dict
    ) -> str:
        """
        生成标注后的原文
        
        在生词处插入 [[链接]]，在佳句处添加标注
        """
        text = original_text
        
        # 标注生词：在词后面添加 Obsidian 链接
        for word_info in annotation.get("new_words", []):
            word_form = word_info.get("context_form", "")
            word = word_info.get("word", "")
            word_clean = re.sub(r'^(der|die|das)\s+', '', word)
            safe_name = re.sub(r'[<>:"/\\|?*]', '_', word_clean)
            
            if word_form and word_form in text:
                replacement = f"**{word_form}** [[Wort_{safe_name}|📖]]"
                text = text.replace(word_form, replacement, 1)
        
        # 标注佳句：在句子前添加标记
        for sent_info in annotation.get("highlighted_sentences", []):
            sentence = sent_info.get("sentence", "")
            sent_type = sent_info.get("type", "")
            emoji_map = {
                "metaphor": "🎨",
                "elegant_expression": "✨",
                "quotation": "💬",
                "idiom": "🗣️",
                "colloquial_phrase": "💬",
                "complex_structure": "🏗️",
            }
            emoji = emoji_map.get(sent_type, "💡")
            
            if sentence in text:
                safe_name = re.sub(r'[<>:"/\\|?*]', '_', sentence[:30])
                replacement = f'> [!quote] {emoji}\n> {sentence}\n> — [[Satz_{safe_name}|分析]]'
                text = text.replace(sentence, replacement, 1)
        
        return text
    
    def _update_profile(self, annotation: Dict, source: str):
        """根据本次标注结果更新用户画像"""
        for word_info in annotation.get("new_words", []):
            word = word_info.get("word", "")
            word_clean = re.sub(r'^(der|die|das)\s+', '', word)
            
            metadata = {
                "gender": word_info.get("gender"),
                "plural": word_info.get("plural"),
            }
            # 移除 None 值
            metadata = {k: v for k, v in metadata.items() if v}
            
            self.profile.record_word_encounter(word_clean, source, metadata)
        
        self.profile.save()
    
    def _save_results(
        self,
        article_name: str,
        annotated_text: str,
        notes: List[Dict],
        output_dir: Path,
    ):
        """保存所有处理结果"""
        # 创建子目录
        # 所有笔记直接存在 output_dir 下的对应子目录（已经创建好了）
        words_dir = output_dir / "Woerter"      # 生词
        sentences_dir = output_dir / "Saetze"   # 句子
        source_dir = output_dir / "Quellen"     # 原文
        
        # 不需要再 mkdir，因为外层已经创建了
        # words_dir.mkdir(parents=True, exist_ok=True)
        # sentences_dir.mkdir(parents=True, exist_ok=True)
        # source_dir.mkdir(parents=True, exist_ok=True)
        
        # 保存标注后的原文
        source_path = source_dir / f"Quelle_{article_name}.md"
        with open(source_path, 'w', encoding='utf-8') as f:
            f.write(annotated_text)
        
        # 保存笔记
        for note in notes:
            if note["type"] == "word":
                note_path = words_dir / note["filename"]
            else:
                note_path = sentences_dir / note["filename"]
            
            # 如果旧文件存在，保护用户编辑内容
            if note_path.exists():
                with open(note_path, 'r', encoding='utf-8') as f:
                    old_content = f.read()
                note["content"] = self._preserve_user_edits(old_content, note["content"])
            
            with open(note_path, 'w', encoding='utf-8') as f:
                f.write(note["content"])
        
        print(f"   📁 标注原文: {source_path}")
        print(f"   📁 生词笔记: {words_dir} ({len([n for n in notes if n['type']=='word'])} 个)")
        print(f"   📁 句子笔记: {sentences_dir} ({len([n for n in notes if n['type']=='sentence'])} 个)")
     
    def _build_crosslinks(self, notes: List[Dict], output_dir: Path, current_article: str) -> int:
        """
        为每个笔记查找相似旧笔记，并双向更新链接
        注意：此时新笔记尚未索引，所以只能找到旧笔记
        
        Returns:
            建立的链接总数
        """
        total_links = 0
        
        for note in notes:
            note_path = output_dir
            if note["type"] == "word":
                note_path = output_dir / "Woerter" / note["filename"]
                raw_word = note.get("raw_info", {}).get("word", "")
                context = note.get("raw_info", {}).get("context_sentence", "")
                meaning = note.get("raw_info", {}).get("meaning_in_context", "")
                query = f"{raw_word}: {meaning}. Context: {context}"[:500]
            else:
                note_path = output_dir / "Saetze" / note["filename"]
                sentence = note.get("raw_info", {}).get("sentence", "")
                beauty = note.get("raw_info", {}).get("beauty_analysis", "")
                query = f"{sentence} - {beauty}"[:500]
            
            if not query or not note_path.exists():
                continue
            
            # 检索相似的旧笔记（已索引的）
            similar = self.vector_store.search_similar(
                query_text=query,
                top_k=3,
                filter_type=note["type"]
            )
            
            if not similar:
                continue
            
            # 1. 更新新笔记：插入跨文本链接区域
            try:
                with open(note_path, "r", encoding="utf-8") as f:
                    content = f.read()
                
                link_section = "\n## 🔗 跨文本链接\n"
                for sim in similar:
                    sim_id = sim["id"]
                    # sim_id 格式: "文章名/笔记文件名"
                    # Obsidian 需要相对路径: ../旧文章/Wörter/文件名
                    parts = sim_id.split("/")
                    if len(parts) == 2:
                        old_article, old_filename = parts
                        sim_type = "Wörter" if note["type"] == "word" else "Sätze"
                        # 扁平化结构：所有笔记直接在 Woerter/ 或 Saetze/ 下
                        link_path = f"../{sim_type}/{old_filename}"
                        link_section += f"- [[{link_path}|{old_filename.replace('.md','')}]] (相似度: {sim['similarity']})\n"
                
                if "## 📚 补充信息" in content:
                    content = content.replace(
                        "## 📚 补充信息",
                        link_section + "\n## 📚 补充信息"
                    )
                elif "<!-- SENTENCE_ENRICHMENT_PLACEHOLDER -->" in content:
                    content = content.replace(
                        "<!-- SENTENCE_ENRICHMENT_PLACEHOLDER -->",
                        link_section + "\n<!-- SENTENCE_ENRICHMENT_PLACEHOLDER -->"
                    )
                else:
                    content += "\n" + link_section
                
                with open(note_path, "w", encoding="utf-8") as f:
                    f.write(content)
                
                total_links += len(similar)
                
            except Exception as e:
                print(f"   ⚠️ 更新新笔记链接失败 ({note['filename']}): {e}")
            
            # 2. 更新旧笔记：添加反向链接
            for sim in similar:
                sim_id = sim["id"]
                parts = sim_id.split("/")
                if len(parts) != 2:
                    continue
                old_article, old_filename = parts
                old_type = "Wörter" if note["type"] == "word" else "Sätze"
                sim_path = Path(self.vector_store.persist_dir).parent / "processed" / old_article / old_type / old_filename
                
                if not sim_path.exists():
                    continue
                
                try:
                    with open(sim_path, "r", encoding="utf-8") as f:
                        old_content = f.read()
                    
                    # 新笔记的相对路径
                    new_type = "Wörter" if note["type"] == "word" else "Sätze"
                    new_link_path = f"../{new_type}/{note['filename']}"
                    new_link = f"- [[{new_link_path}|{note['filename'].replace('.md','')}]] (新关联: {current_article})"
                    
                    if "## 🔗 跨文本链接" in old_content:
                        old_content = old_content.replace(
                            "## 🔗 跨文本链接",
                            f"## 🔗 跨文本链接\n{new_link}"
                        )
                    else:
                        # 在 ## 📚 补充信息 之前插入
                        if "## 📚 补充信息" in old_content:
                            old_content = old_content.replace(
                                "## 📚 补充信息",
                                f"## 🔗 跨文本链接\n{new_link}\n\n## 📚 补充信息"
                            )
                        else:
                            old_content += f"\n## 🔗 跨文本链接\n{new_link}\n"
                    
                    with open(sim_path, "w", encoding="utf-8") as f:
                        f.write(old_content)
                    
                except Exception as e:
                    print(f"   ⚠️ 更新旧笔记链接失败 ({sim_id}): {e}")
        
        return total_links


# ============================================================
#  测试代码
# ============================================================
if __name__ == "__main__":
    print("=" * 60)
    print("🤖 LinguaLink Agent 测试")
    print("=" * 60)
    
    try:
        agent = LinguaLinkAgent()
    except Exception as e:
        print(f"❌ Agent 初始化失败: {e}")
        import traceback
        traceback.print_exc()
        exit(1)
    
    # 创建测试用的德语文章目录
    test_article_dir = Path(__file__).parent.parent / "test_data"
    test_article_dir.mkdir(exist_ok=True)
    
    test_article = test_article_dir / "test_artikel.txt"
    
    if not test_article.exists():
        test_content = """Die Kunst des Moments

Im hektischen Alltag vergessen wir oft, innezuhalten und den Augenblick zu genießen. 
Dabei sind es gerade die kleinen Momente, die das Leben lebenswert machen. 
Der Duft von frischem Kaffee am Morgen, ein Lächeln von einem Fremden, 
das Rascheln der Blätter im Herbstwind.

Der Philosoph Friedrich Nietzsche schrieb einst: "Man muss noch Chaos in sich haben, 
um einen tanzenden Stern gebären zu können." Diese Worte erinnern uns daran, 
dass Kreativität und Schönheit oft aus der Unordnung entstehen.

Wenn wir lernen, die flüchtigen Augenblicke wertzuschätzen, 
entdecken wir eine tiefere Dimension des Alltags. 
Es geht nicht darum, jeden Moment festzuhalten, 
sondern darum, für die Magie des Gegenwärtigen offen zu sein.

Die Herausforderung besteht darin, dass unser Gehirn ständig 
nach Mustern sucht und dabei die Einzigartigkeit jedes Moments übersieht. 
Wer achtsam durchs Leben geht, dem offenbart sich jedoch eine Welt voller Wunder.        """
        with open(test_article, 'w', encoding='utf-8') as f:
            f.write(test_content)
        print(f"📝 已创建测试文章: {test_article}")
    
    # 处理第一篇文章
    try:
        stats = agent.process_article(str(test_article))
        print(f"\n📊 处理统计: {json.dumps(stats, ensure_ascii=False, indent=2)}")
    except Exception as e:
        print(f"❌ 处理第一篇文章失败: {e}")
        import traceback
        traceback.print_exc()
    
    # 创建第二篇测试文章
    test_article2_content = """Die Langsamkeit des Lebens

In einer Welt, die immer schneller wird, vergessen wir oft die Kunst des Verweilens. 
Der hektische Alltag lässt uns kaum noch Zeit, einen klaren Gedanken zu fassen. 
Doch wer lernt, die flüchtigen Momente zu schätzen, entdeckt eine tiefere Wahrheit.

Schon der Dichter Rilke wusste: "Wer zur Quelle gehen will, muss gegen den Strom schwimmen." 
Diese Worte erinnern uns daran, dass wahre Erkenntnis oft gegen die Strömung der Zeit 
errungen werden muss. Der Augenblick der Stille wird zur Quelle neuer Kraft.

Wenn wir achtsam durch die Tage gehen, offenbaren sich uns verborgene Zusammenhänge. 
Das Leben ist nicht nur eine Kette von Herausforderungen, sondern ein Gewebe aus 
kostbaren Augenblicken. Wer diese Kunst beherrscht, dem gehört die Welt in ihrer 
ganzen Fülle."""
    
    test_article2 = test_article_dir / "test_artikel2.txt"
    with open(test_article2, 'w', encoding='utf-8') as f:
        f.write(test_article2_content)
    print(f"📝 已创建第二篇测试文章: {test_article2}")
    
    # 处理第二篇文章（测试跨文本链接）
    try:
        print("\n" + "="*60)
        print("📄 处理第二篇文章（测试跨文本链接）...")
        print("="*60)
        stats2 = agent.process_article(str(test_article2))
        print(f"\n📊 处理统计: {json.dumps(stats2, ensure_ascii=False, indent=2)}")
    except Exception as e:
        print(f"❌ 处理第二篇文章失败: {e}")
        import traceback
        traceback.print_exc()