# SmartPredict — supervision industrielle prédictive

SmartPredict est une application portfolio de surveillance de machines et de détection d’anomalies par apprentissage automatique. Elle comprend une API FastAPI, une base PostgreSQL, un modèle Isolation Forest et une interface Angular en français.

> **Démonstration uniquement :** les machines et mesures sont synthétiques. Cette application n’est pas raccordée à des équipements industriels réels et ne doit pas servir à piloter ou sécuriser un procédé.

## Fonctionnalités

- Gestion des machines, statuts, mesures et anomalies avec persistance PostgreSQL.
- Détection multivariée par Isolation Forest; score fourni comme score du modèle, jamais comme probabilité calibrée.
- Explications par seuils lisibles, gravité distincte de la prédiction ML et accusé de prise en charge des alertes.
- Génération déterministe de 6 000 mesures étiquetées (étiquette réservée à l’évaluation).
- Simulation périodique contrôlable par l’interface, flux Server-Sent Events et injection de défauts synthétiques.
- Tableau de bord, suivi machine, analytique, paramètres, graphiques, filtres et formulaires en français.
- Migrations Alembic, documentation OpenAPI, tests backend et exécution Docker Compose.

## Architecture

```mermaid
flowchart LR
  Angular[Angular standalone + Chart.js] -->|HTTP / SSE| API[FastAPI]
  API --> Services[Services métier]
  Services --> DBAccess[SQLAlchemy]
  DBAccess --> PG[(PostgreSQL)]
  Services --> Model[Isolation Forest + Joblib]
  Generator[Générateur synthétique] --> CSV[Jeu CSV reproductible]
  CSV --> Model
```

### Modèle relationnel

- `machines`: identification, localisation, statut et date de mise en service.
- `sensor_measurements`: cinq capteurs, horodatage et clé étrangère machine.
- `anomalies`: score, gravité, explication, lien mesure, statut d’accusé de réception.
- `model_metadata`: version, date, échantillons et métriques d’évaluation.

Les migrations ajoutent les clés étrangères, contraintes de domaine, unicité et index nécessaires aux filtres et historiques.

## Machine Learning

`IsolationForest` apprend uniquement à partir des colonnes capteurs (température, vibration, pression, vitesse de rotation, énergie). La pipeline utilise une imputation médiane pour les valeurs manquantes. La séparation d’évaluation est reproductible et les étiquettes `is_anomaly` ne participent pas à l’ajustement du modèle : elles servent uniquement à calculer précision, rappel, F1 et matrice de confusion sur un jeu de côté. Les scores bruts de décision ne sont pas des probabilités.

Le modèle se construit par commande dédiée et se charge au démarrage de l’API. Si le fichier manque, les routes ML indiquent comment l’entraîner; le service reste disponible pour sa route de santé.

## Démarrage local (Windows PowerShell)

Prérequis : Python 3.11+, Node.js 20+, npm et PostgreSQL 15+.

1. À la racine du dépôt, préparez l’environnement et la base :

```powershell
Copy-Item .env.example .env
# Modifiez .env si votre utilisateur/mot de passe PostgreSQL sont différents.
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Créez une base `smartpredict` dans PostgreSQL. `DATABASE_URL` est lu depuis le `.env` à la racine.

2. Générez le jeu, entraînez le modèle, appliquez les migrations et chargez les exemples :

```powershell
python -m app.ml.data_generator
python -m app.ml.train
alembic upgrade head
python -m app.seed
```

3. Lancez l’API depuis `backend` :

```powershell
uvicorn app.main:app --reload
```

API : <http://localhost:8000>; Swagger : <http://localhost:8000/docs>.

4. Dans un autre terminal, démarrez Angular :

```powershell
cd frontend
npm install
npm start
```

Interface : <http://localhost:4200>. Le proxy Angular transmet `/api` à `localhost:8000`.

## Docker Compose

Après avoir installé Docker Desktop, à la racine du dépôt :

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Compose démarre PostgreSQL, construit et entraîne le modèle dans l’image backend, applique la migration, insère les données de démonstration si la base est vide et démarre l’API et Angular. Accès : UI `http://localhost:4200`, API `http://localhost:8000/docs`. Les données PostgreSQL persistent dans le volume `postgres_data`.

## Commandes de données et tests

Depuis `backend` avec l’environnement Python activé :

```powershell
python -m app.ml.data_generator   # CSV déterministe, 6 000 lignes
python -m app.ml.train            # joblib + rapport JSON
python -m app.ml.evaluation       # métriques sur la séparation de validation
pytest                            # tests API avec SQLite isolé
```

Dans `frontend`, `npm run build` compile l’application. Les résultats générés se trouvent sous `ml/datasets`, `ml/models` et `ml/reports`; ils ne sont pas versionnés.

## API principale

| Domaine | Routes |
| --- | --- |
| Général / dashboard | `GET /api/health`, `GET /api/dashboard/summary` |
| Machines | `GET/POST /api/machines`, `GET/PUT/DELETE /api/machines/{id}`, historique `/measurements` et `/anomalies` |
| Mesures | `GET /api/measurements`, `GET /api/measurements/latest`, `POST /api/measurements`, `POST /api/measurements/batch` |
| Anomalies | `GET /api/anomalies`, `GET /api/anomalies/{id}`, `PATCH /api/anomalies/{id}/acknowledge` |
| ML | `POST /api/ml/predict`, `GET /api/ml/model-info`, `POST /api/ml/retrain` |
| Simulation | `POST /api/simulation/start`, `POST /api/simulation/stop`, `GET /api/simulation/status`, `GET /api/simulation/events` (SSE) |

Les listes prennent des paramètres de pagination. Les mesures acceptent les filtres machine, dates et anomalie; les anomalies acceptent gravité, machine, période et accusé de réception.

## Configuration

Les valeurs d’exemple sont dans `.env.example`. Remplacez le secret et les identifiants selon votre environnement. Le fichier `.env` est ignoré par Git. L’API accepte `DATABASE_URL`, `SECRET_KEY`, `MODEL_PATH` et `CORS_ORIGINS`.

## Captures d’écran

À compléter après exécution de l’application.

## Améliorations possibles

- Authentification et rôles opérateur/superviseur.
- Déploiement d’un broker IoT réel avec gestion de certificats.
- Modèles évalués sur des données industrielles annotées et suivi de dérive.
- Export CSV, rapports planifiés et alertes externes.
