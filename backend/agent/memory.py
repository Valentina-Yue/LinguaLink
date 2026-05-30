"""
用户画像管理器 - LinguaLink 的记忆核心
负责存储、更新和检索学习者的所有信息
支持多语言（德语/英语/...）
"""
import json
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional, Any


class UserProfile:
    """
    学习者的数字孪生
    - 记录语言水平、词汇量、偏好
    - 跟踪学习历程
    - 提供个性化标注决策依据
    """
    
    def __init__(self, profile_dir: str = "user_data"):
        """
        初始化用户画像
        
        参数:
            profile_dir: 存储画像数据的文件夹路径
        """
        # Path 是 Python 处理文件路径的工具，跨平台兼容
        self.profile_dir = Path(profile_dir)
        # 确保文件夹存在，不存在就自动创建
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        
        # 三个数据文件的路径
        self.profile_path = self.profile_dir / "learner_profile.json"      # 主画像
        self.vocabulary_path = self.profile_dir / "vocabulary_bank.json"   # 词汇库
        self.history_path = self.profile_dir / "learning_history.json"     # 学习历史
        
        # 初始化默认数据
        self.data = self._get_default_profile()
        self.vocabulary = self._get_default_vocabulary()
        self.history = self._get_default_history()
        
        # 从磁盘加载已有数据（如果存在则覆盖默认值）
        self.load()
    
    def _get_default_profile(self) -> Dict[str, Any]:
        """
        默认用户画像 —— 德语学习者版本
        
        你可以直接修改这个字典来定制你的画像，
        也可以后续通过 Agent 自动更新。
        """
        return {
            # ===== 基本信息 =====
            "user_id": "learner_001",
            "language": "german",                # 目标语言：german / english
            "native_language": "chinese",        # 母语
            
            # ===== 语言水平 =====
            # CEFR 等级: A1, A2, B1, B2, C1, C2
            "cefr_level": "B1",                  # 德语中级偏低，可根据实际情况调整
            
            # 估算词汇量
            "estimated_vocabulary": 4000,         # 德语B1约需4000-5000词
            
            # ===== 已掌握的语法结构 =====
            "mastered_grammar": [
                "present_tense",              # 现在时
                "perfect_tense",              # 完成时
                "modal_verbs",                # 情态动词 (können, müssen...)
                "accusative_case",            # 第四格
                "dative_case",                # 第三格
                "main_clause_word_order",     # 主句语序
                "adjective_endings_basic",    # 基础形容词词尾
            ],
            
            # ===== 盲点 / 薄弱环节（Agent 会重点标注） =====
            "blind_spots": [
                "subordinate_clause_word_order",   # 从句语序（动词放末尾）
                "genitive_case",                   # 第二格
                "passive_voice",                   # 被动态
                "konjunktiv_II",                   # 第二虚拟式（würde, hätte, wäre）
                "prepositions_with_case",          # 介词搭配（an/auf/in + 格）
                "separable_verbs",                 # 可分动词 (anfangen → fängt an)
                "adjective_endings_complex",       # 复杂形容词词尾变化
                "relative_pronouns",               # 关系代词 (der/die/das)
            ],
            
            # ===== 学习偏好 =====
            "preferences": {
                # 喜欢被标注的句子类型
                "favorite_sentence_types": [
                    "metaphor",                   # 暗喻
                    "idiom",                      # 习语/惯用语
                    "elegant_expression",         # 优美表达
                    "colloquial_phrase",          # 口语地道说法
                    "quotation",                  # 名言引用
                ],
                
                # 标注语言偏好
                "annotation_language": "mixed",    # mixed: 中德混合 / german_only / chinese
                
                # 是否展示词源
                "show_etymology": True,
                
                # 是否展示发音
                "show_pronunciation": True,
                
                # 是否展示词性（德语名词的词性非常重要）
                "show_gender": True,               # der/die/das
                
                # 是否展示复数形式
                "show_plural": True,
            },
            
            # ===== 学习目标 =====
            "learning_goals": [
                "read_literature",                # 阅读德语文学
                "understand_news",                # 看懂德语新闻
                "daily_conversation",             # 日常对话
                "academic_german",                # 学术德语
            ],
            
            # ===== 元数据（自动维护，不要手动修改） =====
            "created_at": datetime.now().isoformat(),
            "last_updated": datetime.now().isoformat(),
        }
    
    def _get_default_vocabulary(self) -> Dict[str, Any]:
        """
        词汇库 —— 跟踪每个单词的学习状态
        
        结构说明:
        - known_words: 你声明"我已经认识"的词（初始为空，可以手动添加）
        - learning_words: 系统标注过、你正在学习的词
        - mastered_words: 系统判定你已经掌握的词
        """
        return {
            "known_words": [
                # 在这里添加你确定已掌握的德语基础词
                # 例如: "der", "die", "das", "und", "sein", "haben", "werden"
                "der", "die", "das", "und", "oder", "aber",
                "sein", "haben", "werden", "können", "müssen",
                "ich", "du", "er", "sie", "es", "wir", "ihr",
                "nicht", "auch", "noch", "schon", "immer",
                "in", "an", "auf", "mit", "von", "zu", "aus",
                "ein", "eine", "einen", "einem", "einer",
                "groß", "klein", "gut", "schlecht", "neu", "alt",
                "gehen", "kommen", "machen", "sagen", "sehen",
                "heute", "morgen", "gestern", "jetzt", "dann",
            ],
            "learning_words": {
                # 格式示例:
                # "der Augenblick": {
                #     "encounters": 2,
                #     "first_seen": "2024-05-20",
                #     "last_seen": "2024-06-15",
                #     "mastery_level": 0.4,
                #     "contexts": ["文章A", "文章B"],
                #     "gender": "der",
                #     "plural": "Augenblicke"
                # }
            },
            "mastered_words": [],
            "total_unique_words": 0,
        }
    
    def _get_default_history(self) -> Dict[str, Any]:
        """学习历史 —— 记录所有处理过的文章和统计数据"""
        return {
            "processed_articles": [],
            "total_annotations": 0,
            "daily_stats": {},
            "last_article_date": None,
        }
    
    # ============================================================
    #  数据持久化方法
    # ============================================================
    
    def load(self):
        """
        从磁盘加载所有数据
        如果文件不存在，使用默认值（已初始化）
        """
        if self.profile_path.exists():
            with open(self.profile_path, 'r', encoding='utf-8') as f:
                saved = json.load(f)
                self.data.update(saved)  # 用保存的值覆盖默认值
        
        if self.vocabulary_path.exists():
            with open(self.vocabulary_path, 'r', encoding='utf-8') as f:
                self.vocabulary = json.load(f)
        
        if self.history_path.exists():
            with open(self.history_path, 'r', encoding='utf-8') as f:
                self.history = json.load(f)
    
    def save(self):
        """
        保存所有数据到磁盘
        每次修改画像后调用此方法确保持久化
        """
        self.data["last_updated"] = datetime.now().isoformat()
        
        with open(self.profile_path, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)
        
        with open(self.vocabulary_path, 'w', encoding='utf-8') as f:
            json.dump(self.vocabulary, f, ensure_ascii=False, indent=2)
        
        with open(self.history_path, 'w', encoding='utf-8') as f:
            json.dump(self.history, f, ensure_ascii=False, indent=2)
    
    # ============================================================
    #  词汇追踪方法
    # ============================================================
    
    def is_known_word(self, word: str) -> bool:
        """
        判断一个词是否已被掌握
        
        参数:
            word: 要检查的单词
            
        返回:
            True: 已掌握 / False: 需要学习
        """
        word_clean = word.lower().strip()
        return (
            word_clean in self.vocabulary["known_words"] or
            word_clean in self.vocabulary["mastered_words"]
        )
    
    def record_word_encounter(self, word: str, source: str, metadata: Dict = None):
        """
        记录一次单词遇见 —— 自动更新掌握度
        
        参数:
            word: 遇见的单词
            source: 来源文章标识
            metadata: 额外信息，如 {"gender": "der", "plural": "Augenblicke"}
        """
        word_clean = word.lower().strip()
        
        # 已掌握的词，跳过
        if word_clean in self.vocabulary["mastered_words"]:
            return
        
        # 用户声明认识的词，第一次被系统遇见了 → 移入学习列表
        if word_clean in self.vocabulary["known_words"]:
            self.vocabulary["learning_words"][word_clean] = {
                "encounters": 2,
                "first_seen": datetime.now().strftime("%Y-%m-%d"),
                "last_seen": datetime.now().strftime("%Y-%m-%d"),
                "mastery_level": 0.3,
                "contexts": [source],
            }
            if metadata:
                self.vocabulary["learning_words"][word_clean].update(metadata)
            self.vocabulary["known_words"].remove(word_clean)
            return
        
        # 已经在学习中的词 → 更新状态
        if word_clean in self.vocabulary["learning_words"]:
            info = self.vocabulary["learning_words"][word_clean]
            info["encounters"] += 1
            info["last_seen"] = datetime.now().strftime("%Y-%m-%d")
            # 掌握度线性增长，每遇见一次 +0.15，上限1.0
            info["mastery_level"] = min(1.0, info.get("mastery_level", 0.1) + 0.15)
            if source not in info["contexts"]:
                info["contexts"].append(source)
            if metadata:
                info.update(metadata)
            
            # 遇见5次以上且掌握度>=0.8 → 自动标记为已掌握
            if info["encounters"] >= 5 and info["mastery_level"] >= 0.8:
                self.vocabulary["mastered_words"].append(word_clean)
                del self.vocabulary["learning_words"][word_clean]
                print(f"🎉 '{word_clean}' 已自动标记为掌握！")
            return
        
        # 全新的词 → 开始学习
        entry = {
            "encounters": 1,
            "first_seen": datetime.now().strftime("%Y-%m-%d"),
            "last_seen": datetime.now().strftime("%Y-%m-%d"),
            "mastery_level": 0.15,
            "contexts": [source],
        }
        if metadata:
            entry.update(metadata)
        
        self.vocabulary["learning_words"][word_clean] = entry
        self.vocabulary["total_unique_words"] += 1
    
    def get_word_status(self, word: str) -> Optional[Dict]:
        """
        获取单词的完整学习状态
        
        参数:
            word: 要查询的单词
            
        返回:
            None: 从未见过这个词
            {"status": "known"}: 用户声明认识
            {"status": "learning", ...}: 正在学习中，包含详细信息
            {"status": "mastered"}: 已掌握
        """
        word_clean = word.lower().strip()
        
        if word_clean in self.vocabulary["learning_words"]:
            return {
                "status": "learning",
                **self.vocabulary["learning_words"][word_clean]
            }
        elif word_clean in self.vocabulary["mastered_words"]:
            return {"status": "mastered", "word": word_clean}
        elif word_clean in self.vocabulary["known_words"]:
            return {"status": "known", "word": word_clean}
        return None
    
    # ============================================================
    #  文章处理追踪
    # ============================================================
    
    def add_processed_article(self, article_path: str, stats: Dict):
        """
        记录一篇已处理完成的文章
        
        参数:
            article_path: 文章文件路径
            stats: 统计数据，如 {"new_words_count": 15, "sentences_count": 8}
        """
        self.history["processed_articles"].append({
            "path": article_path,
            "processed_at": datetime.now().isoformat(),
            "stats": stats,
        })
        self.history["last_article_date"] = datetime.now().strftime("%Y-%m-%d")
        
        # 更新每日统计
        today = datetime.now().strftime("%Y-%m-%d")
        if today not in self.history["daily_stats"]:
            self.history["daily_stats"][today] = {"articles": 0, "new_words": 0}
        self.history["daily_stats"][today]["articles"] += 1
        self.history["daily_stats"][today]["new_words"] += stats.get("new_words_count", 0)
        
        self.save()
    
    # ============================================================
    #  画像摘要（用于注入 LLM Prompt）
    # ============================================================
    
    def get_profile_summary(self) -> str:
        """
        生成用户画像摘要文本
        这段文本会被注入到给 DeepSeek 的 Prompt 中，
        让模型理解你的水平和偏好
        """
        lang_name = "德语 (German)" if self.data["language"] == "german" else "英语 (English)"
        
        return f"""
## 学习者画像 (Learner Profile)
- 目标语言: {lang_name}
- 母语: {self.data['native_language']}
- CEFR 水平: {self.data['cefr_level']}
- 估算词汇量: {self.data['estimated_vocabulary']}
- 已掌握语法: {', '.join(self.data['mastered_grammar'])}
- 薄弱环节: {', '.join(self.data['blind_spots'])}
- 学习目标: {', '.join(self.data['learning_goals'])}
- 偏好句子类型: {', '.join(self.data['preferences']['favorite_sentence_types'])}
- 当前学习中词汇数: {len(self.vocabulary['learning_words'])}
- 已掌握词汇数: {len(self.vocabulary['mastered_words'])}
- 标注语言偏好: {self.data['preferences']['annotation_language']}
"""


# ============================================================
#  测试代码
# ============================================================
if __name__ == "__main__":
    print("=" * 60)
    print("🧠 LinguaLink - 用户画像系统测试 (德语版)")
    print("=" * 60)
    
    # 创建画像实例
    profile = UserProfile()
    print("\n✅ 用户画像已创建\n")
    print(profile.get_profile_summary())
    
    # 测试单词追踪
    print("\n--- 测试单词追踪 ---")
    
    # 模拟遇见一个德语词 "der Augenblick"（瞬间）
    profile.record_word_encounter(
        "der Augenblick", 
        "Zeit-Artikel-2024-05-20",
        metadata={"gender": "der", "plural": "Augenblicke"}
    )
    print("📖 第1次遇见: der Augenblick")
    
    profile.record_word_encounter(
        "der Augenblick", 
        "Spiegel-Essay-2024-06-01",
        metadata={"gender": "der", "plural": "Augenblicke"}
    )
    print("📖 第2次遇见: der Augenblick")
    
    # 查询状态
    status = profile.get_word_status("der Augenblick")
    print(f"\n📚 'der Augenblick' 学习状态:")
    print(f"   状态: {status['status']}")
    print(f"   遇见次数: {status['encounters']}")
    print(f"   掌握度: {status['mastery_level']:.0%}")
    print(f"   出现语境: {status['contexts']}")
    
    # 保存
    profile.save()
    print("\n✅ 画像已保存到 user_data/ 文件夹")
    print(f"   - {profile.profile_path}")
    print(f"   - {profile.vocabulary_path}")
    print(f"   - {profile.history_path}")