"""诊断向量库状态"""
from vector_store.chroma_client import VectorStore

vs = VectorStore()
print(f"向量库笔记总数: {vs.count()}")
print()

# 查看存储的元数据
results = vs.collection.get(include=['metadatas'])
print("所有笔记:")
for i, meta in enumerate(results['metadatas']):
    note_id = results['ids'][i]
    print(f"  [{i}] type={meta.get('type')}, source={meta.get('source')}, id={note_id}")

print("\n" + "="*60)
print("手动搜索测试（不过滤类型）")
print("="*60)

queries = ['Augenblick', 'achtsam', 'flüchtig', 'Augenblick der Stille']
for q in queries:
    # 直接调底层接口，不过滤
    results_raw = vs.collection.query(
        query_texts=[q],
        n_results=3,
        include=['metadatas', 'distances']
    )
    print(f'\n查询: "{q}"')
    if results_raw['ids'][0]:
        for j, note_id in enumerate(results_raw['ids'][0]):
            dist = results_raw['distances'][0][j]
            meta = results_raw['metadatas'][0][j]
            sim = 1 - dist
            print(f"  → {note_id} (相似度: {sim:.3f}, 类型: {meta.get('type')})")
    else:
        print("  → 无结果")

print("\n" + "="*60)
print("通过 search_similar 搜索（带过滤）")
print("="*60)

for q in queries:
    results_filtered = vs.search_similar(q, top_k=3)
    print(f'\n查询: "{q}"')
    if results_filtered:
        for r in results_filtered:
            print(f"  → {r['id']} (相似度: {r['similarity']})")
    else:
        print("  → 无结果")