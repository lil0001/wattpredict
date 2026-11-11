# \# Watt Predict - Prévision de consommation électrique (SaaS)

# 

# Projet de fin de module - ENSAM Casablanca (Programmation Avancée Python).

# 

# \---

# 

# \## 📌 Règles de travail et convention Git

# 

# \### 1. Gestion des branches

# \- \*\*`main`\*\* : Branche de production/livraison finale. Protégée contre les pushes directs.

# \- \*\*`dev`\*\* : Branche d'intégration globale.

# \- \*\*Branches de fonctionnalités\*\* : Créer systématiquement une branche issue de `dev` pour chaque tâche dédiée.

# &#x20; - Exemples :

# &#x20;   - `feat/auth` (authentification)

# &#x20;   - `feat/docker` (configuration des conteneurs)

# &#x20;   - `feat/eda` (analyse des données UCI)

# &#x20;   - `fix/bug-calcul` (correction d'une erreur)

# 

# \### 2. Workflow de contribution

# 1\. \*\*PUSH DIRECT INTERDIT\*\* sur `main` et `dev`.

# 2\. Pour chaque nouvelle tâche, partez toujours de `dev` :

# &#x20;  ```bash

# &#x20;  git checkout dev

# &#x20;  git pull origin dev

# &#x20;  git checkout -b feat/nom-de-votre-tache

