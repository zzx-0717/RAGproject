from core import *
qs="""BM25和词频是什么关系|忘了BM25的打分因素|BM25参数写错了怎么排查
向量检索为什么可以匹配同义表达|记不清向量检索的相似度算法|向量检索归一化操作出错
Rerank能找回漏掉的段落吗|Rerank在生成之后执行吗|忘了重排序的用途
RAG是什么|RAG建索引和编码顺序|记不清检索增强生成的全称
Shuffle为什么要分组|Shuffle在Map阶段之前吗|忘记Shuffle的功能
文本分块太短有什么影响|文本分块与编码先后关系|文本分块长度参数写错
Prompt需要哪些内容|忘了提示词的约束|Prompt写错导致引用缺失
Recall的分母是什么|忘记召回率公式|Recall算错了，检出六条共十条
Precision与返回项数的关系|记不清精确率定义|Precision算错，返回八条命中六条
FAISS支持什么搜索|忘了FAISS的索引类型|FAISS维度报错""".splitlines()
cases=[]
for (f,t,s),line,kinds in zip(chunks(RAW/'课程笔记.md'),qs,['032','032','013','013','013','012','032','032','032','032']):
    for q,k in zip(line.split('|'),kinds):
        cases.append(dict(q=q,kind=['概念不清','流程混淆','计算或操作失误','记忆不牢'][int(k)],tags=[t],answer=s,source=f))
for q in ['光合作用是什么','如何做红烧肉','量子纠缠的原理','唐诗有哪些流派','勾股定理怎么证明']:
    cases.append(dict(q=q,kind=rules[-1][0],tags=[],answer=REFUSE,source=None))

# 依次为无术语困惑、具体错题、多知识点错题、资料不足题。
extra = [
    ('我换了个说法，一个字都没对上，怎么还能搜到意思差不多的段落？', '概念不清', ['向量检索'], '问题和段落编码后可以按相似度匹配同义表达。'),
    ('一段话拆得很碎，前半句的条件在上一段，后半句就看不懂了，怎么办？', '概念不清', ['文本分块'], '片段太短会丢失上下文，可让相邻片段适当重叠。'),
    ('头一轮没挑出来的那篇，后面给入选的文章重新打分时还能捞回来吗？', '概念不清', ['Rerank'], '重新打分只针对候选段落，无法找回未入选的资料。'),
    ('同一个词在一篇文章里多出现一次，加的分每次都一样多吗？', '概念不清', ['BM25'], '词频增加时收益逐渐饱和。'),
    ('老师说过，给机器写要求时，手头材料不够该让它怎么回？我又忘了。', '记忆不牢', ['Prompt'], '要求回答以证据为限，证据不足时拒答。'),
    ('八条结果里六条有用，我把 Precision 写成了 8÷6，哪里反了？', '计算或操作失误', ['Precision'], '应以返回项数为分母，精确率为 6÷8，即 75%。'),
    ('总共十条相关记录，我找出六条，作业上 Recall 填了 40%，对吗？', '计算或操作失误', ['Recall'], '召回率为 6÷10，即 60%。'),
    ('我给 FAISS 存的是 384 维，查询直接传了 768 维，为什么跑不通？', '计算或操作失误', ['FAISS'], '添加与查询向量维度必须一致。'),
    ('我画的图把 Shuffle 放在 Reduce 完成以后才开始，这步放对了吗？', '流程混淆', ['Shuffle'], 'Shuffle 在 Map 输出和 Reduce 处理之间。'),
    ('我在卷子上写 BM25 能直接理解同义改写，老师给划掉了，为什么？', '概念不清', ['BM25'], 'BM25 适合精确术语匹配，不能直接理解同义改写。'),
    ('相关的共十条，返回八条命中六条。我代入后写 Recall 是 75%，Precision 是 60%，是不是弄反了？', '计算或操作失误', ['Recall','Precision'], '召回率用全部相关项作分母，为 60%。精确率用返回项作分母，为 75%。'),
    ('我在 RAG 流程图里先让模型写完答案，再做 Rerank，还指望它补回漏掉的材料，哪里有问题？', '流程混淆', ['RAG','Rerank'], '应在召回后、生成前重排序。它只能重新打分，不能补回未入选的材料。'),
    ('我说 BM25 专门找同义句，向量检索肯定不会漏掉编号，这两句话都对吗？', '概念不清', ['BM25','向量检索'], 'BM25 适合精确术语匹配，向量检索能匹配同义表达，但可能漏掉精确编号。'),
    ('老师让填 BM25 在这次实验里用的 k1 和 b 的具体数值，笔记里是多少？', '资料缺失', [], REFUSE),
    ('下周这门课在哪间教室考试，几点开考？', '资料缺失', [], REFUSE),
]
for q, kind, tags, answer in extra:
    cases.append(dict(q=q, kind=kind, tags=tags, answer=answer, source='课程笔记.md' if tags else None))

# 合并已有问题，避免重建时覆盖手工标注。
tests = DATA / 'test_questions.json'
mistakes = DATA / 'mistakes.jsonl'
for path in (tests, mistakes):
    raw = path.read_text('utf-8-sig') if path.exists() else ''
    if path == tests:
        rows = json.loads(raw or '[]')
    else:
        rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
    known = {x['q'] for x in rows}
    rows.extend(x for x in cases if x['q'] not in known and (path == tests or x['tags']))
    if path == tests:
        output = json.dumps(rows, ensure_ascii=False, indent=2)
    else:
        output = chr(10).join(json.dumps(x, ensure_ascii=False) for x in rows)
    path.write_text(output + chr(10), encoding='utf8')
