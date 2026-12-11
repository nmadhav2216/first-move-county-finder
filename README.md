# First Move

A county decision tool for a finance graduate weighing rent, employment conditions, local household income and home-price growth. Built for FINN 43203, Financial Data Analytics I.

## Run

Use Python 3.12. Install the packages with `python -m pip install -r requirements.txt`, then run `streamlit run app.py`. The app reads the included county data independently of the publishers' servers. The comparison map uses online map tiles.

## Data and checks

The [course archive](https://github.com/canpacheco/fda-data) preserves the October 26, 2026 Zillow and FEMA extracts used in Week 10, the 2025 Census Gazetteer, the 2024 Census population estimates, the 2023 Census area delineations and the USDA ERS unemployment and income workbook. The extra source is the [FHFA annual county house price index](https://www.fhfa.gov/data/hpi/datasets), March 31, 2026 release. The factor uses the published 2024–2025 annual percentage change. Slower price growth is preferred for someone saving toward a future purchase.

Run `python scripts/build.py` to download verified inputs into the ignored data_raw directory and reproduce data/counties.csv. Exact source URLs and SHA-256 hashes are in scripts/sources.json and data/source_hashes.json. The build checks the course manifest and refuses unexpected source revisions. Census geography defines the 3,222-row universe. Five-digit keys are strings throughout. The join audit records source coverage and a Benton County spot check for each join. FEMA's nonblank match count is reported before filling unmatched declaration counts with zero.

Run `python scripts/check.py` to verify ranking arithmetic and exercise the website. With all four default priorities, 1,355 counties have complete observations. Select a zero weight to ignore a factor, including its missing values. The app documents the scoring formula, ties, historical periods and selection effects. All state-filtered results retain their national ranks.

## Community Cloud

Use the main branch, app.py entry point and Python 3.12.
