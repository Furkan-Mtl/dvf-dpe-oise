# Prix des maisons et performance énergétique dans l'Oise

Ce projet croise les ventes immobilières (DVF) et les diagnostics de performance énergétique (DPE de l'ADEME) pour mesurer combien une mauvaise étiquette énergie fait baisser le prix d'une maison dans l'Oise, entre juillet 2021 et juin 2026.

**[Voir le tableau de bord sur Tableau Public](https://public.tableau.com/app/profile/furkan.mutlu/viz/PrixdesmaisonsetDPEdanslOise/Tableaudebord)**

![Tableau de bord](images/tableau-de-bord.png)

## Résultat principal

> À caractéristiques comparables (période de construction, surface, commune, année de vente), une maison classée **G** se vend **11,6 % moins cher au m²** qu'une maison classée D (intervalle de confiance à 95 % : de −13,7 % à −9,5 %, sur 11 844 ventes).

| Étiquette | Écart brut (médianes) | Écart à caractéristiques égales | Intervalle à 95 % |
|---|---|---|---|
| A-B | +12,1 % (A), +4,9 % (B) | +4,4 % | +1,4 % à +7,5 % |
| C | 0,0 % | +1,4 % | −0,2 % à +3,0 % |
| D | référence | référence | |
| E | −1,8 % | −2,4 % | −3,8 % à −1,1 % |
| F | −8,1 % | −8,1 % | −10,0 % à −6,3 % |
| G | −12,0 % | −11,6 % | −13,7 % à −9,5 % |

Ce qu'il faut retenir :
- **Le marché pénalise surtout les passoires (F et G).** De B à E, les écarts sont faibles. C ne se distingue pas de D.
- **La prime des maisons A s'explique surtout par leur âge.** Elle passe de +12 % en brut à +4,4 % une fois la période de construction prise en compte : les maisons A sont en majorité récentes.
- **Pour G, l'écart brut et l'écart corrigé sont proches**, car deux effets se compensent. Les maisons G sont plus anciennes et situées dans des communes moins chères, ce qui gonfle la décote. Elles sont aussi plus petites, ce qui la réduit, car le prix au m² baisse avec la surface.

## Démarche

```mermaid
flowchart LR
    A["DVF géolocalisé<br/>20 millions de lignes"] --> C["Extraction et nettoyage<br/>28 933 ventes de maisons"]
    B["API DPE de l'ADEME<br/>158 581 DPE"] --> D
    C --> D["Jointure spatiale<br/>11 844 ventes reliées"]
    D --> E[("PostgreSQL<br/>tables ventes et dpe")]
    E --> F["Analyses SQL"]
    D --> G["Régression et<br/>modèle de prédiction"]
    E --> H["Export CSV<br/>Tableau Public"]
```

### 1. Extraction

- **DVF :** le fichier géolocalisé national sur 5 ans (581 Mo, 20 065 182 lignes) est lu par blocs de 500 000 lignes pour ne garder que l'Oise (199 650 lignes). Script : `src/extraire_dvf_oise.py`.
- **DPE :** les 158 581 DPE de logements existants de l'Oise sont récupérés depuis l'API de l'ADEME, avec pagination et nouvelle tentative en cas de limite de requêtes (erreur 429). Script : `src/extraire_dpe_oise.py`.

### 2. Nettoyage

Sur les 30 100 ventes simples d'une maison, 28 933 sont conservées (96,1 %) :

| Règle | Ventes retirées |
|---|---|
| Prix manquant | 93 |
| Coordonnées manquantes | 351 |
| Surface hors de 20 à 400 m² | 50 |
| Prix inférieur à 15 000 € | 82 |
| Prix au m² hors de 538 à 5 500 € (1er et 99e centiles) | 591 |

L'écart-type du prix au m² passe de 3 158 € à 876 €, alors que la médiane reste stable (2 248 €). Les règles retirent les anomalies sans déformer le marché.

### 3. Jointure spatiale

Il n'existe pas d'identifiant commun entre une vente et un DPE. Pour chaque vente, je cherche les DPE de maisons situés à moins de 50 m (`BallTree` de scikit-learn, distance haversine), puis je ne garde que ceux qui respectent trois règles :
- même commune ;
- DPE établi avant la vente ;
- surface à 10 % près.

S'il reste plusieurs candidats, je prends celui dont la surface est la plus proche, puis le plus proche en distance. Les DPE remplacés par un plus récent sont exclus.

**Résultat : 11 844 ventes reliées à un DPE (40,9 %).** Les correspondances sont serrées : distance médiane de 18 m, écart de surface médian de 3 %. Les ventes reliées sont représentatives du marché : leur prix médian au m² (2 236 €) est proche de celui des ventes non reliées (2 261 €).

### 4. Base PostgreSQL

`src/charger_postgres.py` charge deux tables reliées :
- `ventes` : une ligne par vente, clé primaire `id_mutation` ;
- `dpe` : une ligne par vente reliée, avec une clé étrangère vers `ventes`.

Une vue `v_ventes_dpe` ajoute le prix au m² et l'année de vente. Le mot de passe n'est jamais écrit dans le code : il est lu dans la variable d'environnement `PGPASSWORD`, ou demandé à l'exécution.

### 5. Analyses SQL

`sql/analyses.sql` contient quatre requêtes (CTE, fonctions de fenêtre `LAG` et `RANK`, médianes, agrégats filtrés) :
- **Évolution annuelle :** le prix médian culmine en 2022 (2 340 €/m²), puis baisse de 3,8 % en 2023 et de 2,7 % en 2024, avec la hausse des taux d'intérêt. Il se stabilise ensuite autour de 2 190 à 2 200 €/m², soit 6,5 % sous le pic. Les volumes chutent de 26 % entre 2022 et 2023.
- **Communes les plus chères :** les 10 premières sont toutes au sud du département, près de Paris (Chantilly, Lamorlaye, Gouvieux, Senlis…).
- **Décote des passoires commune par commune :** 22 communes sur 30 montrent une décote, mais les écarts varient fortement sur les petits échantillons (de −41 % à +13 %). C'est ce qui justifie la régression.

### 6. Régression

Régression linéaire (statsmodels) du logarithme du prix au m² sur :
- l'étiquette DPE, avec D comme référence ;
- la période de construction ;
- le logarithme de la surface ;
- l'année de vente ;
- la commune (effets fixes).

Les erreurs standards sont regroupées par commune. R² : 0,49.

### 7. Modèle de prédiction

Un gradient boosting (`HistGradientBoostingRegressor` de scikit-learn) estime le prix au m² d'une vente. Il est comparé à une référence simple : le prix médian de la commune. Évaluation sur 20 % des ventes, mises de côté :

| Méthode | Erreur moyenne | Erreur moyenne en % |
|---|---|---|
| Référence : médiane de la commune | 454 €/m² | 23,8 % |
| Gradient boosting | 362 €/m² | 19,0 % |

Les variables les plus utiles au modèle sont l'emplacement (latitude, puis longitude) et la surface. Le DPE arrive ensuite, au même niveau que la période de construction : son effet est réel, mais faible à côté de l'écart de prix entre le nord et le sud du département.

## Limites

- **Association, pas causalité.** Une maison G est souvent une maison à rénover dans son ensemble. La décote mesure donc « DPE et état général », pas l'effet de l'étiquette seule.
- **59 % des ventes n'ont pas de DPE relié.** La base DPE actuelle ne démarre qu'en juillet 2021, et certaines adresses sont imprécises. Les ventes reliées restent toutefois représentatives en prix.
- **Variables absentes :** état du bien, terrain exact, exposition, rue. Le R² de 0,49 et l'erreur de 19 % du modèle reflètent ces manques.
- **Prix courants**, sans correction de l'inflation. 2021 et 2026 ne couvrent que des demi-années.

## Structure du dépôt

```
dvf-dpe-oise/
├── src/
│   ├── extraire_dvf_oise.py    extraction des ventes de l'Oise
│   ├── extraire_dpe_oise.py    récupération des DPE par l'API de l'ADEME
│   ├── connexion.py            connexion PostgreSQL partagée
│   ├── charger_postgres.py     chargement des tables et de la vue
│   └── exporter_tableau.py     export CSV pour Tableau Public
├── notebooks/
│   └── 01_exploration.ipynb    exploration, nettoyage, jointure, régression, modèle
├── sql/
│   └── analyses.sql            vue et requêtes d'analyse
├── reports/                    résultats de la régression et du modèle (CSV)
└── images/                     capture du tableau de bord
```

Les données (`data/`) ne sont pas versionnées : elles se régénèrent avec les scripts.

## Reproduire le projet

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

1. Télécharger le fichier DVF géolocalisé sur 5 ans depuis [data.gouv.fr](https://www.data.gouv.fr/fr/datasets/demandes-de-valeurs-foncieres-geolocalisees/) et le placer dans `data/raw/dvf/`.
2. Lancer `python src/extraire_dvf_oise.py`, puis `python src/extraire_dpe_oise.py`.
3. Exécuter le notebook `notebooks/01_exploration.ipynb`.
4. Créer la base `dvf_dpe_oise` dans PostgreSQL, puis lancer `python src/charger_postgres.py` et `python src/exporter_tableau.py`.

## Outils

Python (pandas, scikit-learn, statsmodels, SQLAlchemy), PostgreSQL, Tableau Public, Git.

## Sources

- [Demandes de valeurs foncières géolocalisées](https://www.data.gouv.fr/fr/datasets/demandes-de-valeurs-foncieres-geolocalisees/), DGFiP et Etalab
- [DPE des logements existants](https://data.ademe.fr/datasets/dpe03existant), ADEME
- [Contours des communes](https://github.com/gregoiredavid/france-geojson), france-geojson

## Auteur

Furkan Mutlu, [furkanmutlu.dev](https://furkanmutlu.dev)
