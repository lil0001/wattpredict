# Méthode de simulation des compteurs

## Contexte

Le dataset UCI « Individual Household Electric Power Consumption »
(DOI 10.24432/C58K54) ne contient qu'une seule maison, à Sceaux, avec une
mesure par minute (environ 2 millions de lignes, de décembre 2006 à
novembre 2010). Pour tester une plateforme multi-compteurs, nous simulons
plusieurs compteurs à partir de cette série unique.

## Script

`scripts/simulate_meters.py`, lancé avec :

    docker compose run --rm api python scripts/simulate_meters.py

Il lit `data/household_power_consumption.txt` et produit
`data/simulated/meter_1.csv` à `meter_5.csv` (colonnes `ts,value_kw`).
Ces fichiers ne sont pas versionnés (ignorés par Git).

## Étapes

1. **Lecture** : la colonne `Global_active_power` (en kW) est indexée par
   l'horodatage (Date + Time). Les valeurs manquantes du fichier d'origine
   sont supprimées : les trous restent donc de vrais trous (lignes absentes).
2. **Décalage temporel** : le compteur k est décalé de 7 × (k − 1) jours.
   Un multiple de 7 jours conserve le même jour de la semaine, donc la
   saisonnalité hebdomadaire reste cohérente. Le compteur 1 n'est pas décalé.
3. **Facteur d'échelle** : chaque compteur est multiplié par un facteur tiré
   uniformément entre 0,7 et 1,8, pour simuler des bâtiments de tailles
   différentes.
4. **Bruit** : un bruit gaussien multiplicatif (moyenne 1, écart-type 5 %)
   rend les compteurs distincts les uns des autres.
5. **Nettoyage** : les valeurs négatives éventuelles sont ramenées à 0 et
   les valeurs arrondies à 3 décimales.

La graine aléatoire est fixée (42) : le résultat est reproductible.

## Gestion des trous

Les trous ne sont jamais comblés par la simulation. À l'import, un rapport
indique leur nombre et le plus long. À l'agrégation, chaque heure ou jour
porte un taux de couverture (`coverage`) et un indicateur `is_gap` (vrai si
la couverture est inférieure à 80 %). Aucun trou de plus de 6 h n'est
imputable (`app/services/gaps.py`).

## Limites

- Tous les compteurs dérivent de la même maison : leurs profils sont
  fortement corrélés, ce qui est plus favorable qu'avec de vrais bâtiments.
- Le décalage fait dépasser la fin du dataset d'origine (jusqu'à 4 semaines
  pour le compteur 5).
- Le bruit de 5 % est arbitraire ; il ne reproduit pas de vrais défauts de
  capteurs.