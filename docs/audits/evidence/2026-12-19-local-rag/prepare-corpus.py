import json,hashlib,sqlite3,time,re
from pathlib import Path
root=Path.home()/'AI-Workspace/Repositories/POCO'
p=root/'runtime/RUNTIME-LEARNED.md';raw=p.read_bytes();sha=hashlib.sha256(raw).hexdigest()
chunks=[];heading=''
for i,line in enumerate(raw.decode().splitlines(),1):
 if line.startswith('## '):heading=line[3:]
 if line.startswith('- '):
  chunks.append(dict(id=f'RK{i:02}',source='runtime/RUNTIME-LEARNED.md',source_sha256=sha,line=i,title=heading,text=line[2:]))
# Specific queries are authored against the source, not model outputs.
queries=[("How do we recover a navigation transition without replaying a possible external write?","adaptive_runtime.wait_transition"),
("Khi quan sát Accessibility thất bại vì khóa máy, cần kiểm tra cái gì?","accessibility observation failure"),
("How can a producer continue while one consumer is uploading?","run_independent_pipeline"),
("Làm sao đối chiếu số lượng tệp trùng tên và kích thước chính xác?","reconcile_inventory"),
("Which shared method searches ordered scrollable lists using semantic anchors?","OrderedPageSearch"),
("Tìm bằng chứng nghiệm thu mở Bluetooth trong Settings mà không đổi cài đặt.","opened Bluetooth settings")]
q=[dict(question=t,expected=[c['id'] for c in chunks if cue.casefold() in c['text'].casefold()]) for t,cue in queries]
assert all(x['expected'] for x in q)
out=dict(corpus_sha256=sha,documents=chunks,queries=q);dest=Path(__file__).parent
(dest/'corpus.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
c=sqlite3.connect(dest/'fts-research.sqlite3')
c.execute('create virtual table if not exists docs using fts5(id UNINDEXED,text,title,tokenize="unicode61 remove_diacritics 2")')
c.execute('delete from docs');c.executemany('insert into docs(id,text,title) values(?,?,?)',[(x['id'],x['text'],x['title']) for x in chunks]);c.commit()
res=[]
for i,x in enumerate(q):
 terms=re.findall(r'\w+',x['question'],re.UNICODE)
 # simple baseline, no translation; common words filtered but no embedding
 stop={'a','an','the','how','do','we','can','i','to','and','with','while','one','which','what','is','in','that','without','from','by','when','using'}
 terms=[t.casefold() for t in terms if len(t)>2 and t.casefold() not in stop]
 query=' OR '.join('"'+t+'"' for t in terms)
 ts=time.perf_counter_ns();rows=c.execute('select id, bm25(docs) from docs where docs match ? order by bm25(docs) limit 3',(query,)).fetchall();ms=(time.perf_counter_ns()-ts)/1e6
 res.append(dict(**x,query=query,hits=rows,top1=bool(rows and rows[0][0] in x['expected']),top3=any(r[0] in x['expected'] for r in rows),ms=ms))
(dest/'fts-receipt.json').write_text(json.dumps(dict(documents=len(chunks),corpus_sha256=sha,queries=res),ensure_ascii=False,indent=2))
print('Corpus',len(chunks),'chunks',sha,'FTS top1',sum(x['top1'] for x in res),'top3',sum(x['top3'] for x in res),'of',len(res))
for x in res:print(x['expected'],x['hits'],round(x['ms'],3))
print('ACC receipt metadata only; no user payload included')
