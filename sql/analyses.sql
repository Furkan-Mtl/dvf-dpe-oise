-- 0. Vue : chaque vente avec son DPE s'il existe, et le prix au m²
CREATE OR REPLACE VIEW v_ventes_dpe AS
SELECT v.*,
       v.valeur_fonciere::float / v.surface_reelle_bati AS prix_m2,
       EXTRACT(YEAR FROM v.date_mutation)::int AS annee_vente,
       d.etiquette_dpe, d.periode_construction, d.type_energie_principale_chauffage
FROM ventes v
LEFT JOIN dpe d USING (id_mutation);

-- 1. Prix médian au m² par étiquette DPE
SELECT etiquette_dpe,
       COUNT(*) AS ventes,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY prix_m2)::numeric) AS prix_m2_median
FROM v_ventes_dpe
WHERE etiquette_dpe IS NOT NULL
GROUP BY etiquette_dpe
ORDER BY etiquette_dpe;

-- 2. Évolution du prix médian d'une année sur l'autre
WITH par_annee AS (
    SELECT annee_vente, COUNT(*) AS ventes,
           PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY prix_m2) AS mediane
    FROM v_ventes_dpe
    GROUP BY annee_vente
)
SELECT annee_vente, ventes,
       ROUND(mediane::numeric) AS prix_m2_median,
       ROUND((100 * (mediane / LAG(mediane) OVER (ORDER BY annee_vente) - 1))::numeric, 1) AS evolution_pct
FROM par_annee
ORDER BY annee_vente;

-- 3. Les 10 communes les plus chères (au moins 30 ventes)
WITH par_commune AS (
    SELECT nom_commune, COUNT(*) AS ventes,
           PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY prix_m2) AS mediane
    FROM v_ventes_dpe
    GROUP BY nom_commune
    HAVING COUNT(*) >= 30
), classement AS (
    SELECT *, RANK() OVER (ORDER BY mediane DESC) AS rang
    FROM par_commune
)
SELECT rang, nom_commune, ventes, ROUND(mediane::numeric) AS prix_m2_median
FROM classement
WHERE rang <= 10
ORDER BY rang;

-- 4. Décote des passoires (F, G) par rapport aux autres maisons, dans chaque commune
WITH par_commune AS (
    SELECT nom_commune,
           COUNT(*) FILTER (WHERE etiquette_dpe IN ('F', 'G')) AS ventes_fg,
           COUNT(*) FILTER (WHERE etiquette_dpe NOT IN ('F', 'G')) AS ventes_autres,
           PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY prix_m2)
               FILTER (WHERE etiquette_dpe IN ('F', 'G')) AS med_fg,
           PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY prix_m2)
               FILTER (WHERE etiquette_dpe NOT IN ('F', 'G')) AS med_autres
    FROM v_ventes_dpe
    WHERE etiquette_dpe IS NOT NULL
    GROUP BY nom_commune
)
SELECT nom_commune, ventes_fg, ventes_autres,
       ROUND(med_fg::numeric) AS prix_m2_fg,
       ROUND(med_autres::numeric) AS prix_m2_autres,
       ROUND((100 * (med_fg / med_autres - 1))::numeric, 1) AS decote_pct
FROM par_commune
WHERE ventes_fg >= 15 AND ventes_autres >= 15
ORDER BY decote_pct;