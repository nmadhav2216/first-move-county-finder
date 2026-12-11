"""Exercise the public entry point and recalculate a leading score independently."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from streamlit.testing.v1 import AppTest
from model import score, FACTORS
import pandas as pd

d=pd.read_csv(ROOT/"data/counties.csv",dtype={"GEOID":str})
r,w=score(d,[5,3,2,2])
assert r.GEOID.is_unique and r["Fit (0–100)"].between(0,100).all()
best=r.iloc[0]
independent=0
for key,weight in w.items():
    values=r[key].round(8)
    v=round(best[key],8)
    worse=(values>v) if FACTORS[key][1]=="lower" else (values<v)
    independent+=100*weight*(worse.sum()+((values==v).sum()-1)/2)/(len(r)-1)
assert abs(independent-best["Fit (0–100)"])<1e-9
for i,key in enumerate(FACTORS):
    single,_=score(d,[int(j==i) for j in range(4)])
    assert len(single)==d[key].count()
    assert single.iloc[0][key]==(d[key].min() if FACTORS[key][1]=="lower" else d[key].max())
app=AppTest.from_file(str(ROOT/"app.py"),default_timeout=30).run()
assert not app.exception, app.exception
assert len(app.tabs)==6
trials = next(t.value for t in app.dataframe if "Slider change" in t.value.columns)
assert len(trials)==7
for i,(key,vals) in enumerate(FACTORS.items()):
    for _,row in trials[trials["Changed priority"]==vals[0]].iterrows():
        priorities = [5,3,2,2]
        priorities[i] = int(row["Slider change"][-1])
        expected,_ = score(d,priorities)
        assert row["Winning county"].endswith("("+expected.iloc[0].GEOID+")")
        assert row["Original winner’s rank"] == list(expected.GEOID).index(best.GEOID)+1
print(trials[["Changed priority","Slider change","Winning county","Original winner’s rank"]].to_string(index=False))
for slider in app.sidebar.slider:slider.set_value(0)
app.button[0].click().run()
assert app.error and not app.exception
app.sidebar.slider[1].set_value(5)
app.button[0].click().run()
app.selectbox[0].select("AR").run()
assert not app.exception and app.metric[1].value=="75"
app.selectbox[1].select(app.selectbox[1].options[0]).run()
app.selectbox[2].select(app.selectbox[2].options[1]).run()
app.selectbox[3].select(app.selectbox[3].options[0]).run()
app.number_input[0].set_value(72000).run()
app.selectbox[4].select(app.selectbox[3].value).run()
app.number_input[1].set_value(84000).run()
assert not app.exception
assert any("Offer B leaves 1,000.00 USD more per month" in item.value for item in app.markdown)
assert any("72,000.00 USD" in item.value and "match Offer A" in item.value for item in app.markdown)
app.number_input[1].set_value(72000).run()
assert any("same monthly amount" in item.value for item in app.markdown)
app.number_input[1].set_value(60000).run()
assert any("Offer A leaves 1,000.00 USD more" in item.value for item in app.markdown)
print(f"{len(r)} eligible under defaults. Independent score, single factors, zero weights, state filter, comparison and budget passed.")

app.tabs[-1].slider[0].set_value(500).run()
assert not app.exception and any("Raise the rent ceiling" in i.value for i in app.info)
app.tabs[-1].slider[0].set_value(2000).run()
app.selectbox[-1].select(app.selectbox[-1].options[-1]).run()
assert not app.exception
