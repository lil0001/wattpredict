# Schéma de la base de données

## Diagramme

```mermaid
erDiagram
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
    }
    API_KEYS {
        int id PK
        int organization_id FK
        string key_hash UK
        string key_prefix
        datetime created_at
        datetime revoked_at
    }
    BUILDINGS {
        int id PK
        int organization_id FK
        string name
        string address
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
    }
    READINGS {
        int id PK
        int organization_id FK
        int meter_id FK
        datetime ts
        float value_kw
    }
    HOURLY_AGG {
        int id PK
        int organization_id FK
        int meter_id FK
        datetime ts
        float mean_kw
        float coverage
        bool is_gap
    }
    DAILY_AGG {
        int id PK
        int organization_id FK
        int meter_id FK
        date day
        float mean_kw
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
| Trous de mesure | `coverage` = part des minutes présentes ; `is_gap` = vrai si trop de mesures manquent ; pas d'imputation des trous de plus de 6 h |
| Tarif | heures pleines et creuses (`price_peak`, `price_offpeak`, `peak_start`, `peak_end`) ; un tarif est lié à un ou plusieurs compteurs |
| Plans | colonne `plan` (`free` ou `pro`) sur `organizations` ; les limites sont dans le code (dictionnaire de configuration) |
| Prévisions | `horizon` = `24h` ou `7d` ; bornes `lower_kw` et `upper_kw` = intervalle de prévision |
| Anomalies | `residual_kw` = réel − prévu ; `explanation` = texte (heure, ampleur, sens de l'écart) |

## Index

- `readings (meter_id, ts)` unique
- `hourly_agg (meter_id, ts)` unique
- `daily_agg (meter_id, day)` unique
- `forecasts (meter_id, horizon, target_ts)`
- `anomalies (meter_id, ts)`
- `memberships (user_id, organization_id)` unique
- `api_keys (key_hash)` unique

## Dataset

UCI Individual Household Electric Power Consumption (DOI 10.24432/C58K54, CC BY 4.0). Pour simuler plusieurs compteurs, la série est découpée et décalée dans le temps (méthode à documenter en semaine 3).