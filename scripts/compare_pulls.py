"""Compare preserved historical releases with a timestamped present-day download."""
from pathlib import Path
import pandas as pd
import hashlib
from datetime import datetime
from collections import Counter
raw=Path('data_raw')
old=raw/'2026-10-12'
new=sorted(raw.glob('live-*'))[-1]
def hashfile(path):return hashlib.sha256(path.read_bytes()).hexdigest()
lines=['# Changes since the Week 8 snapshot',f'Historical inputs: {old.name}. New downloads: {new.name}.']
for file,key,date in [('fred_mortgage30us.csv','observation_date','observation_date'),('zillow_zori_county.csv','RegionID',None),('fema_disaster_declarations.csv',None,'declarationDate')]:
    a,b=[pd.read_csv(root/file,dtype=str) for root in [old,new]]
    dates=[x[date].max()[:10] if date else x.columns[-1] for x in (a,b)]
    lines.append(f'## {file}\n\n{len(a):,} → {len(b):,} rows. {len(a.columns)} → {len(b.columns)} columns. Latest observations: {dates[0]} → {dates[1]}.')
    if key:
        a=a.set_index(key);b=b.set_index(key)
        ix=a.index.intersection(b.index); cols=a.columns.intersection(b.columns)
        x=a.loc[ix,cols];y=b.loc[ix,cols]
        if key=='RegionID':
            cols=[c for c in cols if c[:4].isdigit()]
            x=x[cols].astype(float);y=y[cols].astype(float)
        changed=(x.ne(y)&~(x.isna()&y.isna())).sum().sum()
        lines.append(f'{len(b.index.difference(a.index))} keys added; {len(a.index.difference(b.index))} removed. Changed cells on shared keys and comparable columns: {changed:,}.')
    else:
        x,y=[Counter(map(tuple,v.fillna('').to_numpy())) for v in (a,b)]
        lines.append(f'Row multiset: {sum((y-x).values())} additions and {sum((x-y).values())} removals. A revised record can appear as one of each; no unique record ID in this extract permits cell-level attribution.')
fred=pd.read_csv(new/'fred_mortgage30us.csv'); rate=fred.iloc[-1]
fm=pd.read_excel(new/'freddie_pmms_weekly.xlsx',sheet_name='Full History',header=None)
fm=fm[fm[0].apply(lambda v:isinstance(v,datetime))].sort_values(0)
lines.append(f'## Independent mortgage check\n\nFRED: {rate.iloc[0]}, {rate.iloc[1]}%. Freddie Mac: {fm.iloc[-1,0].date()}, {fm.iloc[-1,1]}%. Repeat FRED download identical: {hashfile(new/"fred_mortgage30us.csv")==hashfile(new/"fred_repeat.csv")}.')
gaz=pd.read_csv(new/'census_gazetteer_counties_2025.zip',sep='|',dtype={'GEOID':str})
def validate_gazetteer(frame,expected):
    if len(frame)!=expected or frame.GEOID.nunique()!=expected or not frame.GEOID.str.fullmatch(r"[0-9]{5}").all():
        raise ValueError(f"Expected {expected:,} unique five-digit county codes; found {len(frame):,} rows and {frame.GEOID.nunique():,} distinct codes.")
validate_gazetteer(gaz,3222)
try:
    validate_gazetteer(gaz,3221)
except ValueError as exc:
    failed_test=str(exc)
else:
    raise AssertionError("Deliberately wrong expected count passed")
assert (pd.Timestamp(new.name.split('-')[1])-pd.Timestamp(rate.iloc[0])).days in range(15)
assert len(pd.read_csv(new/'fema_first_page.csv'))==1000
n=len(pd.read_csv(new/'fema_disaster_declarations.csv'));assert n>1000 and n%1000
lines.append(f'## Quality gates\n\nGazetteer passed 3,222 unique codes. Deliberate rejection test: {failed_test} The FRED date falls within 14 days of retrieval. Default FEMA request: 1,000 rows. All-records request with the 2015-onward filter: {n:,} rows.')
Path('output/changes.md').write_text('\n\n'.join(lines)+'\n')
