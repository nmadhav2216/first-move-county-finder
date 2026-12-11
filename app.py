from pathlib import Path
import json
from base64 import b64encode
from html import escape
import pandas as pd
import streamlit as st
from model import FACTORS, score

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="First Move · County finder", page_icon="🧭", layout="wide")
st.html("<style>" + (ROOT/"assets/atlas.css").read_text() + "</style>")
@st.cache_data
def load():
    data = pd.read_csv(ROOT/"data/counties.csv",dtype={"GEOID":str})
    data["County"] = data.NAME+", "+data.USPS+" ("+data.GEOID+")"
    return data
data = load()
coverage_image = b64encode((ROOT/"assets/rent-coverage.png").read_bytes()).decode("ascii")
st.html(f'''<section class="fm-atlas">
<div><span class="fm-label">County finder for finance graduates</span><h1>First Move</h1>
<p>Where should your first paycheck take you? Compare counties by rent, local earnings, unemployment and home-price growth.</p></div>
<figure><img src="data:image/png;base64,{coverage_image}" alt="County reference points in the contiguous United States. Orange dots have a September 2026 Zillow rent estimate."/>
<figcaption><span class="fm-key"></span>Reported rent · September 2026 · Contiguous U.S.</figcaption></figure></section>''')
if "priorities" not in st.session_state:
    st.session_state.priorities = [5,3,2,2]
with st.sidebar.form("priority_form"):
    st.header("Your priorities")
    st.caption("0 ignores a factor. 5 makes it a top priority.")
    choices = [st.slider(title,0,5,value) for title,value in zip(["Lower rent","Lower unemployment","Higher household income","Slower home-price growth"],st.session_state.priorities)]
    if st.form_submit_button("Update my ranking",type="primary"):
        if sum(choices):
            st.session_state.priorities = choices
        else:
            st.error("Choose at least one priority above zero. Your previous ranking is still displayed.")
ranked, weights = score(data,st.session_state.priorities)
ranked.insert(0,"National rank",range(1,len(ranked)+1))
names = {k:v[0] for k,v in FACTORS.items()}
ranking, compare, budget, stress, method, explorer = st.tabs(["County ranking","Compare two counties","Paycheck planner","Priority stress test","How this works","County explorer"])
with ranking:
    st.header("Your county ranking")
    st.caption("Applied weights · "+"   /   ".join(f"{label.replace(chr(36), 'USD')} {weights[key]:.1%}" for key,label in names.items()))
    state = st.selectbox("Show counties in",["All states",*sorted(ranked.USPS.unique())])
    subset = ranked if state=="All states" else ranked[ranked.USPS==state]
    lead = subset.iloc[0]
    contributions = {name: lead[f"{name} · points"] for key,name in names.items() if weights[key] > 0}
    driver = max(contributions, key=contributions.get)
    st.html(f'''<section class="fm-match"><small>Best match in this view</small>
    <strong>{escape(lead.NAME)}, {escape(lead.USPS)}</strong>
    <p>{escape(driver)} contributes {contributions[driver]:.1f} of its {lead["Fit (0–100)"]:.1f} fit points.</p></section>''')
    a,b,c = st.columns(3)
    a.metric("Eligible nationwide",f"{len(ranked):,}")
    b.metric("Counties in this view",f"{len(subset):,}")
    c.metric("Highest fit in this view",f"{subset.iloc[0]['Fit (0–100)']:.1f} / 100")
    top = subset.head(25).rename(columns=names)
    cols = ["National rank","County","Fit (0–100)",*names.values()]
    st.dataframe(top[cols].round(2),hide_index=True,width="stretch")
    st.download_button("Download all results in this view",subset.rename(columns=names)[cols].to_csv(index=False),"first-move-ranking.csv","text/csv")
    st.subheader("What drives the leading scores?")
    st.caption("Each bar adds the weighted points for one county. A longer segment means that factor contributed more.")
    point_cols = [c for c in subset if c.endswith(" · points")]
    leaders = subset.head(7)
    chart_data = leaders[["County",*point_cols]].melt(id_vars="County",var_name="Factor",value_name="Points")
    st.vega_lite_chart(chart_data,{
        "mark":"bar",
        "encoding":{
            "y":{"field":"County","type":"nominal","sort":leaders.County.tolist()},
            "x":{"field":"Points","type":"quantitative","stack":"zero","title":"Contribution to fit (points out of 100)","scale":{"domain":[0,100]}},
            "color":{"field":"Factor","type":"nominal"},
            "tooltip":[{"field":"County"},{"field":"Factor"},{"field":"Points","format":".2f"}]
        }
    },width="stretch")
    source_dates = ", ".join(f"{FACTORS[k][2]} ({FACTORS[k][3]})" for k in FACTORS if weights[k]>0)
    st.caption(f"Top {len(leaders)} of {len(subset):,} eligible counties in this view. Sources: {source_dates}.")
with compare:
    st.header("Two places, side by side")
    options = sorted(data.County)
    a,b = st.columns(2)
    first = a.selectbox("First county",options,index=options.index(data.loc[data.GEOID=="05007","County"].item()))
    other = [x for x in options if x!=first]
    second = b.selectbox("Second county",other,index=other.index(data.loc[data.GEOID=="48085","County"].item()) if first!=data.loc[data.GEOID=="48085","County"].item() else 0)
    pair = data.set_index("County").loc[[first,second]]
    metrics = pair[list(FACTORS)].rename(columns=names).T
    matches = ranked.set_index("County").reindex(pair.index)
    metrics.loc["Fit (0–100)"] = matches["Fit (0–100)"]
    metrics.loc["National rank"] = matches["National rank"]
    st.dataframe(metrics.style.format("{:,.2f}",na_rep="Unavailable"),width="stretch")
    st.caption("A county without a required factor has no fit score. Turn that factor off to broaden coverage.")
    st.subheader("What explains the difference in fit?")
    if matches["Fit (0–100)"].notna().all():
        contributions = matches[point_cols].T
        contributions.index = contributions.index.str.removesuffix(" · points")
        contributions.index.name = "Factor"
        lead = contributions[first] - contributions[second]
        driver = lead.abs().idxmax()
        if abs(lead[driver]) > 0.005:
            favored = first if lead[driver] > 0 else second
            st.write(f"{driver} creates the largest gap. It gives {favored} an advantage of {abs(lead[driver]):.2f} fit points under your current priorities.")
        else:
            st.write("The counties receive the same weighted points on every active factor to two decimal places.")
        st.dataframe(contributions.style.format("{:.2f}"), width="stretch")
        st.caption("Each column adds up to the county’s fit score before rounding. Only active factors appear.")
    else:
        for county, values in pair.iterrows():
            missing = [names[key] for key in FACTORS if weights[key] > 0 and pd.isna(values[key])]
            if missing:
                st.write(f"{county} has no published value for " + ", ".join(missing) + ".")
    st.subheader("Where the two counties are")
    st.map(pair.rename(columns={"INTPTLAT":"latitude","INTPTLONG":"longitude"})[["latitude","longitude"]])
with budget:
    st.header("Which offer leaves more after rent?")
    st.write("Enter two annual salaries to compare offers in different counties. The starting salaries are editable examples.")
    rent_by_county = data.dropna(subset=["rent_2026_09"]).set_index("County").rent_2026_09.sort_index()
    options = rent_by_county.index.tolist()
    inputs = []
    for panel, label, code, default_salary in zip(st.columns(2), ["A","B"], ["05007","48085"], [65000,70000]):
        with panel:
            default_county = data.loc[data.GEOID.eq(code),"County"].item()
            place = st.selectbox(f"Offer {label} · county", options, index=options.index(default_county))
            salary = st.number_input(f"Offer {label} · annual gross salary ($)",min_value=1000,value=default_salary,step=1000)
            rent = rent_by_county.at[place]
            amount = salary/12-rent
            st.metric(f"Offer {label} · gross monthly pay after rent", f"${amount:,.0f}")
            st.caption(f"Typical rent is {rent:,.0f} USD/month, or {1200*rent/salary:.1f}% of gross pay.")
            inputs.append((salary,rent,amount))
    salary_a, rent_a, left_a = inputs[0]
    salary_b, rent_b, left_b = inputs[1]
    gap = left_b-left_a
    st.subheader("The trade-off")
    if round(gap*100) == 0:
        st.write("The offers leave the same monthly amount after rent to the nearest cent.")
    else:
        winner = "B" if gap > 0 else "A"
        st.write(f"Offer {winner} leaves {abs(gap):,.2f} USD more per month after rent ({12*abs(gap):,.2f} USD per year).")
    break_even = salary_a + 12*(rent_b-rent_a)
    if break_even > 0:
        st.write(f"To match Offer A after rent, Offer B would need an annual gross salary of {break_even:,.2f} USD.")
    else:
        st.write("The rent savings alone in county B cover Offer A’s entire salary. Any positive salary in B leaves more after rent.")
    st.caption("Annual gross salary ÷ 12 − typical monthly rent. Rent comes from Zillow’s September 2026 county index. Taxes, benefits, utilities, moving expenses and other costs are excluded.")
@st.cache_data(max_entries=32)
def stress_test(priorities):
    counties = load()
    baseline, _ = score(counties, priorities)
    leader = baseline.iloc[0]
    rows = []
    for index, (key, value) in enumerate(zip(FACTORS, priorities)):
        for new_value in [value - 1, value + 1]:
            trial = list(priorities)
            trial[index] = new_value
            if not 0 <= new_value <= 5 or sum(trial) == 0:
                continue
            result, _ = score(counties, trial)
            positions = result.GEOID.eq(leader.GEOID).to_numpy().nonzero()[0]
            rows.append({
                "Changed priority": FACTORS[key][0],
                "Slider change": f"{value} → {new_value}",
                "Eligible counties": len(result),
                "Winning county": result.iloc[0].County,
                "Original winner’s rank": int(positions[0])+1 if len(positions) else None,
            })
    return pd.DataFrame(rows)

with stress:
    st.header("Would you still pick the same county?")
    st.write("We move one of your applied sliders one point at a time and rerun the national ranking. All other priorities stay fixed.")
    trials = stress_test(tuple(st.session_state.priorities))
    leader = ranked.iloc[0].County
    retained = trials["Winning county"].eq(leader).sum()
    st.subheader(f"{leader} stays first in {retained} of {len(trials)} changes.")
    st.dataframe(trials, hide_index=True, width="stretch", column_config={
        "Original winner’s rank": st.column_config.NumberColumn(format="%d")
    })
    st.caption("Every valid one-point change counts once. Moving a slider to or from zero can change which counties qualify. A blank rank means the original winner lacks a newly required value. This tests nearby preferences only.")
with method:
    st.header("How this works")
    st.write("We rebuilt the Week 8 housing project using the October 12 course snapshot of the 2025 Census Gazetteer. The Week 10 joins and Week 11 measures form our base county table. We then join FHFA home-price change by five-digit county code. Each ranking includes only counties with a reported value for every factor you weighted above zero.")
    st.dataframe(pd.DataFrame([(v[0],v[1],v[2],v[3],int(data[k].count())) for k,v in FACTORS.items()],columns=["Factor","Preferred direction","Publisher / series","Observation period","Counties with value"]),hide_index=True,width="stretch")
    st.write(f"Your settings include {len(ranked):,} of {len(data):,} counties and county equivalents. {len(data)-len(ranked):,} lack at least one active factor. Zillow covers larger counties disproportionately. Geography changes, including Connecticut planning regions, can prevent matches across vintages.")
    st.write("Each slider is divided by the sum of all sliders. For each active factor we order eligible counties from least to most desirable, averaging ranks for ties after rounding inputs to eight decimal places. Points equal 100 × (rank − 1) / (eligible counties − 1). A lone eligible county receives 50. We multiply points by each weight and add. Equal fit scores are ordered by county code. State filters preserve national ranks.")
    st.write("Income measures households, not entry-level finance salaries. Unemployment covers the whole labor force. Zillow estimates typical market rents. Slower home-price growth is favored for a prospective buyer concerned about prices rising before purchase. FHFA’s developmental index uses sales and appraisals for mortgages purchased or guaranteed by Fannie Mae or Freddie Mac. A falling index can also signal weaker demand. The periods differ and none of the measures forecasts future outcomes.")
    st.subheader("Sources and join checks")
    st.markdown("[Course data archive](https://github.com/canpacheco/fda-data) · [Zillow Research](https://www.zillow.com/research/data/) · [USDA ERS County-Level Data](https://www.ers.usda.gov/data-products/county-level-data-sets) · [FHFA annual county indexes](https://www.fhfa.gov/data/hpi/datasets)")
    st.write("The underlying table also retains Census 2024 population and migration, 2023 metro delineations and FEMA declarations in the October 26, 2026 course snapshot. Locations on the comparison map use the 2025 Gazetteer’s internal reference points.")
    st.dataframe(pd.read_csv(ROOT/"data/join_audit.csv").rename(columns={"source":"Source","source_rows":"Source keys","matched":"Matched county keys","counties_with_value":"Nonblank matches","field":"Checked field","unmatched_source_keys":"Unmatched source keys","Benton":"Benton County, AR (05007)"}),hide_index=True,width="stretch")

    st.subheader("What the lab data show")
    charts = ROOT/"assets/lab_charts"
    captions = json.loads((charts/"captions.json").read_text())
    for exhibit,title in [("state_rent","Where are county rents highest and lowest?"),("income","How are county household incomes distributed?"),("rent_over_time","How did rent change in Northwest Arkansas?")]:
        with st.expander(title):
            st.image(str(charts/(exhibit+".png")),width="stretch")
            st.caption(captions[exhibit])
    st.download_button("Download Week 11 summaries (Excel)",(charts/"summaries.xlsx").read_bytes(),"summaries.xlsx")

with explorer:
    st.header("What's within reach?")
    st.write("Explore how rent and local household income vary among counties that qualify for your ranking. Move the rent ceiling to narrow the field.")
    rent_col = "rent_2026_09"
    income_col = "Median_Household_Income_2022"
    observed = ranked.dropna(subset=[rent_col,income_col])
    ceiling = st.slider("Monthly rent ceiling (USD)", 500, int(observed[rent_col].max()//100+1)*100, 2000, step=100)
    shown = observed.loc[observed[rent_col].le(ceiling)].copy()
    st.caption(f"{len(shown):,} of {len(observed):,} eligible counties with both measures fall within this ceiling. National ranks still use your original priorities.")
    if shown.empty:
        st.info("Raise the rent ceiling to see counties in this view.")
    else:
        selected_name = st.selectbox("Spotlight a county",shown.County.tolist())
        chosen = shown.loc[shown.County.eq(selected_name)].iloc[0]
        shown["Spotlight"] = shown.County.eq(selected_name)
        st.html(f'''<section class="fm-ticket"><div><small>County spotlight</small><strong>{escape(chosen.NAME)}, {escape(chosen.USPS)}</strong></div>
        <div><small>National rank</small><b>#{int(chosen["National rank"]):,}</b></div>
        <div><small>Fit score</small><b>{chosen["Fit (0–100)"]:.1f} / 100</b></div></section>''')
        chart = shown.rename(columns={rent_col:"Monthly rent",income_col:"Annual household income","Fit (0–100)":"Fit score"})
        axes = {
            "x":{"field":"Monthly rent","type":"quantitative","title":"Typical rent (USD/month)","scale":{"zero":False}},
            "y":{"field":"Annual household income","type":"quantitative","title":"Median household income (USD/year)","scale":{"zero":False}},
            "tooltip":[{"field":"County"},{"field":"Monthly rent","format":"$,.0f"},{"field":"Annual household income","format":"$,.0f"},{"field":"National rank","format":",d"},{"field":"Fit score","format":".1f"}]
        }
        st.vega_lite_chart(chart,{"height":335,"encoding":axes,"layer":[
            {"mark":{"type":"circle","opacity":0.64,"size":52},"encoding":{"color":{"field":"Fit score","type":"quantitative","scale":{"domain":[0,100],"range":["#c6d6e0","#4277aa","#542181"]}}}},
            {"transform":[{"filter":"datum.Spotlight"}],"mark":{"type":"point","shape":"diamond","size":260,"filled":True,"color":"#ffbd54","stroke":"#282451","strokeWidth":2}}
        ]},width="stretch")
        st.caption("The gold diamond marks your selection. Hover over a point for its values. Higher and farther left means higher household income and lower rent. Sources: Zillow, September 2026; USDA ERS, 2022 household income. Household income is not a starting salary.")
