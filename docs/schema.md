# Schéma de la base de données

## Diagramme

```mermaid
erDiagram
    USERS ||--o{ API_KEYS : "crée"
    USERS ||--o{ MEMBERSHIPS : "a"
    ORGANIZATIONS ||--o{ MEMBERSHIPS : "contient"
    ORGANIZATIONS ||--o{ INVITATIONS : "envoie"
    ORGANIZATIONS ||--o{ API_KEYS : "possède"
    ORGANIZATIONS ||--o{ BUILDINGS : "possède"
    ORGANIZATIONS ||--o{ TARIFFS : "définit"
    BUILDINGS ||--o{ METERS : "contient"
    TARIFFS ||--o{ METERS : "s'applique à"
    METERS ||--o{ READINGS : "envoie"
    METERS ||--o{ HOURLY_AGG : "agrégé en"
    METERS ||--o{ DAILY_AGG : "agrégé en"
    METERS ||--o{ FORECASTS : "prévu par"
    METERS ||--o{ ANOMALIES : "déclenche"

    USERS {
        int id PK
        string email UK
        string hashed_password
        datetime created_at
    }
    ORGANIZATIONS {
        int id PK
        string name
        string plan
        datetime created_at
    }
    MEMBERSHIPS {
        int id PK
        int user_id FK
        int organization_id FK
        string role
    }
    INVITATIONS {
        int id PK
        int organization_id FK
        string email
        string token UK
        string role
        string status
        datetime expires_at
        datetime created_at
    }
    API_KEYS {
        int id PK
        int organization_id FK
        string name
        string key_prefix
        string key_hash UK
        int created_by FK
        datetime created_at
        datetime last_used_at
        datetime revoked_at
    }
    BUILDINGS {
        int id PK
        int organization_id FK
        string name
        string address
        datetime created_at
    }
    TARIFFS {
        int id PK
        int organization_id FK
        string name
        float price_peak
        float price_offpeak
        time peak_start
        time peak_end
    }
    METERS {
        int id PK
        int organization_id FK
        int building_id FK
        int tariff_id FK
        string name
        datetime created_at
    }
    READINGS {
        bigint id PK
        int organization_id FK
        int meter_id FK
        datetime ts
        float value_kw
    }
    HOURLY_AGG {
        int meter_id PK
        datetime ts PK
        int organization_id FK
        float avg_kw
        float kwh
        int n_points
        float coverage
        bool is_gap
    }
    DAILY_AGG {
        int meter_id PK
        datetime ts PK
        int organization_id FK
        float avg_kw
        float kwh
        int n_points
        float coverage
        bool is_gap
    }
    FORECASTS {
        int id PK
        int organization_id FK
        int meter_id FK
        string horizon
        datetime target_ts
        float value_kw
        float lower_kw
        float upper_kw
        datetime created_at
    }
    ANOMALIES {
        int id PK
        int organization_id FK
        int meter_id FK
        datetime ts
        float actual_kw
        float expected_kw
        float residual_kw
        string explanation
        datetime created_at
    }
```

## Décisions de conception

| Sujet | Décision |
|---|---|
| Multi-tenant | `organization_id` sur toutes les tables métier ; chaque requête filtre dessus |
| `readings` | `organization_id` dénormalisé (filtrage plus simple et plus rapide) |
| Rôles | table `memberships(user_id, organization_id, role)` ; contrainte unique (user, organisation) ; rôles : propriétaire, administrateur, membre |
| Clés d'API | seul le hash est stocké (`key_hash`) ; la clé est affichée une seule fois à la création ; `key_prefix` aide à l'identifier |
| Doublons de mesures | contrainte unique (`meter_id`, `ts`) sur `readings` |
| Agrégats | clé primaire composée (`meter_id`, `ts`) : pas de doublon possible, recalcul idempotent. `ts` est le début de l'heure ou du jour (UTC) |
| Trous de mesure | `coverage` = part des minutes présentes ; `is_gap` = vrai si `coverage < 0.8` ; aucune valeur inventée ; pas d'imputation des trous de plus de 6 h |
| Tarif | heures pleines et creuses (`price_peak`, `price_offpeak`, `peak_start`, `peak_end`) ; un tarif est lié à un ou plusieurs compteurs |
| Plans | colonne `plan` (`free` ou `pro`) sur `organizations` ; les limites sont dans le code (`app/core/plans.py`) |
| Prévisions | `horizon` = `24h` ou `7d` ; bornes `lower_kw` et `upper_kw` = intervalle de prévision ; unique (`meter_id`, `horizon`, `target_ts`) |
| Anomalies | `residual_kw` = réel − prévu ; `explanation` = texte (heure, ampleur, sens de l'écart) ; unique (`meter_id`, `ts`) |

## Index

- `readings (meter_id, ts)` unique (`uq_readings_meter_ts`)
- `readings (organization_id, meter_id, ts)` (`ix_readings_org_meter_ts`)
- `hourly_agg (meter_id, ts)` clé primaire ; index sur `organization_id`
- `daily_agg (meter_id, ts)` clé primaire ; index sur `organization_id`
- `forecasts (meter_id, horizon, target_ts)` unique (`uq_forecasts_meter_horizon_ts`) ; index sur `organization_id`
- `anomalies (meter_id, ts)` unique (`uq_anomalies_meter_ts`) ; index sur `organization_id`
- `memberships (user_id, organization_id)` unique
- `api_keys (key_hash)` unique

## Dataset

UCI Individual Household Electric Power Consumption (DOI 10.24432/C58K54, CC BY 4.0). Pour simuler plusieurs compteurs, la série est découpée et décalée dans le temps. La méthode est décrite dans `docs/simulation.md`.

## État d'implémentation (fin de la semaine 5)

| Tables | Statut |
|---|---|
| users, organizations, memberships | Implémentées (semaines 1 et 2) |
| invitations, api_keys | Implémentées (semaine 2) |
| buildings, tariffs, meters | Implémentées (semaine 2) |
| readings, hourly_agg, daily_agg | Implémentées (semaine 3) |
| forecasts, anomalies | Implémentées (semaine 4) |

La semaine 5 n'a pas ajouté de table : les plans, le coût et le rapport mensuel s'appuient sur les tables existantes. Toutes les tables sont créées par des migrations Alembic (dossier `migrations/versions`).

## Règles implémentées (semaine 2)

| Sujet | Règle |
|---|---|
| Rôles | Valeurs stockées : `owner`, `admin`, `member`. Le créateur d'une organisation est `owner`. |
| Droits | Les membres consultent ; seuls `owner` et `admin` créent, modifient ou suppriment. Seul `owner` change un rôle ou invite un `admin`. |
| Isolation | Un utilisateur qui n'est pas membre d'une organisation reçoit `404` (l'existence de l'organisation n'est pas révélée). Les objets (bâtiments, tarifs, compteurs, clés) sont recherchés avec leur `organization_id`. |
| Invitations | Valables 7 jours, jeton à usage unique, acceptées uniquement par l'utilisateur dont l'e-mail correspond. L'envoi d'e-mail est simulé (message dans les logs de l'API). |
| Clés d'API | Format `wp_...`, en-tête `X-API-Key`. Seul le hash SHA-256 est stocké ; la clé n'est affichée qu'à la création ; une clé révoquée est refusée. |
| Suppressions | Un bâtiment qui contient des compteurs et un tarif utilisé par des compteurs ne peuvent pas être supprimés (`409`). |
| Tarif | `peak_start` doit être avant `peak_end` ; les prix sont positifs ou nuls. |

## Règles implémentées (semaine 3)

| Sujet | Règle |
|---|---|
| Mesures | Table `readings` : une ligne par mesure, clé unique `(meter_id, ts)` (pas de doublons). `organization_id` est dénormalisé pour filtrer vite. |
| Import CSV | `POST /organizations/{org_id}/meters/{meter_id}/import` (owner/admin). Colonnes `ts,value_kw`. Rapport : lignes invalides, doublons ignorés, nombre de trous, plus long trou. Limite 100 Mo. Un compteur d'une autre organisation donne `404`, un membre donne `403`. |
| Réception par lot | `POST /readings/batch`, authentifié par `X-API-Key`. Maximum 1000 mesures par lot, `value_kw >= 0`. Un compteur d'une autre organisation donne `404`. |
| Agrégation | Tâche `aggregate_meter` (planifiée à 02:30). Calcule `hourly_agg` puis `daily_agg`, idempotente (`ON CONFLICT DO UPDATE`). `kwh` = somme des kW / 60 (une mesure par minute). |
| Trous | `coverage` = part des minutes présentes ; `is_gap` vrai si `coverage < 0.8`. Aucune valeur inventée. Un trou de plus de 6 h n'est jamais imputable (`app/services/gaps.py`). |
| Simulation | Voir `docs/simulation.md`. |

## Règles implémentées (semaine 4)

| Sujet | Règle |
|---|---|
| Baseline | Moyenne par (jour de la semaine, heure) sur la période d'entraînement. Sert de référence de comparaison. |
| Modèle | `HistGradientBoostingRegressor` (scikit-learn). Variables : heure, jour de la semaine, mois, retards 24 h et 168 h, moyenne glissante 24 h. Les heures en trou restent `NaN` (rien n'est inventé). |
| Évaluation | Découpe temporelle 80 % / 20 % (jamais aléatoire). Métriques MAE et RMSE, comparées à la baseline (`scripts/eval_model.py`). |
| Intervalle | Régression par quantiles 10 % et 90 % : `lower_kw` et `upper_kw` (intervalle visé à 80 %). |
| Anomalies | Résidu = réel − prévu sur les 7 derniers jours ; alerte si \|résidu\| > 3 écarts-types, avec explication (heure, ampleur, sens de l'écart). |
| Tâche nocturne | `forecast_all` à 03:00, après l'agrégation de 02:30. Les prévisions précédentes sont remplacées à chaque calcul. |
| Endpoints | `POST /organizations/{org_id}/meters/{meter_id}/forecast/run` (owner/admin), `GET .../forecast`, `GET .../alerts`. Membres : lecture seule. Autre organisation : `404`. |

## Règles implémentées (semaine 5)

| Sujet | Règle |
|---|---|
| Plans | Définis dans `app/core/plans.py`. Gratuit : 1 compteur, horizon `24h`, ni alertes ni rapports. Pro : 50 compteurs, horizons `24h` et `7d`, alertes et rapports. Une fonctionnalité hors plan renvoie `403` avec un message explicite (par exemple « Votre plan Gratuit est limité à 1 compteur(s). Passez au plan Pro. »). |
| Changement de plan | `PUT /organizations/{org_id}/plan` : simulation, sans paiement. |
| Prévision 7 jours | Horizon `7d` réservé au plan Pro, calculé à partir des données journalières. Un horizon inconnu renvoie `400`. |
| Tâche nocturne par plan | `forecast_all` calcule la prévision `24h` pour tous les compteurs et la prévision `7d` uniquement pour les organisations Pro. Un compteur sans assez de données est ignoré avec un message, sans bloquer les autres. |
| Alertes | `GET .../alerts` réservé au plan Pro (`403` sinon), de la plus récente à la plus ancienne, 100 par défaut et 500 au maximum. |
| Coût du mois | `GET /organizations/{org_id}/meters/{meter_id}/cost`. Heures mesurées du mois de la dernière mesure, heures restantes estimées avec la baseline. Heures pleines et creuses selon le tarif du compteur. Minimum 14 jours de données valides ; sans tarif associé, `400`. La réponse distingue `measured_kwh` et `estimated_kwh`. |
| Agrégation à la demande | `POST /organizations/{org_id}/meters/{meter_id}/aggregate` (owner/admin) recalcule `hourly_agg` et `daily_agg` du compteur (idempotent). Utilisé par le bouton de l'interface web. |
| Rapport mensuel | `GET /organizations/{org_id}/report?month=AAAA-MM` (plan Pro, tout membre). Par compteur : kWh mesurés (pleines et creuses), coût, heures avec données, heures manquantes, heures partielles, couverture, anomalies du mois. Les heures sans mesure ne sont pas estimées. Sans paramètre, le dernier mois agrégé est utilisé ; sans donnée agrégée, `400` ; mois invalide, `422`. |
| Interface web | Page unique servie par l'API sur `/app/` : connexion, organisations, compteurs, import CSV, agrégation, prévisions, alertes, coût. Le rapport mensuel n'a pas d'écran. |