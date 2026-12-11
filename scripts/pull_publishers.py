"""Collect currently accessible publisher releases separately from historical lab inputs."""
from pathlib import Path
from datetime import datetime,timezone
import concurrent.futures, hashlib
import pandas as pd
import requests

raw=Path('data_raw')
manifest=pd.read_csv(raw/'2026-10-12/manifest.csv')
urls=dict(zip(manifest.file,manifest.url))
urls['fema_first_page.csv']='https://www.fema.gov/api/open/v2/DisasterDeclarationsSummaries?$format=csv'
folder=raw/datetime.now(timezone.utc).strftime('live-%Y%m%d-%H%M%S')
folder.mkdir(exist_ok=False)
def fetch(item):
    name,url=item
    try:
        r=requests.get(url,timeout=30)
        r.raise_for_status()
        if name.endswith('.csv') and ('<html' in r.text[:900].lower() or ',' not in r.text.splitlines()[0]):
            raise ValueError('Not a CSV response')
        if name.endswith(('.zip','.xlsx')) and not r.content.startswith(b'PK'):raise ValueError('Not a ZIP container')
        if name.endswith('.pdf') and not r.content.startswith(b'%PDF'):raise ValueError('Not a PDF')
        (folder/name).write_bytes(r.content)
        rows=len(pd.read_csv(folder/name)) if name.endswith('.csv') else None
        return [name,url,datetime.now(timezone.utc).isoformat(),len(r.content),hashlib.sha256(r.content).hexdigest(),rows,'downloaded']
    except Exception as e:
        return [name,url,datetime.now(timezone.utc).isoformat(),None,None,None,str(e)]
with concurrent.futures.ThreadPoolExecutor(8) as ex:
    log=list(ex.map(fetch,urls.items()))
log.append(fetch(('fred_repeat.csv',urls['fred_mortgage30us.csv'])))
pd.DataFrame(log,columns=['file','url','retrieved_utc','bytes','sha256','csv_rows','status']).to_csv(folder/'manifest.csv',index=False)
print(folder)
