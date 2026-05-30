# 📊 LinguaLink 知识总览

## 🔥 待复习词汇
```dataview
TABLE mastery_level, encounter_count, cefr_level
FROM "Woerter"
WHERE mastery_level < 0.5
SORT mastery_level ASC
```

## 🌟 已掌握词汇
```dataview
TABLE mastery_level, encounter_count
FROM "Woerter"
WHERE mastery_level >= 0.8
SORT mastery_level DESC
```

## 💎 佳句收藏
```dataview
LIST FROM "Saetze" SORT file.name ASC
```

## 📖 原文
```dataview
LIST FROM "Quellen" SORT file.name ASC
```