"""Rebuild the county table from the exact course inputs and the FHFA annual workbook."""
from pathlib import Path
from urllib.request import urlopen
import hashlib
import json
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
raw = ROOT / "data_raw"
raw.mkdir(exist_ok=True)
out = ROOT / "data"
out.mkdir(exist_ok=True)
sources = json.loads(Path(__file__).with_name("sources.json").read_text())
checksums = {}
for filename, url in sources.items():
    target = raw / filename
    if not target.exists():
        with urlopen(url, timeout=90) as response:
            target.write_bytes(response.read())
    checksums[filename] = hashlib.sha256(target.read_bytes()).hexdigest()
expected = out / "source_hashes.json"
if expected.exists() and checksums != json.loads(expected.read_text()):
    raise ValueError("Source bytes differ from the verified release. Inspect the changed source before rebuilding.")
for row in pd.read_csv(raw / "manifest.csv").itertuples():
    if row.file in checksums:
        assert checksums[row.file] == row.sha256, row.file

def county_key(frame, state, county):
    return frame[state].str.zfill(2) + frame[county].str.zfill(3)

table = pd.read_csv(raw / "census_gazetteer_counties_2025.zip", sep="|", dtype={"GEOID": str})
table = table[["GEOID", "USPS", "NAME", "INTPTLAT", "INTPTLONG"]]
assert len(table) == table.GEOID.nunique() == 3222
audit = []
def join(label, frame, columns, field):
    global table
    assert frame.GEOID.str.fullmatch(r"[0-9]{5}").all()
    before = table.GEOID
    table = table.merge(frame[["GEOID", *columns]], how="left", validate="one_to_one")
    assert len(table) == len(before)
    audit.append(dict(source=label, source_rows=len(frame), matched=int(before.isin(frame.GEOID).sum()),
                      counties_with_value=int(table[field].count()), field=field,
                      unmatched_source_keys=int((~frame.GEOID.isin(before)).sum()),
                      Benton=str(table.loc[table.GEOID.eq("05007"),field].iloc[0])))
pop = pd.read_csv(raw / "census_popest_counties_2024.csv",encoding="latin1",dtype={"STATE":str,"COUNTY":str,"SUMLEV":str})
pop["GEOID"] = county_key(pop,"STATE","COUNTY")
join("Census population",pop[pop.SUMLEV=="050"],"POPESTIMATE2024 NPOPCHG2024 BIRTHS2024 DEATHS2024 DOMESTICMIG2024 INTERNATIONALMIG2024".split(),"POPESTIMATE2024")
ers = pd.read_excel(raw / "ers_unemployment_income_2023.xlsx",header=4,dtype={"FIPS_Code":str}).rename(columns={"FIPS_Code":"GEOID"})
ers.GEOID = ers.GEOID.str.zfill(5)
join("USDA ERS",ers[ers.GEOID.str.fullmatch(r"\d{5}",na=False) & ~ers.GEOID.str.endswith("000",na=False)],["Metro_2023","Civilian_labor_force_2023","Unemployment_rate_2023","Median_Household_Income_2022"],"Unemployment_rate_2023")
z = pd.read_csv(raw / "zillow_zori_county.csv",dtype={"StateCodeFIPS":str,"MunicipalCodeFIPS":str})
z["GEOID"] = county_key(z,"StateCodeFIPS","MunicipalCodeFIPS")
join("Zillow",z.rename(columns={"2026-09-30":"rent_2026_09"}),["RegionName","rent_2026_09"],"rent_2026_09")
f = pd.read_csv(raw / "fema_disaster_declarations.csv",dtype={"fipsStateCode":str,"fipsCountyCode":str})
f["GEOID"] = county_key(f,"fipsStateCode","fipsCountyCode")
decl = f[f.fipsCountyCode!="000"].groupby("GEOID").agg(declaration_rows=("disasterNumber","size"),distinct_disasters=("disasterNumber","nunique"),latest_declaration=("declarationDate","max")).reset_index()
join("FEMA",decl,decl.columns[1:].tolist(),"distinct_disasters")
for col in ["declaration_rows","distinct_disasters"]:
    table[col] = table[col].fillna(0).astype(int)
m = pd.read_excel(raw / "census_cbsa_delineation_2023.xlsx",header=2,dtype=str)
m["GEOID"] = county_key(m,"FIPS State Code","FIPS County Code")
join("Census statistical areas",m[m.GEOID.str.fullmatch(r"\d{5}",na=False)],["CBSA Title","Metropolitan/Micropolitan Statistical Area","Central/Outlying County"],"CBSA Title")
states = pop[pop.SUMLEV=="040"].set_index("STATE").POPESTIMATE2024
table["state_population"] = table.GEOID.str[:2].map(states)
audit.append(dict(source="Census state totals (state key)", source_rows=len(states), matched=int(table.state_population.count()),
                  counties_with_value=int(table.state_population.count()), field="state_population",
                  unmatched_source_keys=len(set(states.index)-set(table.GEOID.str[:2])), Benton=str(int(states.loc["05"]))))
table["county_share_of_state"] = 100*table.POPESTIMATE2024/table.state_population
table["rent_share"] = 1200*table.rent_2026_09/table.Median_Household_Income_2022
table["mig_per_1000"] = 1000*table.DOMESTICMIG2024/table.POPESTIMATE2024
# Persist the lab table before the capstone-only housing-price join.
clean = ROOT / "data_clean"
clean.mkdir(exist_ok=True)
table.to_csv(clean / "county_table.csv",index=False)
table = pd.read_csv(clean / "county_table.csv", dtype={"GEOID":str}, float_precision="round_trip")
h = pd.read_excel(raw / "hpi.xlsx",header=5,dtype={"FIPS code":str},na_values=["."])
h = h[h.Year.eq(2025)].rename(columns={"FIPS code":"GEOID","Annual Change (%)":"price_growth"})
h.GEOID = h.GEOID.str.zfill(5)
join("FHFA annual HPI",h,["price_growth"],"price_growth")
b = table.set_index("GEOID").loc["05007"]
assert (b.POPESTIMATE2024,b.DOMESTICMIG2024,round(b.Unemployment_rate_2023,1),b.Median_Household_Income_2022,round(b.rent_2026_09),b.distinct_disasters)==(321566,5720,2.4,86374,1607,8)
assert table.POPESTIMATE2024.sum()==states.sum()==340110988
assert table.rent_2026_09.count()==1358 and table.state_population.count()==3144
assert b["CBSA Title"]=="Fayetteville-Springdale-Rogers, AR"
assert abs(b.price_growth - 4.69) < 0.000001
w = table.set_index("GEOID").loc["05143"]
assert (round(w.rent_2026_09),w.POPESTIMATE2024,w.distinct_disasters)==(1532,266184,8)
table.to_csv(out/"counties.csv",index=False)
pd.DataFrame(audit).to_csv(out/"join_audit.csv",index=False)
(out/"source_hashes.json").write_text(json.dumps(checksums,indent=2))
print(pd.DataFrame(audit).to_string(index=False))
