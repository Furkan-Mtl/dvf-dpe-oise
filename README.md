# House prices and energy performance in the Oise department (France)

This project combines French property sales (DVF) with energy performance certificates (DPE, published by ADEME) to measure how much a poor energy rating lowers the price of a house in the Oise department, between July 2021 and June 2026.

**[View the dashboard on Tableau Public](https://public.tableau.com/app/profile/furkan.mutlu/viz/PrixdesmaisonsetDPEdanslOise/Tableaudebord)** (in French)

![Dashboard](images/tableau-de-bord.png)

## Key finding

> All else being equal (construction period, floor area, municipality, year of sale), a house rated **G** sells for **11.6% less per m²** than a house rated D (95% confidence interval: −13.7% to −9.5%, based on 11,844 sales).

The DPE rates homes from A (most energy efficient) to G (least efficient). Since 2025, G-rated homes can no longer be offered for rent in France, and F-rated homes will follow.

| Rating | Raw gap (medians) | Gap, all else being equal | 95% interval |
|---|---|---|---|
| A-B | +12.1% (A), +4.9% (B) | +4.4% | +1.4% to +7.5% |
| C | 0.0% | +1.4% | −0.2% to +3.0% |
| D | reference | reference | |
| E | −1.8% | −2.4% | −3.8% to −1.1% |
| F | −8.1% | −8.1% | −10.0% to −6.3% |
| G | −12.0% | −11.6% | −13.7% to −9.5% |

What this shows:
- **The market mostly penalises the worst-rated homes (F and G).** From B to E, the gaps are small, and C is not significantly different from D.
- **The premium of A-rated houses is mostly explained by their age.** It drops from +12% (raw) to +4.4% once the construction period is accounted for: most A-rated houses are recent.
- **For G, the raw and adjusted gaps are close** because two effects cancel out. G-rated houses are older and located in cheaper municipalities, which inflates the discount. They are also smaller, which reduces it, since the price per m² falls as floor area grows.

## Approach

```mermaid
flowchart LR
    A["Geolocated DVF<br/>20 million rows"] --> C["Extraction and cleaning<br/>28,933 house sales"]
    B["ADEME DPE API<br/>158,581 certificates"] --> D
    C --> D["Spatial join<br/>11,844 matched sales"]
    D --> E[("PostgreSQL<br/>sales and dpe tables")]
    E --> F["SQL analysis"]
    D --> G["Regression and<br/>prediction model"]
    E --> H["CSV export<br/>Tableau Public"]
```

### 1. Extraction

- **DVF:** the national geolocated file covering 5 years (581 MB, 20,065,182 rows) is read in chunks of 500,000 rows, keeping only the Oise (199,650 rows). Script: `src/extraire_dvf_oise.py`.
- **DPE:** the 158,581 certificates for existing homes in the Oise are retrieved from the ADEME API, with pagination and a retry when the rate limit is hit (HTTP 429). Script: `src/extraire_dpe_oise.py`.

### 2. Cleaning

Out of 30,100 single-house sales, 28,933 are kept (96.1%):

| Rule | Sales removed |
|---|---|
| Missing price | 93 |
| Missing coordinates | 351 |
| Floor area outside 20 to 400 m² | 50 |
| Price below €15,000 | 82 |
| Price per m² outside €538 to €5,500 (1st and 99th percentiles) | 591 |

The standard deviation of the price per m² drops from €3,158 to €876, while the median stays stable (€2,248). The rules remove anomalies without distorting the market.

### 3. Spatial join

There is no shared identifier between a sale and a certificate. For each sale, I look for house certificates within 50 m (scikit-learn `BallTree`, haversine distance), then keep only those that meet three rules:
- same municipality;
- certificate issued before the sale;
- floor area within 10%.

If several candidates remain, I keep the one with the closest floor area, then the closest distance. Certificates replaced by a newer one are excluded.

**Result: 11,844 sales matched to a certificate (40.9%).** Matches are tight: median distance of 18 m, median floor area gap of 3%. Matched sales are representative of the market: their median price per m² (€2,236) is close to that of unmatched sales (€2,261).

### 4. PostgreSQL database

`src/charger_postgres.py` loads two related tables:
- `ventes` (sales): one row per sale, primary key `id_mutation`;
- `dpe`: one row per matched sale, with a foreign key to `ventes`.

A view, `v_ventes_dpe`, adds the price per m² and the year of sale. The password is never written in the code: it is read from the `PGPASSWORD` environment variable, or prompted at runtime.

### 5. SQL analysis

`sql/analyses.sql` contains four queries (CTEs, `LAG` and `RANK` window functions, medians, filtered aggregates):
- **Year-on-year trend:** the median price peaks in 2022 (€2,340/m²), then falls by 3.8% in 2023 and 2.7% in 2024, as interest rates rose. It then levels off around €2,190 to €2,200/m², 6.5% below the peak. Sales volumes drop by 26% between 2022 and 2023.
- **Most expensive municipalities:** the top 10 are all in the south of the department, near Paris (Chantilly, Lamorlaye, Gouvieux, Senlis…).
- **Discount for F and G houses, municipality by municipality:** 22 municipalities out of 30 show a discount, but gaps vary widely on small samples (from −41% to +13%). This is why a regression is needed.

### 6. Regression

Linear regression (statsmodels) of the log of the price per m² on:
- the DPE rating, with D as the reference;
- the construction period;
- the log of the floor area;
- the year of sale;
- the municipality (fixed effects).

Standard errors are clustered by municipality. R²: 0.49.

### 7. Prediction model

A gradient boosting model (scikit-learn `HistGradientBoostingRegressor`) estimates the price per m² of a sale. It is compared with a simple baseline: the median price of the municipality. Evaluation on a 20% hold-out set:

| Method | Mean absolute error | Mean absolute percentage error |
|---|---|---|
| Baseline: municipality median | €454/m² | 23.8% |
| Gradient boosting | €362/m² | 19.0% |

The most useful features are location (latitude, then longitude) and floor area. The DPE rating comes next, on par with the construction period: its effect is real, but small compared with the price gap between the north and the south of the department.

## Limitations

- **Association, not causation.** A G-rated house often needs renovation overall. The discount therefore measures "energy rating and general condition", not the effect of the rating alone.
- **59% of sales have no matched certificate.** The current DPE database only starts in July 2021, and some addresses are imprecise. Matched sales remain representative in terms of price.
- **Missing variables:** condition of the property, exact land, orientation, street. The R² of 0.49 and the model's 19% error reflect these gaps.
- **Nominal prices**, not adjusted for inflation. 2021 and 2026 only cover half-years.

## Repository structure

```
dvf-dpe-oise/
├── src/
│   ├── extraire_dvf_oise.py    extracts Oise sales from the national DVF file
│   ├── extraire_dpe_oise.py    retrieves certificates from the ADEME API
│   ├── connexion.py            shared PostgreSQL connection
│   ├── charger_postgres.py     loads the tables and the view
│   └── exporter_tableau.py     CSV export for Tableau Public
├── notebooks/
│   └── 01_exploration.ipynb    exploration, cleaning, join, regression, model
├── sql/
│   └── analyses.sql            view and analysis queries
├── reports/                    regression and model results (CSV)
└── images/                     dashboard screenshot
```

Data (`data/`) is not versioned: it can be regenerated with the scripts. Code, column names and comments are in French, like the source data.

## Reproducing the project

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

1. Download the 5-year geolocated DVF file from [data.gouv.fr](https://www.data.gouv.fr/fr/datasets/demandes-de-valeurs-foncieres-geolocalisees/) and place it in `data/raw/dvf/`.
2. Run `python src/extraire_dvf_oise.py`, then `python src/extraire_dpe_oise.py`.
3. Run the notebook `notebooks/01_exploration.ipynb`.
4. Create the `dvf_dpe_oise` database in PostgreSQL, then run `python src/charger_postgres.py` and `python src/exporter_tableau.py`.

## Tools

Python (pandas, scikit-learn, statsmodels, SQLAlchemy), PostgreSQL, Tableau Public, Git.

## Sources

- [Geolocated property sales (DVF)](https://www.data.gouv.fr/fr/datasets/demandes-de-valeurs-foncieres-geolocalisees/), DGFiP and Etalab
- [Energy performance certificates for existing homes](https://data.ademe.fr/datasets/dpe03existant), ADEME
- [Municipality boundaries](https://github.com/gregoiredavid/france-geojson), france-geojson

## Author

Furkan Mutlu, [furkanmutlu.dev](https://furkanmutlu.dev)
