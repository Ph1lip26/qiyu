from pathlib import Path
import json,subprocess,hashlib,sqlite3
from vault import SUPPORT
def nearest(q,docs,trace,temporary=False):
 import numpy as np
 exe=Path(__file__).resolve().parents[1]/'MacOS/Embed'
 if not exe.exists():return []
 rows=[];unique={}
 for path,text in docs.items():
  for n,line in enumerate(text.splitlines(),1):
   if not line.strip():continue
   for start in range(0,len(line),180):
    fragment=line[start:start+200]
    key=hashlib.sha256(fragment.encode()).hexdigest()
    if key in unique:continue
    unique[key]=fragment;rows.append(dict(path=path,line=n,text=fragment))
    if len(rows)>=2048:break
   if len(rows)>=2048:break
  if len(rows)>=2048:break
 if not rows:return []
 def embed(items):
  out=subprocess.run([exe],input=json.dumps(items).encode(),stdout=-1,timeout=35,check=True)
  return json.loads(out.stdout)
 db=sqlite3.connect(':memory:' if temporary else SUPPORT/'sentence-v1.sqlite')
 try:
  db.execute('create table if not exists vectors(k text primary key,v blob)')
  vectors={};missing=[]
  for k in unique:
   hit=db.execute('select v from vectors where k=?',(k,)).fetchone()
   if hit:vectors[k]=np.frombuffer(hit[0],dtype='float32')
   else:missing.append(k)
  trace(f'本机句向量 · {len(rows)} 段，复用 {len(vectors)} 段'+('，已达上限' if len(rows)==2048 else ''))
  for i in range(0,len(missing),128):
   batch=missing[i:i+128]
   for k,v in zip(batch,embed([unique[k] for k in batch]),strict=True):
    if v:
     vectors[k]=np.asarray(v,dtype='float32')
     db.execute('insert or replace into vectors values(?,?)',(k,vectors[k].tobytes()))
  db.commit()
  query=np.asarray(embed([q])[0])
  scores=[]
  for j,k in enumerate(unique):
   if k not in vectors or query.size!=vectors[k].size:continue
   v=vectors[k];score=float(v@query/(np.linalg.norm(v)*np.linalg.norm(query)+1e-9))
   scores.append((score,j))
  return [rows[j] for score,j in sorted(scores,reverse=True)[:8] if score>0.1]
 finally:db.close()
