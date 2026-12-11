from pathlib import Path
import requests, pandas as pd, hashlib, concurrent.futures,json
from datetime import datetime,timezone
root=json.load(open('scripts/sources.json'))['manifest.csv'].split('/snapshots/')[0]
Path('output').mkdir(exist_ok=True)
rows=[]
def fetch(item):
 path,url,expected=item
 r=requests.get(url,timeout=120);r.raise_for_status()
 h=hashlib.sha256(r.content).hexdigest()
 if expected: assert h==expected,path
 Path(path).write_bytes(r.content)
 return [str(path),url,datetime.now(timezone.utc).isoformat(),len(r.content),h]
jobs=[]
for day in ['2026-10-12','2026-10-19']:
 base=root+'/snapshots/'+day+'/'
 p=Path('data_raw')/day
 p.mkdir(parents=True,exist_ok=True)
 rows.append(fetch((p/'manifest.csv',base+'manifest.csv',None)))
 for row in pd.read_csv(p/'manifest.csv').itertuples():
  jobs.append((p/row.file,base+row.file,row.sha256))
 for name in ['arkansas_counties.csv','CHANGES.md']:
  if not any(j[0]==p/name for j in jobs):jobs.append((p/name,base+name,None))
for name in ['counties.csv','course_data.duckdb']:
 jobs.append((Path('data_raw/2026-10-12')/name,root+'/student/'+name,None))
with concurrent.futures.ThreadPoolExecutor(12) as ex: rows+=list(ex.map(fetch,jobs))
pd.DataFrame(rows,columns=['file','retrieval_url','retrieved_utc','bytes','sha256']).to_csv('output/retrieval_log.csv',index=False)
print(len(rows),'downloads')
