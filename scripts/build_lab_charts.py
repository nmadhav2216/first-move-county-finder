"""Create the three Week 12 exhibits and their supporting Week 11 summaries."""
from pathlib import Path
import json
import shutil

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import StrMethodFormatter
import numpy as np
import pandas as pd

root = Path(__file__).resolve().parents[1]
out = root / "output" / "charts"
published = root / "assets" / "lab_charts"
out.mkdir(parents=True, exist_ok=True)
published.mkdir(parents=True, exist_ok=True)
counties = pd.read_csv(root / "data_clean/county_table.csv", dtype={"GEOID": str})
rent = "rent_2026_09"
income = "Median_Household_Income_2022"
rate = "Unemployment_rate_2023"
labor = "Civilian_labor_force_2023"
states = counties.groupby("USPS").agg(counties=("GEOID","size"), rents=(rent,"count"),
    median_rent=(rent,"median"), median_income=(income,"median"), mean_unemployment=(rate,"mean"))
valid = counties.dropna(subset=[rate,labor])
weighted = (valid[rate]*valid[labor]).groupby(valid.USPS).sum() / valid.groupby("USPS")[labor].sum()
states["labor_force_weighted_unemployment"] = weighted
states = states.sort_values("median_rent", ascending=False)
states.to_csv(out.parent / "by_state.csv")
assert len(states)==52 and states.counties.sum()==3222
assert states.at["AR","rents"]==18 and round(states.at["AR","mean_unemployment"],2)==3.81
assert round(states.at["AR","labor_force_weighted_unemployment"],2)==3.25

area_type = counties["Metropolitan/Micropolitan Statistical Area"].fillna("Outside any area")
areas = counties.groupby(area_type).agg(counties=("GEOID","size"), population=("POPESTIMATE2024","sum"),
    median_income=(income,"median"), rents=(rent,"count"), median_rent=(rent,"median"), median_unemployment=(rate,"median"))
areas["population_share_pct"] = 100*areas.population/areas.population.sum()
shares = counties.dropna(subset=["rent_share"]).sort_values(["rent_share","GEOID"], ascending=[False,True]).copy()
shares["rent_share_rank"] = shares.rent_share.rank(method="min",ascending=False).astype(int)
screen = counties[counties[income].ge(60000) & counties[rent].le(1400) & counties[rate].round(8).le(4) & counties.DOMESTICMIG2024.gt(0)].sort_values("rent_share")
assert [len(t) for t in (states,areas,shares,screen)]==[52,3,1358,149]
screen.to_csv(out.parent/"screen.csv",index=False)
with pd.ExcelWriter(out.parent/"summaries.xlsx",engine="openpyxl") as book:
    states.to_excel(book,sheet_name="by_state")
    areas.to_excel(book,sheet_name="by_area")
    shares.to_excel(book,sheet_name="rent_share",index=False)
    screen.to_excel(book,sheet_name="screen",index=False)
shutil.copyfile(out.parent/"summaries.xlsx",published/"summaries.xlsx")

plt.rcParams.update({"figure.facecolor":"#fbfaf5","axes.facecolor":"#fbfaf5","axes.spines.top":False,"axes.spines.right":False,"font.size":11})
captions = {}
def save(name, fig, data, caption):
    fig.tight_layout()
    fig.savefig(out / (name+".png"), dpi=150)
    plt.close(fig)
    data.to_csv(out / (name+".csv"), index=False)
    shutil.copyfile(out / (name+".png"), published / (name+".png"))
    captions[name]=caption

covered = states.dropna(subset=["median_rent"])
ends = pd.concat([covered.head(10),covered.tail(10)]).copy()
assert len(ends)==20 and len(covered)==50
fig,ax=plt.subplots(figsize=(8,6.3))
bars=ax.barh(ends.index,ends.median_rent,color=["#ad512d" if s=="AR" else "#17675f" for s in ends.index])
ax.bar_label(bars,labels=[f"n={n}" for n in ends.rents],padding=4,fontsize=9)
ax.invert_yaxis()
ax.set(xlim=(0,ends.median_rent.max()*1.18),xlabel="Median county rent (USD/month)",ylabel="State or district")
save("state_rent",fig,ends.reset_index(),f"September 2026 Zillow ZORI. The 10 highest and 10 lowest medians among {len(covered)} states or districts with reported rent are shown. Each county counts once; n is the number with reported rent. Hawaii’s median of ${covered.at['HI','median_rent']:,.0f} uses {covered.at['HI','rents']} counties.")

values=counties[income].dropna()
edges=np.arange(25000,values.max()+5000,5000)
counts,_=np.histogram(values,bins=edges)
assert counts.sum()==len(values)==3143 and values.median()==60833 and counts.max()==480 and edges[counts.argmax()]==55000
fig,ax=plt.subplots(figsize=(8,3.6))
ax.bar(edges[:-1],counts,width=5000,align="edge",color="#17675f",edgecolor="#fbfaf5")
ax.axvline(values.median(),color="#a64928",label=f"Median USD {values.median():,.0f}",linestyle="--",linewidth=2)
ax.legend();ax.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
ax.set(xlabel="County median household income (USD/year)",ylabel="Counties",ylim=(0,None))
save("income",fig,pd.DataFrame({"lower_usd":edges[:-1],"upper_usd":edges[1:],"counties":counts}),f"USDA ERS, 2022 household income. Of {len(counties):,} county areas, {len(values):,} report income and {len(counties)-len(values)} are missing. The tallest USD 5,000 interval is 55,000 to under 60,000, with {counts.max()} counties.")

z=pd.read_csv(root/"data_raw/zillow_zori_county.csv",dtype={"StateCodeFIPS":str,"MunicipalCodeFIPS":str})
z.index=z.StateCodeFIPS.str.zfill(2)+z.MunicipalCodeFIPS.str.zfill(3)
series=z.loc[["05007","05143"],z.columns.str.fullmatch(r"\d{4}-\d{2}-\d{2}")].T
series.index=pd.to_datetime(series.index);series.index.name="month"
series.columns=["Benton County","Washington County"]
assert series.count().tolist()==[141,141] and series.iloc[-1].round().tolist()==[1607,1532]
fig,ax=plt.subplots(figsize=(8,3.6))
for name,color in zip(series,["#17675f","#a64928"]):
    ax.plot(series.index,series[name],label=name,color=color,linewidth=2.5)
ax.legend();ax.set(xlabel="Month",ylabel="Typical rent (USD/month)")
change=100*(series.iloc[-1]/series.iloc[0]-1)
save("rent_over_time",fig,series.reset_index(),f"Zillow ZORI, January 2015 through September 2026. Both Arkansas counties report all 141 months. Typical rent rose {change.iloc[0]:.1f}% in Benton County and {change.iloc[1]:.1f}% in Washington County over this period.")
(published/"captions.json").write_text(json.dumps(captions,indent=2))
