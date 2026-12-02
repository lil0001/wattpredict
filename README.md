# WattPredict

Prévision de consommation électrique pour les gestionnaires de bâtiments.

WattPredict est un logiciel en ligne vendu par abonnement (SaaS) à plusieurs entreprises clientes. Chaque entreprise est une **organisation** qui ne voit que ses propres données. Le produit prévoit la consommation à **24 heures** et à **7 jours** avec un intervalle de prévision, détecte les consommations anormales et estime le **coût du mois** selon un tarif heures pleines et heures creuses.

Projet de fin de module, Programmation Avancée (partie Python), ENSAM Casablanca, année universitaire 2026-2027, équipe n° 6.

## Équipe

- Belahssen Rokaya
- MAKHTARI Laila
- ELMHARI Imane

## Fonctionnalités

| Domaine | Ce que fait le produit |
|---|---|
| Comptes et organisations | Inscription, connexion (JWT), organisations, rôles (propriétaire, administrateur, membre), invitation de collègues par e-mail (envoi simulé) |
| Intégrations | Clés d'API (seul le hash est stocké), réception de mesures par lot |
| Parc | Bâtiments, compteurs, tarifs (heures pleines et creuses) |
| Données | Import d'un historique CSV avec rapport des trous, agrégation par heure et par jour, gestion explicite des trous (aucune valeur inventée) |
| Prévision | Prévision à 24 h et à 7 jours avec intervalle de prévision, recalculée chaque nuit par une tâche planifiée |
| Anomalies | Alertes avec explication (heure, ampleur, sens de l'écart à la prévision) |
| Coût | Coût prévu du mois (mesures réelles et estimation des heures restantes) |
| Rapport mensuel | Consommation, coût, trous et anomalies par compteur (plan Pro) |
| Interface web | Page unique servie par l'API : connexion, compteurs, import, prévision, alertes, coût |

## Plans d'abonnement

| | Gratuit | Pro |
|---|---|---|
| Compteurs | 1 | 50 |
| Prévision à 24 h | oui | oui |
| Prévision à 7 jours | non | oui |
| Alertes d'anomalie | non | oui |
| Rapports mensuels | non | oui |

Les limites sont définies dans le code (`app/core/plans.py`). Une fonctionnalité hors plan renvoie une erreur `403` avec un message explicite. Le changement de plan est une **simulation** : il n'y a pas de paiement.

## Architecture

```
Navigateur / compteur
        |
     FastAPI  ------>  PostgreSQL
        |
      Redis  <------  worker et beat (Celery)
```

| Service Docker | Rôle |
|---|---|
| `api` | API FastAPI, documentation Swagger et interface web |
| `db` | PostgreSQL 16 |
| `redis` | File de tâches |
| `worker` | Exécute les tâches en arrière-plan (agrégation, prévisions) |
| `beat` | Planificateur : agrégation à 02:30, prévisions et détection d'anomalies à 03:00 |

Stack : Python 3.12, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL, Redis, Celery, scikit-learn, pandas, Docker, GitHub.

## Démarrage rapide

Prérequis : Git et Docker Desktop (moteur démarré).

```bash
git clone https://github.com/lil0001/wattpredict.git
cd wattpredict
git checkout dev
```

Créer le fichier `.env` (sous PowerShell : `copy .env.example .env`) :

```bash
cp .env.example .env
```

Générer une clé secrète aléatoire et la placer dans `.env` à la place de `change_me` :

```bash
docker run --rm python:3.12-slim python -c "import secrets; print(secrets.token_hex(32))"
```

```
SECRET_KEY=<la valeur générée>
```

Le fichier `.env` ne doit jamais être poussé sur GitHub.

Démarrer les services et créer les tables :

```bash
docker compose up --build -d
docker compose run --rm api alembic upgrade head
```

| Adresse | Contenu |
|---|---|
| http://localhost:8000/app/ | Interface web |
| http://localhost:8000/docs | Documentation Swagger de l'API |
| http://localhost:8000/health | Vérification de l'API, de la base et de Redis |

Arrêter : `docker compose down`.

## Scénario de démonstration

1. Créer un compte et se connecter (interface web).
2. Créer une organisation, puis cliquer sur **Passer au Pro** (simulation).
3. Ajouter un compteur, puis **Associer un tarif standard**.
4. **Importer le CSV** d'un compteur simulé (`data/simulated/`), puis **Agréger les données**.
5. **Calculer la prévision 24 h** et **7 jours** : le graphique affiche la courbe prévue et son intervalle.
6. Consulter les **alertes d'anomalie** et le **coût prévu du mois**.
7. Dans Swagger, appeler `GET /organizations/{org_id}/report` pour le rapport mensuel (plan Pro).

## API

Documentation interactive complète sur `/docs`. Aperçu des routes :

| Groupe | Routes |
|---|---|
| Authentification | `POST /auth/register`, `POST /auth/login`, `GET /auth/me` |
| Organisations | `GET` et `POST /organizations`, `GET /organizations/{org_id}`, membres (`GET`, `PATCH`, `DELETE` sur `/members`), `PUT /organizations/{org_id}/plan` |
| Invitations | `POST`, `GET`, `DELETE` sur `/organizations/{org_id}/invitations`, `POST /invitations/accept` |
| Clés d'API | `POST`, `GET`, `DELETE` sur `/organizations/{org_id}/api-keys`, `GET /integration/ping` (en-tête `X-API-Key`) |
| Parc | CRUD sur `/organizations/{org_id}/buildings`, `/tariffs` et `/meters` |
| Données | `POST .../meters/{meter_id}/import` (CSV), `POST /readings/batch` (clé d'API), `POST .../meters/{meter_id}/aggregate` |
| Prévision | `POST .../meters/{meter_id}/forecast/run?horizon=24h` ou `7d`, `GET .../forecast`, `GET .../alerts` |
| Coût et rapport | `GET .../meters/{meter_id}/cost`, `GET /organizations/{org_id}/report?month=AAAA-MM` |
| Santé | `GET /health` |

Règles générales : un utilisateur qui n'est pas membre d'une organisation reçoit `404` ; les membres consultent, seuls les propriétaires et administrateurs modifient.

## Tests

```bash
docker compose run --rm api pytest -q
```

Les tests couvrent l'authentification, les rôles, les invitations, les clés d'API, les compteurs et tarifs, l'import et l'agrégation des mesures, la gestion des trous, la prévision, les anomalies, les plans, le coût, le rapport mensuel et l'**isolation entre organisations**.

## Données et intelligence artificielle

- Jeu de données : *Individual Household Electric Power Consumption* (UCI, DOI 10.24432/C58K54, licence CC BY 4.0), 2 075 259 mesures à la minute de décembre 2006 à novembre 2010, environ 1,25 % de valeurs manquantes. Le fichier n'est pas versionné : le placer dans `data/` sous le nom `household_power_consumption.txt`.
- Plusieurs compteurs sont simulés en découpant et en décalant la série ; la méthode est décrite dans `docs/simulation.md` (script `scripts/simulate_meters.py`).
- Exploration : `notebooks/01_exploration.ipynb` (trous, saisonnalité, prévision de référence, MAE de 0,51 kW).
- Prévision : modèle scikit-learn (heure, jour de la semaine, mois, valeurs décalées de 24 h et 168 h, moyenne glissante), intervalle par régression par quantiles (10 % et 90 %), évaluation par découpe temporelle face à la prévision de référence (`scripts/eval_baseline.py`, `scripts/eval_model.py`).
- Anomalies : résidu = réel - prévu ; alerte au-delà de 3 écarts-types, avec une explication en texte.
- Résultats détaillés : `docs/forecast-eval.md`.

## Structure du dépôt

```
app/
  core/        configuration, sécurité, rôles, plans, dépendances
  models/      tables SQLAlchemy
  schemas/     modèles Pydantic
  routers/     routes de l'API
  services/    logique métier (import, agrégation, trous, prévision, coût, rapport)
  ml/          modèles de prévision et détection d'anomalies
  static/      interface web
  worker.py    configuration Celery et planification
  tasks.py     tâches en arrière-plan
migrations/    migrations Alembic
scripts/       simulation de compteurs, évaluation des modèles
notebooks/     exploration des données
tests/         tests pytest
docs/          schéma de la base, simulation, évaluation de la prévision
data/          données locales (ignorées par Git)
```

## Documentation

- `docs/schema.md` : schéma de la base de données, décisions de conception, règles implémentées
- `docs/simulation.md` : méthode de simulation de plusieurs compteurs
- `docs/forecast-eval.md` : évaluation du modèle de prévision

## Organisation du travail Git

- `main` : version livrable, protégée.
- `dev` : intégration.
- Une branche par tâche, créée à partir de `dev` : `feat/...`, `fix/...`, `docs/...`, `test/...`, `chore/...`.

```bash
git checkout dev
git pull origin dev
git checkout -b feat/nom-de-la-tache
```

Règles :

1. Aucun commit direct sur `main` ni sur `dev`.
2. Chaque pull request vers `dev` est relue par une autre personne.
3. Ne jamais pousser `.env`, de clé d'API, ni de données volumineuses.
4. Migrations Alembic : une seule personne à la fois, après un `git pull` de `dev`.
5. Messages de commit au format `type: description courte`.

## Limites connues

- Le changement de plan est une simulation (pas de paiement). Les e-mails d'invitation sont simulés (message dans les logs de l'API).
- Les compteurs sont simulés à partir d'une seule maison.
- Le coût du mois demande au moins deux semaines de données valides et un tarif associé au compteur.
- Le rapport mensuel n'estime pas les heures sans mesure ; il les compte (`missing_hours`). L'estimation du mois complet est fournie par la route de coût.
- Le rapport mensuel est disponible dans l'API (Swagger), pas dans l'interface web.
- Les tests affichent des avertissements de dépréciation de pandas (`dayofweek`) sans conséquence sur les résultats.

## Plan du projet

| Semaine | Objectif | État |
|---|---|---|
| 1 | Docker, base de données, exploration, schéma | Terminée |
| 2 | Authentification, organisations, rôles, invitations, clés d'API, compteurs et tarifs | Terminée |
| 3 | Import CSV, réception de mesures, agrégation, gestion des trous, simulation | Terminée |
| 4 | Prévision 24 h, intervalle, anomalies, tâche nocturne | Terminée |
| 5 | Plans et limites, prévision 7 jours, coût, rapport mensuel, interface web, documentation | Terminée |