"""Inspect an archived CSV/delimited file and write its standalone HTML profile."""
from pathlib import Path
from html import escape
import re,sys
import pandas as pd

def profile(path, name, key, unit, period, shape):
    # Start from strings so identifier columns and examples retain source spelling.
    frame=pd.read_csv(path,sep="|" if path.suffix==".zip" else None,engine="python",dtype=str)
    rows=[]
    categories=[]
    for col,s in frame.items():
        example=s.dropna().iloc[0] if s.count() else ""
        codes=col in {"GEOID","GEOIDFQ","ANSICODE","USPS","RegionID","StateCodeFIPS","MunicipalCodeFIPS","fipsStateCode","fipsCountyCode","disasterNumber"}
        n=pd.to_numeric(s,errors="coerce")
        numeric=n.count()==s.count() and not codes and s.count()>0
        kind="text" if not numeric else ("whole number" if n.dropna().mod(1).eq(0).all() else "decimal")
        if col=="declarationDate":kind="date stored as text"
        rows.append([col,kind,example,int(s.isna().sum()),s.isna().mean(),*(n.agg(["min","median","mean","max"]).tolist() if numeric else [None]*4)])
        if not numeric and s.nunique()<60:
            categories.extend([[col,k,v] for k,v in s.value_counts().items()])
    stats=pd.DataFrame(rows,columns=['Column','Type','Example','Missing rows','Missing share','Minimum','Median','Mean','Maximum'])
    contents=f"<h1>{escape(name)}</h1><p>{len(frame):,} rows × {len(frame.columns)} columns. {escape(unit)}</p><p>Key fields: {escape(', '.join(key))}. Repeated key rows beyond the first: {frame.duplicated(key).sum():,}. Exact duplicate rows beyond the first: {frame.duplicated().sum():,}. Identifiers read as text.</p><p>{escape(period)}. Shape: {escape(shape)}.</p>"
    chart="".join(f'<div><label>{escape(c)} <meter min="0" max="1" value="{v}"></meter> {v:.1%}</label></div>' for c,v in zip(stats.Column,stats['Missing share']))
    contents+=stats.to_html(index=False,na_rep="")+pd.DataFrame(categories,columns=["Category column","Value","Rows"]).to_html(index=False)+"<h2>Missing values by column</h2>"+chart
    Path('output',name+'_profile.html').write_text('<!doctype html><meta charset="utf-8"><style>body{font:15px system-ui;margin:2rem;color:#183a34}table{border-collapse:collapse;margin:1rem 0}td,th{padding:.3rem;border:1px solid #ccd6d1}</style>'+contents)
    return frame
if __name__=='__main__':
    path=Path(sys.argv[1])
    profile(path,path.stem,sys.argv[2].split(','),sys.argv[3],sys.argv[4],sys.argv[5])
