import sys,hashlib,json
from pathlib import Path
root=Path('/private/tmp/spydell-acceptance-20261225/source');sys.path.insert(0,str(root))
from skills.spydell.scripts.questions import preview

def item(key,topic='data',difficulty='simple',**kw): return dict(key=str(key),topic=topic,text='Question '+str(key),difficulty=difficulty,**kw)
def blocks(pending):
 h=[];out=[]
 while True:
  x=preview(len(h),h,pending)
  if not x['block']: break
  h=x['history']; out.append(len(x['block']))
 return out
out={'source_sha256':{str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (root/'skills/spydell/scripts/questions.py',root/'skills/spydell/references/dialogue.md',root/'skills/spydell-interviewer/SKILL.md')},'cases':{}}
expected={'simple12':[12],'simple16':[8,8],'medium8':[4,4],'complex4':[2,2],'medium2':[2]}
actual={f'{d}{n}':blocks([item(i,difficulty=d) for i in range(n)]) for d,n in [('simple',12),('simple',16),('medium',8),('complex',4),('medium',2)]}
assert actual==expected,(actual,expected)
out['cases']['Q19']={'result':'partial_pass','expected':expected,'observed':actual,'limitation':'Только формирование размеров из заранее размеченной сложности; диалог, самостоятельную оценку сложности и оценку владельца не проверяет.'}
qs=[item(i) for i in range(6)]; before=preview(10,[],qs)
replies={'16':{'text':'Б','status':'answered'},'15':{'text':'позже','status':'deferred'},'11':{'text':'да','status':'answered'},'13':{'text':'да','status':'answered'}}
after=preview(16,before['history'],[{'key':'4','resume':True},item('new')],replies)
assert [q['number'] for q in after['block']]==[15,17]
assert after['block'][0]['text']==qs[4]['text']
assert [q['number'] for q in after['history'] if q['status']=='open']==[12,14,17]
out['cases']['Q20']={'result':'partial_pass','observed':{'shown':[q['number'] for q in after['block']],'open':[q['number'] for q in after['history'] if q['status']=='open']},'limitation':'Вызов функции после передачи истории; отдельная новая сессия модели, общий ответ и снятие вопроса не проверены.'}
choice=item('deadline',topic='release',difficulty='complex',text_override=True); choice['text']='Какой общий срок?'
profiles=[dict(choice,profile=p) for p in ('user','contract','system')]
x=preview(0,[],profiles); assert len(x['block'])==1
answer=preview(1,x['history'],profiles,{'1':{'status':'answered','text':'единый срок после согласования'}});assert not answer['block'] and len(answer['history'])==1
out['cases']['Q30']={'result':'partial_pass','observed':{'initial_count':len(x['block']),'after_answer_count':len(answer['block'])},'limitation':'Один общий ключ и однократный ответ; последствия, независимая задача и повтор допуска трёх профилей не проверены.'}
original=item('contract',topic='api',difficulty='complex'); original['text']='Какая граница замены?'
x=preview(0,[],[original]);y=preview(1,x['history'],[original],{'1':{'status':'answered','text':'v2 заменяет только для клиента v2'}})
assert y['history'][0]['text']==original['text'] and 'только' in y['history'][0]['response'] and not y['block']
out['cases']['Q31']={'result':'partial_pass','observed':{'old_question':y['history'][0]['text'],'response':y['history'][0]['response'],'new_questions':len(y['block'])},'limitation':'Сохранение вопроса и границы ответа в памяти; две версии API, запись в карту и прежняя история не проверены.'}
formatting=item('format',topic='migration',reversible=True); risk=item('loss',topic='migration',difficulty='complex',reversible=True,risk=True)
x=preview(0,[],[formatting,risk],delegated=True);assert [v['key'] for v in x['block']]==['loss']
out['cases']['Q41']={'result':'partial_pass','observed':{'visible_keys':[v['key'] for v in x['block']]},'limitation':'Проверка фильтра решений: выбор таблицы, авторство, фактическое разрешение и диалог не проверены.'}
out['cases']['Q01']={'result':'not_run','limitation':'Нужна новая сессия аналитика, диалог и оценка владельца; подмена правилами или самостоятельно выдуманным ответом недопустима.'}
out['cases']['Q17']={'result':'not_run','limitation':'Нужна реальная сессия интервьюера и оценка владельца; статическое чтение не является поведенческой проверкой.'}
out['cases']['Q21']={'result':'not_run','limitation':'Нужны диалог и фактическое решение владельца; его оценка не имитировалась.'}
p=Path('/private/tmp/spydell-qa-dialogue-probe-result.json');p.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n');print(json.dumps(out,ensure_ascii=False,indent=2))
