"""复盘诊断与间隔练习页面。"""
from datetime import datetime,timedelta
import json
import pandas as pd
import streamlit as st
from learning import DATA, LOG, attempts, schedule, audit, diagnose, CAUSES
from ui_records import short, citation


def diagnosis(r):
    if 'cause' not in r:
        cause, clues = diagnose(r, r.get('student', ''), r.get('reference', ''))
        r['cause'] = cause
        r['clues'] = clues
    with st.container(border=True):
        st.subheader('结构化诊断')
        c1,c2,c3,c4=st.columns(4)
        c1.metric('错因', r.get('cause') or '待确认')
        c2.metric('知识点', r.get('topic') or '待确认')
        c3.metric('历史正确率', '暂无自评' if r.get('rate') is None else f"{r['rate']:.0%}")
        c4.metric('掌握度', '暂无数据' if r.get('mastery') is None else f"{r['mastery']:.0%}")
        if r.get('difficulty'):
            st.caption('难度：'+str(r['difficulty']))
        if r.get('clues'):
            st.text('判断依据：'+'；'.join(str(x) for x in r['clues']))
        if r.get('priority') is not None:
            st.caption(
                f"复习优先级 {r['priority']:.0%} · 建议 {r.get('review_count',1)} 题 · "
                f"约 {r.get('review_minutes',0)} 分钟 · 下次 {r.get('next_review','待安排')}"
            )
        if r.get('variant_failed'):
            st.info('模型未返回可核验结果，已使用本地规则。')
        with st.expander('标准错因分类'):
            st.text('、'.join(CAUSES))


def evidence(r):
    if not r['hits']:
        return
    checks=audit(r)
    rows=[]
    for n,source,sim,coverage,state in checks:
        if coverage >= .7 and (sim is None or sim >= .65):
            confidence='较高'
        elif coverage >= .45 and (sim is None or sim >= .50):
            confidence='中等'
        else:
            confidence='较低'
        rows.append({
            '编号':n,
            '来源':source,
            '相似度':'未记录' if sim is None else f'{sim:.2f}',
            '词项重合':f'{coverage:.0%}',
            '可信度':confidence,
            '核对结果':state,
        })
    if any(x['可信度']=='较低' for x in rows):
        st.warning('部分证据需要人工核对。')
    with st.expander('引用一致性检查'):
        st.dataframe(pd.DataFrame(rows),hide_index=True,width='stretch')


def practice(r,key):
    """展示可核对的变式，将一次自评写入独立日志。"""
    name=r.get('topic') or next(iter(r.get('tags',[])),None)
    if not name or not r['hits']:
        return
    x=r.get('variant')
    if r.get('similar'):
        with st.expander('历史同类题'):
            for i,q in enumerate(r['similar'],1):
                st.text(f'{i}. {q}')
    exercises=r.get('evidence_exercises') or []
    if exercises:
        with st.expander(f'课件改写练习（{len(exercises)}）'):
            for i,item in enumerate(exercises,1):
                st.text(f'{i}. {item["question"]}')
                with st.expander('核对答案与出处'):
                    st.text(item['solution'])
                    st.caption(item['source'])
    st.subheader('变式练习')
    h=r['hits'][0]
    if x:
        question=x['question']
        solution=x['solution']+f"\n[{x['ref']}] "+x['quote']+'\n'+citation(r['hits'][x['ref']-1])
        st.caption('模型生成候选，解法需人工核对。')
    elif any(t.lower() in ('precision','recall','精确率','召回率') for t in r.get('tags',[])):
        size={'基础':10,'中等':20,'较难':30}.get(r.get('difficulty'),20)
        found=size//2+1
        returned=size-2
        question=f'系统中共有 {size} 条相关记录，返回 {returned} 条，其中 {found} 条相关。分别计算精确率和召回率。若再返回两条无关记录，哪个指标会变化？'
        solution=f'精确率 = {found}/{returned} = {found/returned:.1%}，召回率 = {found}/{size} = {found/size:.1%}。新增无关记录后，精确率下降为 {found/(returned+2):.1%}，召回率不变。'
        st.caption('本地计算变式，参数按难度调整。')
    else:
        text=h['text']
        token=next((t for t in [name,*r.get('tags',[])] if t in text),None)
        if token:
            start=max(0,text.index(token)-70)
            question='补全空缺，并说明判断依据。\n'+text[start:start+200].replace(token,'____')
            solution='空缺为“'+token+'”。\n'+text[start:start+200]
        else:
            question=f'围绕“{name}”，改变原题中的一个条件，说明结论是否变化，并写出课件依据。'
            solution='检查是否说明了原条件、新条件和判断依据。\n'+short(text,240)
        solution+='\n[1] '+citation(h)
    st.text(question)
    response=st.text_area('我的练习答案',key='try_'+key,height=90)
    with st.expander('核对参考答案与依据'):
        st.text(solution)
        a,b=st.columns(2)
        for col,ok in [(a,True),(b,False)]:
            if col.button('本次答对' if ok else '仍需复习',key=f'{key}_{ok}',disabled=not response.strip() or st.session_state.get('rated_'+key)==response):
                event=dict(topic=name,correct=ok,created_at=datetime.now().isoformat(timespec='seconds'))
                with LOG.open('a',encoding='utf8') as f:
                    f.write(json.dumps(event,ensure_ascii=False)+'\n')
                st.session_state['rated_'+key]=response
                st.success('已记录自评，复习计划已更新。')


def planner(records):
    st.subheader('今日复习计划')
    path=DATA/'review_progress.json'
    done=set(json.loads(path.read_text('utf8'))) if path.exists() else set()
    now=datetime.now()
    plan=schedule(records,attempts(),done,now)
    if not plan:
        st.info('先完成一次有课件依据的复盘，再查看复习计划。')
        return
    today=[x for x in plan if x['due'].date()<=now.date()]
    a,b,c=st.columns(3)
    a.metric('今日知识点',len(today))
    b.metric('建议练习',str(sum(x['count'] for x in today))+' 题')
    c.metric('预计用时',str(sum(x['minutes'] for x in today))+' 分钟')
    st.caption('知识点由课程资料自动提取，仅供复习参考。时间与掌握度为学习建议，没有作答记录时不计算正确率。')
    with st.expander('优先级与遗忘曲线如何计算'):
        st.write('优先级 = 45% × (1 − 掌握度) + 35% × 遗忘紧迫度 + 20% × 重要性。')
        st.write('掌握度以自评答对数加一除以练习次数加二估计，手动标记已掌握时下限为 80%。重要性由题目难度与出现次数等权估算。按指数曲线估计保持率，紧迫度为 1 减保持率。无时间的旧题默认安排今天。权重和间隔均为启发式设置。')
        focus=st.selectbox('查看预计保持率',[x['topic'] for x in plan])
        row=next(x for x in plan if x['topic']==focus)
        import math
        st.line_chart(pd.DataFrame({'间隔天数':range(15),'预计保持率（%）':[100*math.exp(-i/row['interval']) for i in range(15)]}),x='间隔天数',y='预计保持率（%）')
    st.dataframe(pd.DataFrame([{'知识点':x['topic'],'优先级':round(x['priority']*100),
        '掌握度估计':f"{x['mastery']:.0%}",'自评答对/总数':x['rate'],
        '复习日期':max(now.date(),x['due'].date()).isoformat(),'题数':x['count'],'分钟':x['minutes']} for x in plan]),hide_index=True,width='stretch')
    if not today:
        st.success('今天没有到期项目，可提前复习。')
    name=st.selectbox('开始练习',[x['topic'] for x in (today or plan)])
    row=next(x for x in plan if x['topic']==name)
    st.text('最近问题 · '+row['last']['q'])
    st.text('完成后建议下次复习 · '+(now+timedelta(days=row['interval'])).date().isoformat())
    practice(dict(row['last'],topic=name),'plan'+name+str(row['last'].get('created_at','')))

