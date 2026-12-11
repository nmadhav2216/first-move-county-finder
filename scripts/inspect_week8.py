"""Run from fda1-housing after collecting the dated course archive."""
from pathlib import Path
from datetime import datetime
import re,subprocess,shutil
import pandas as pd
import duckdb
from profile_lab import profile

p=Path("data_raw/2026-10-12")
out=Path("output")
z=profile(p/'zillow_zori_county.csv','zillow',['RegionID'],'One county and its monthly rent history','January 2015 through August 2026','wide monthly')
f=profile(p/'fema_disaster_declarations.csv','fema',['disasterNumber','fipsStateCode','fipsCountyCode'],'A declaration linked to a designated area; a disaster can occur in multiple rows','Dates are irregular administrative events from '+pd.read_csv(p/'fema_disaster_declarations.csv').declarationDate.min()[:10]+' to '+pd.read_csv(p/'fema_disaster_declarations.csv').declarationDate.max()[:10],'long event records')
g=profile(p/'census_gazetteer_counties_2025.zip','gazetteer',['GEOID'],'One county or equivalent','2025 annual reference geography','cross-section')
assert len(g)==g.GEOID.nunique()==3222 and g.GEOID.str.fullmatch(r'\d{5}').all()
ar=g[g.USPS=='AR']
assert len(ar)==75 and ar.loc[ar.NAME=='Washington County','GEOID'].item()=='05143'
fred=pd.read_csv(p/'fred_mortgage30us.csv')
pmms=pd.read_excel(p/'freddie_pmms_weekly.xlsx',sheet_name='Full History',header=None)
pmms=pmms[pmms[0].apply(lambda x:isinstance(x,datetime))].sort_values(0)
date,rate=fred.iloc[-1]
assert pmms.iloc[-1,0].date().isoformat()==date and abs(float(pmms.iloc[-1,1])-rate)<1e-8
months=z.filter(regex=r'^\d{4}-').columns
assert list(months)==list(pd.date_range(months[0],months[-1],freq='ME').strftime('%Y-%m-%d'))
for name,frame,period,unit,caveat in [
 ('fema',f,f'{f.declarationDate.min()[:10]} to {f.declarationDate.max()[:10]}','one listed declaration-area record',f'{f.fipsCountyCode.eq("000").sum():,} statewide rows cannot match individual counties. Several counties can share a disaster number. State comparisons need exposure or a county denominator. Repeated records should be examined before counting events.'),
 ('zillow',z,f'{months[0]} to {months[-1]}','one county with multiple months',f'{z[months[0]].isna().sum():,} counties lack the earliest rent; {z[months[-1]].isna().sum():,} lack the latest. Coverage can change with time. The covered-county median is not a national household rent.'),
 ('gazetteer',g,'2025','one county or county equivalent',f'Arkansas has {len(ar)} county rows and {ar.ALAND_SQMI.astype(float).sum():,.1f} square miles of land. GEOID identifies geography for its vintage; split or renamed jurisdictions need review across vintages.')]:
    url=pd.read_csv(p/'manifest.csv')
    file={'fema':'fema_disaster_declarations.csv','zillow':'zillow_zori_county.csv','gazetteer':'census_gazetteer_counties_2025.zip'}[name]
    info=url[url.file==file].iloc[0]
    (out/f'memo_{name}.md').write_text(f'# {name.title()} data memo\n\n## Source and pull date\n\n{info.publisher}, {info.pulled_at}. Archived publisher extract. Original URL: {info.url}\n\n## Rows and unit of observation\n\n{len(frame):,} rows and {len(frame.columns)} columns; {unit}.\n\n## Period\n\n{period}.\n\n## Missing and duplicates\n\n{frame.isna().sum().sum():,} missing cells. {frame.duplicated().sum():,} exact repeated rows beyond the first. See the accompanying profile for column counts.\n\n## Caveats\n\n{caveat}\n')
sample=f.sample(20,random_state=43203).reset_index(drop=True)
zsample=z.sample(20,random_state=43203)[['RegionName','State',months[0],'2020-01-31',months[-1]]]
with pd.ExcelWriter(out/'spot_check.xlsx',engine='openpyxl') as writer:
    sample.assign(link='',matches_page='').to_excel(writer,'fema_sample',index=False)
    sheet=writer.sheets['fema_sample']
    for i,num in enumerate(sample.disasterNumber,2):
        cell=sheet.cell(i,8);cell.value=f'https://www.fema.gov/disaster/{num}';cell.hyperlink=cell.value;cell.style='Hyperlink'
    zsample.to_excel(writer,'zillow_sample',index=False);fred.to_excel(writer,'fred_full',index=False)
wiki=next(t for t in pd.read_html(p/'wikipedia_arkansas_counties.html') if 'FIPS code' in t.columns)
wiki['FIPS code']=wiki['FIPS code'].astype(str).str.zfill(3)
assert len(wiki)==75
wiki.to_csv(out/'arkansas_counties.csv',index=False)
text=subprocess.check_output(['pdftotext','-layout',str(p/'census_new_residential_sales.pdf'),'-'],text=True)
page=text.split('Table 1a - Seasonally adjusted',1)[1].split('Average RSE',1)[0]
records=[]
for line in page.splitlines():
    if re.fullmatch(r'20\d\d',line.strip()):year=int(line.strip())
    match=re.match(r'^(January|February|March|April|May|June|July|August|September|October|November|December)\b',line)
    if match:
        values=re.findall(r'(?<!\w)(?:\d+(?:\.\d+)?|X)(?!\w)',line[match.end():])
        assert len(values)==13
        records.append([datetime.strptime(f'{year} {match[1]}','%Y %B').strftime('%Y-%m'),*values])
sales=pd.DataFrame(records,columns=['month',*[f'{series}_{region}_thousands' for series in ['sold_saar','for_sale'] for region in ['us','northeast','midwest','south','west']],'months_supply','median_usd','average_usd'])
sales.to_csv(out/'new_home_sales_table_1a.csv',index=False)
assert sales.iloc[-1].sold_saar_us_thousands=='684' and sales.iloc[-1].for_sale_us_thousands=='483'
assert all(v in text.split('\f')[0] for v in ['684,000','483,000','393,700'])
db=duckdb.connect(str(p/'course_data.duckdb'),read_only=True)
tables=db.sql('show tables').df().name
query='SELECT state, count(*) AS counties, avg(years_to_buy) AS mean_years FROM counties GROUP BY state ORDER BY mean_years DESC LIMIT 5'
counts={t:db.sql(f'SELECT count(*) FROM "{t}"').fetchall()[0][0] for t in tables}
course=pd.read_csv(p/'counties.csv',dtype={'fips':str})
(out/'collection_checks.md').write_text(f'# Collection checks\n\nHistorical release date: October 12, 2026.\n\nFRED and Freddie Mac agree at {rate}% on {date}. {len(fred):,} FRED rows.\n\nSales release: 684,000 sold at a seasonally adjusted annual rate, 483,000 for sale, median price $393,700. Extracted {len(sales)} months in Table 1a. X denotes unpublished cells.\n\n{wiki[wiki.County.isin(["Benton County","Pulaski County","Washington County"])][["County","FIPS code","Population[3]"]].to_markdown(index=False,disable_numparse=True)}\n\nCourse database rows: {counts}.\n\n`{query}`\n\n{db.sql(query).df().to_markdown(index=False)}\n\nFirst three course FIPS values: {", ".join(course.fips.head(3))}. The starter table is distinct from the later national county table.\n\nRandom sample seed: 43203. Earliest Zillow month has {zsample[months[0]].isna().sum()} blanks out of 20 sampled counties. The matches_page cells are reserved for the student’s review.\n')
shutil.copyfile('data_raw/2026-10-19/CHANGES.md',out/'archive_changes.md')
