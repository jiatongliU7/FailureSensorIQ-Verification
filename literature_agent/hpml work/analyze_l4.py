import csv,json,statistics as st,collections as co,re
from pathlib import Path
base = Path(__file__).resolve().parent / 'metrics'
data={}
for p in sorted(base.glob('*_first')):
 s=list(json.loads((p/'summary.json').read_text()).values())
 rows=[json.loads(line) for f in sorted(p.glob('*.jsonl')) for line in f.open()]
 data[p.name]=rows
 print(p.name,len(rows),[round(i['wall_s'],1) for i in s], [i['errors'] for i in s],len(set(r['question_id'] for r in rows)),co.Counter((r['status'],r['verdict']) for r in rows))
 calls=[c['usage'] for r in rows for c in r['calls']]
 T=sum(i['wall_s'] for i in s)
 request_s=st.mean(c['seconds'] for r in rows for c in r['calls'])
 first_s=st.mean(c['ttft_s'] for c in calls)
 print('request_s, remaining_s, TTFT share',request_s,request_s-first_s,first_s/request_s)
 print('wall,avg,ok/h,hits,ttft,tpot,out,requests,p95',T,T/len(rows),sum(i['completed'] for i in s)*3600/T,sum(c['cache_hit_tokens'] for c in calls)/sum(c['input_tokens'] for c in calls),st.mean(c['ttft_s'] for c in calls),st.mean(c['tpot_s'] for c in calls),sum(c['output_tokens'] for c in calls),len(calls),sorted(r['seconds'] for r in rows)[227])
 gpu=list(csv.reader(p.with_suffix('.csv').open()))[1:]
 print('gpu',len(gpu),st.mean(float(r[3].split()[0]) for r in gpu),max(int(r[5].split()[0]) for r in gpu))
 print('hits by round',[round(i['cache_hit_rate'],3) for i in s])
issues=co.Counter()
for name,rows in data.items():
 assert [(r['question_id'],r['documents']) for r in rows]==[(r['question_id'],r['documents']) for r in next(iter(data.values()))]
 for line in (base/name/'errors.ndjson').read_text().splitlines():
  rep=json.loads(line)
  for e in rep['errors']:
   for d in e.get('details',[e['error']]):issues[d.split(' in document ')[0]]+=1
for layout in ('claim_first','document_first'):
 a,b=[data[x+'-'+layout] for x in ['off','on']]
 pairs=[(x,y) for x,y in zip(a,b) if x['status']==y['status']=='completed']
 print(layout,len(pairs),sum(x['verdict']!=y['verdict'] for x,y in pairs),sum(x['seconds']>y['seconds'] for x,y in zip(a,b)),1-sum(y['seconds'] for x,y in pairs)/sum(x['seconds'] for x,y in pairs))
print(issues.most_common(8))
from matplotlib import pyplot as plt
out=Path(__file__).resolve().parent
fig,axes=plt.subplots(1,3,figsize=(13,4.8))
fig.subplots_adjust(left=.065,right=.97,top=.69,bottom=.24,wspace=.35)
fig.text(.05,.88,'Prefix caching cuts first-token delay more than total verification time',fontsize=18,weight='bold',color='#132b45')
fig.text(.05,.795,'NVIDIA L4   /   Qwen2.5-7B-Instruct   /   80 pump claims × 3 passes per configuration',fontsize=11,color='#52647c')
for ax,title,metric in zip(axes,['First token · ms / request','Wall time · s / claim','Completed claims / hour'],range(3)):
 for i,(prefix,col) in enumerate([('off','#8194ad'),('on','#007c72')]):
  vals=[]
  for layout in ['claim_first','document_first']:
   name=prefix+'-'+layout
   rows=data[name]
   wall=sum(r['wall_s'] for r in json.loads((base/name/'summary.json').read_text()).values())
   vals.append([1000*st.mean(c['usage']['ttft_s'] for r in rows for c in r['calls']),wall/len(rows),3600*sum(r['status']=='completed' for r in rows)/wall][metric])
  bars=ax.bar([i*.36,1+i*.36],vals,width=.32,color=col,label='Cache '+prefix.upper())
  ax.bar_label(bars,fmt='%.0f' if metric==0 else '%.2f',padding=4,fontsize=10)
 ax.set_xticks([.18,1.18],['Claim first','Document first'])
 ax.set_title(title,loc='left',weight='bold',fontsize=12)
 ax.set_ylim(0,[1200,85,62][metric])
 ax.spines[:].set_visible(False)
 ax.grid(axis='y',alpha=.18)
 ax.set_axisbelow(True)
 ax.tick_params(length=0,pad=5)
axes[0].legend(loc='upper left',bbox_to_anchor=(-.14,-.24),ncol=2,frameon=False)
fig.text(.38,.059,'Completed includes inconclusive decisions. Startup excluded. Driver changed after the first group.',fontsize=9,color='#52647c')
for ext in ['pdf','png']:fig.savefig(out/('KV-cache-L4.'+ext),dpi=190)
