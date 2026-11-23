# Évaluation de la prévision (24 h)

## Protocole

- Données : compteur simulé (voir `docs/simulation.md`), 3396 heures
  (141 jours), dont 64 heures manquantes laissées vides (aucune imputation).
- Découpe temporelle (jamais aléatoire) : 80 % pour l'entraînement,
  20 % de fin de série pour le test (617 heures valides).
- Commande : `python -m scripts.eval_model <meter_id>`.

## Résultats

| Méthode | MAE (kW) | RMSE (kW) |
|---|---|---|
| Baseline (moyenne par jour de semaine et heure) | 1.2162 | 1.4973 |
| Modèle HistGradientBoosting | 1.0715 | 1.3394 |

Le modèle réduit la MAE de **11,9 %** par rapport à la baseline.

## Intervalle de prévision

Quantiles 10 % et 90 % (intervalle visé à 80 %).
Couverture observée sur le test : **53,8 %**.

L'intervalle est donc trop étroit : il contient la valeur réelle
dans un peu plus d'une heure sur deux, au lieu de quatre sur cinq.
Cause probable : les quantiles sont estimés sur les données
d'entraînement, où le modèle est plus précis que sur des données
nouvelles, et la série est courte (environ 5 mois).

## Anomalies

Écart-type des résidus sur le test : 1,06 kW. Avec le seuil de
3 écarts-types, 10 heures sur 617 (1,6 %) sont signalées.

## Limites

- Un seul compteur évalué, simulé à partir d'une seule maison.
- Pas de validation croisée temporelle : une seule découpe.
- Jeu de données court : le modèle ne voit pas une année complète
  (pas de saisonnalité annuelle).
- Intervalle sous-calibré (voir ci-dessus).

## Pistes d'amélioration

- Calibrer l'intervalle sur un jeu de validation séparé (méthode
  conforme) pour s'approcher de 80 %.
- Entraîner sur plus d'historique (importer le fichier complet).