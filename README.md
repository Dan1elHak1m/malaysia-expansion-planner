# Where Should a New Outlet Open? (Malaysia district planner)

A retail or F&B chain wants to open its next branch in Malaysia. **Which of the 160 districts has enough of the right customers, with money to spend?**

This project answers that with official Department of Statistics Malaysia (DOSM) open data. It scores every district and lets you change the customer type and what matters, and the ranking updates live.

**Live page:** https://dan1elhak1m.github.io/malaysia-expansion-planner/ (after you deploy, see below)

<!-- Add a screenshot after you build: ![Preview](preview.png) -->

## The business problem

Opening a branch in the wrong place is expensive. A cafe for young adults needs many 15 to 39 year olds nearby. A premium brand needs households that can afford it. Big is not the same as rich, so population alone is a poor guide. This tool puts both together and makes the trade-offs visible.

## How it works

```
OpenDOSM parquet  ->  pandas (src/analysis.py)  ->  JSON inside docs/index.html  ->  sliders re-rank in the browser
       ^                                                                                         |
       +----------------- GitHub Action refreshes monthly and rebuilds ---------------------------+
```

1. `src/fetch.py` downloads `population_district` (age groups by district) and `hies_district` (income, spending, poverty, inequality by district).
2. `src/analysis.py` groups ages into 15-24, 25-39, 40-59 and 60+, merges the two tables by district name, and checks that at least 85% of districts match.
3. Each of five signals becomes a 0 to 100 rank against all other districts: target customers, median household income, household spending, low poverty, low inequality. The score is the weighted average.
4. `build.py` writes one self-contained `index.html`. The same scoring rules run in the page's JavaScript.
5. `tests/` checks the age grouping, unit conversion, merge guard, ranking maths and that weights change the winner.

## Limits (be honest about them)

- It is a **screening tool**. It does not know rent, competitors, foot traffic or where people actually shop.
- Income, spending and poverty come from a household **survey**, so small districts have wider error.
- Population and survey years can differ. The page shows both years.
- It is not advice to choose a particular shop lot. Use it to shortlist districts to visit.

## Run it on your computer (Windows)

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q tests
python build.py --fetch
```

Then open `index.html` (in the project's main folder) in your browser. This is the file GitHub Pages shows.

## Put it on GitHub and get a live link

1. On GitHub create a **public** repository named `malaysia-expansion-planner` (no README).
2. In cmd, inside this folder:
```bat
git init
git add .
git commit -m "Add district planner"
git branch -M main
git remote add origin https://github.com/Dan1elHak1m/malaysia-expansion-planner.git
git push -u origin main
```
3. Repository > **Settings > Pages** > Deploy from a branch > `main` > folder `/ (root)` > Save.
4. If you did not run `python build.py --fetch` before pushing: **Actions** tab > "Refresh data and rebuild page" > **Run workflow**. Wait for the green tick. The page is built on GitHub's servers with the real data.
5. Open https://dan1elhak1m.github.io/malaysia-expansion-planner/
6. On the repository page click the gear next to **About** and paste that link into **Website**. Your portfolio then shows a Live demo button automatically.

If you build on your own computer first, pull before you push again (`git pull`), because the Action also commits.

## Data

OpenDOSM, Department of Statistics Malaysia, licence CC BY 4.0: https://open.dosm.gov.my/ (datasets `population_district` and `hies_district`).

## Possible next steps

- Add retail establishment or competitor counts per district.
- Add a travel-time layer around major malls or transport hubs.
- Compare a district against its neighbours.

MIT licence. Built by Daniel Hakim bin Rosli.
