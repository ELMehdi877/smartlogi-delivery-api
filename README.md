# SmartLogi Delivery API (SDMS)

API REST de gestion de livraisons construite avec **FastAPI**, **SQLAlchemy 2** et **PostgreSQL**, intégrant le suivi de colis et un assistant IA connecté à un modèle de langage local compatible OpenAI (`/v1/chat/completions`).

## Architecture

Le projet suit une architecture en **monolithe modulaire** (`Router -> Service -> Repository`) avec séparation explicite des schémas Pydantic, modèles SQLAlchemy et mappers :

- `app/core/` : configuration (`.env`), session PostgreSQL, exceptions métier centralisées, logging, mixins, pagination et agrégation des modèles pour Alembic.
- `app/modules/` : 7 modules métier (`zones`, `livreurs`, `clients`, `destinataires`, `colis`, `historique`, `chatbot`).
- `docs/diagramme_de_classes.drawio` : diagramme de classes du domaine.
- `tests/` : suite d'intégration `pytest` (81 tests couvrant les 7 modules, avec appels HTTP mockés pour le chatbot via `httpx.MockTransport`).

### Arborescence principale

```text
smartlogi-delivery-api/
├── alembic/
│   └── versions/
│       └── 94cb7345ba69_create_initial_tables.py
├── app/
│   ├── core/
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── exceptions.py
│   │   ├── logging.py
│   │   ├── mixins.py
│   │   ├── models.py
│   │   └── pagination.py
│   ├── modules/
│   │   ├── chatbot/        # router, schemas, service (client httpx async)
│   │   ├── clients/        # CRUD expéditeurs + recherche
│   │   ├── colis/          # CRUD, assignation, transitions statut, suivi
│   │   ├── destinataires/  # CRUD destinataires + recherche
│   │   ├── historique/     # consultation de l'historique des statuts
│   │   ├── livreurs/       # CRUD livreurs + filtre zone + recherche
│   │   └── zones/          # CRUD zones + recherche
│   └── main.py
├── docs/
│   └── diagramme_de_classes.drawio
├── tests/
├── .env.example
├── alembic.ini
├── docker-compose.yml
├── pytest.ini
├── requirements-dev.txt
└── requirements.txt
```

## Stack technique

- **Python** 3.13
- **FastAPI** `0.168.1` & **Uvicorn** `0.57.0`
- **SQLAlchemy** `2.1.10` & **psycopg2-binary** `2.9.13`
- **PostgreSQL** `18` (`postgres:18-alpine` via Docker Compose)
- **Alembic** `1.20.1`
- **Pydantic** `2.14.4`, **pydantic-settings** `2.16.4`, **email-validator** `2.4.0`
- **httpx** `0.29.0` (appels asynchrones vers le serveur LLM)
- **pytest** `9.2.0` (`requirements-dev.txt`)

## Installation et lancement

### 1. Environnement Python

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

*(Pour une installation sans `pytest`, utiliser `pip install -r requirements.txt`.)*

### 2. Configuration `.env`

Copier `.env.example` vers `.env` et renseigner les identifiants PostgreSQL :

```powershell
Copy-Item .env.example .env
```

Variables principales :

| Variable | Rôle | Exemple / défaut (`.env.example`) |
| :--- | :--- | :--- |
| `APP_NAME` | Nom affiché dans OpenAPI et les logs | `SmartLogi Delivery API` |
| `APP_ENV` | Environnement d'exécution | `development` |
| `DEBUG` | Mode debug FastAPI | `true` |
| `POSTGRES_USER` | Utilisateur PostgreSQL (Docker) | `smartlogi` |
| `POSTGRES_PASSWORD` | Mot de passe PostgreSQL (Docker) | `change_me` |
| `POSTGRES_DB` | Nom de la base PostgreSQL (Docker) | `smartlogi_db` |
| `POSTGRES_PORT` | Port interne PostgreSQL | `5432` |
| `DATABASE_URL` | URL SQLAlchemy (port hôte `5433` exposé par Compose) | `postgresql+psycopg2://smartlogi:change_me@localhost:5433/smartlogi_db` |
| `CHATBOT_API_URL` | Endpoint compatible OpenAI `/v1/chat/completions` | `http://localhost:11434/v1/chat/completions` |
| `CHATBOT_API_KEY` | Clé Bearer optionnelle (inutile en local sans auth) | *(vide)* |
| `CHATBOT_MODEL` | Identifiant du modèle transmis dans le payload | *(à renseigner)* |
| `CHATBOT_TIMEOUT_SECONDS` | Timeout HTTP (`> 0`, en secondes) | `60` |

### 3. Base de données PostgreSQL et migrations Alembic

`docker-compose.yml` démarre le conteneur `smartlogi-db` (`postgres:18-alpine`) exposé sur `localhost:5433`.

```powershell
docker compose up -d
alembic upgrade head
```

### 4. Démarrer l'API

```powershell
uvicorn app.main:app --reload
```

- Documentation Swagger UI : `http://127.0.0.1:8000/docs`
- Documentation ReDoc : `http://127.0.0.1:8000/redoc`
- Health check : `http://127.0.0.1:8000/health`

## Assistant IA (Chatbot local)

L'endpoint `POST /api/v1/chatbot/ask` appelle une API compatible OpenAI `POST /v1/chat/completions` en mode non-streaming (`"stream": false`).

- Si `CHATBOT_API_KEY` est renseigné, l'en-tête `Authorization: Bearer <clé>` est ajouté.
- Si `colis_id` est fourni, le service injecte les informations de suivi (`ColisService.get_suivi`) et l'historique chronologique **sans transmettre de données personnelles** (emails, téléphones, adresses).
- En environnement local **CPU uniquement** (testé sur `http://127.0.0.1:8001/v1/chat/completions` avec `Qwen/Qwen2.5-1.5B-Instruct`), il est recommandé d'augmenter `CHATBOT_TIMEOUT_SECONDS` (ex. `120` s ou plus selon le CPU et `max_tokens`). Le modèle de base est recommandé à la place de l'adaptateur `qwen2.5-1.5b-ecommerce-qlora` (fine-tuné sur Bitext), qui peut générer des placeholders `{{...}}` sur les réponses avec suivi.

Exemple de requête :

```json
{
  "message": "Quel est le statut actuel de mon colis et quelle est la prochaine étape ?",
  "colis_id": 1
}
```

## Cycle de vie des colis

Les statuts suivent une progression linéaire stricte, chaque transition créant une entrée dans `historique` :

```text
CREE -> COLLECTE -> EN_STOCK -> EN_TRANSIT -> LIVRE
```

- `PATCH /api/v1/colis/{colis_id}/assigner` vérifie que le colis n'est pas déjà `LIVRE` et que le livreur appartient à la même zone.
- `GET /api/v1/colis/{colis_id}/suivi` retourne une vue destinataire épurée avec l'historique ordonné.

## Pagination, tri, recherche et erreurs

### Paramètres de pagination (`GET` sur les listes)

- `page` : numéro de page (défaut `1`, `>= 1`)
- `size` : éléments par page (défaut `20`, entre `1` et `100`)
- `sort_by` : champ de tri autorisé (erreur `400` si invalide)
- `order` : `asc` (défaut) ou `desc`
- `search` : recherche par mot-clé sur les listes `zones`, `clients`, `destinataires`, `livreurs` et `colis`

Structure de réponse paginée :

```json
{
  "items": [],
  "total": 0,
  "page": 1,
  "size": 20,
  "total_pages": 0
}
```

### Format uniforme des erreurs

```json
{
  "code": "ENTITY_NOT_FOUND",
  "message": "Colis avec l'id 999 introuvable",
  "details": null
}
```

| Code HTTP | `code` | Cas typique |
| :---: | :--- | :--- |
| `400` | `BUSINESS_RULE_VIOLATION` | Tri invalide, champ non nullable à `null`, transition de statut ou zone incompatible |
| `404` | `ENTITY_NOT_FOUND` | Ressource ou clé étrangère introuvable |
| `409` | `CONFLICT` | Doublon (nom de zone, email) ou suppression bloquée par contrainte `RESTRICT` |
| `422` | `VALIDATION_ERROR` | Payload ou paramètre de requête invalide |
| `502` | `EXTERNAL_SERVICE_ERROR` | Chatbot non configuré, timeout, erreur réseau ou réponse LLM invalide |
| `500` | `INTERNAL_SERVER_ERROR` | Erreur serveur non gérée |

## Endpoints API (18 chemins / 33 opérations)

| Tag | Méthode | Chemin | Codes HTTP documentés | Description |
| :--- | :--- | :--- | :--- | :--- |
| Health | `GET` | `/health` | `200` | Vérifier l'état de santé de l'API |
| Zones | `GET` | `/api/v1/zones` | `200, 400, 422` | Lister les zones (`search`, pagination, tri) |
| Zones | `POST` | `/api/v1/zones` | `201, 409, 422` | Créer une zone |
| Zones | `GET` | `/api/v1/zones/{zone_id}` | `200, 404, 422` | Récupérer une zone |
| Zones | `PATCH` | `/api/v1/zones/{zone_id}` | `200, 400, 404, 409, 422` | Mettre à jour partiellement une zone |
| Zones | `DELETE` | `/api/v1/zones/{zone_id}` | `204, 404, 409, 422` | Supprimer une zone |
| Livreurs | `GET` | `/api/v1/livreurs` | `200, 400, 422` | Lister les livreurs (`zone_id`, `search`) |
| Livreurs | `POST` | `/api/v1/livreurs` | `201, 404, 409, 422` | Créer un livreur |
| Livreurs | `GET` | `/api/v1/livreurs/{livreur_id}` | `200, 404, 422` | Récupérer un livreur |
| Livreurs | `PATCH` | `/api/v1/livreurs/{livreur_id}` | `200, 400, 404, 409, 422` | Mettre à jour partiellement un livreur |
| Livreurs | `DELETE` | `/api/v1/livreurs/{livreur_id}` | `204, 404, 409, 422` | Supprimer un livreur |
| Clients | `GET` | `/api/v1/clients` | `200, 400, 422` | Lister les clients expéditeurs (`search`) |
| Clients | `POST` | `/api/v1/clients` | `201, 409, 422` | Créer un client expéditeur |
| Clients | `GET` | `/api/v1/clients/{client_id}` | `200, 404, 422` | Récupérer un client expéditeur |
| Clients | `PATCH` | `/api/v1/clients/{client_id}` | `200, 400, 404, 409, 422` | Mettre à jour partiellement un client |
| Clients | `DELETE` | `/api/v1/clients/{client_id}` | `204, 404, 409, 422` | Supprimer un client expéditeur |
| Destinataires | `GET` | `/api/v1/destinataires` | `200, 400, 422` | Lister les destinataires (`search`) |
| Destinataires | `POST` | `/api/v1/destinataires` | `201, 409, 422` | Créer un destinataire |
| Destinataires | `GET` | `/api/v1/destinataires/{destinataire_id}` | `200, 404, 422` | Récupérer un destinataire |
| Destinataires | `PATCH` | `/api/v1/destinataires/{destinataire_id}` | `200, 400, 404, 409, 422` | Mettre à jour partiellement un destinataire |
| Destinataires | `DELETE` | `/api/v1/destinataires/{destinataire_id}` | `204, 404, 409, 422` | Supprimer un destinataire |
| Colis | `GET` | `/api/v1/colis` | `200, 400, 422` | Lister les colis (filtres multiples + `search`) |
| Colis | `POST` | `/api/v1/colis` | `201, 404, 422` | Créer un colis (statut initial `CREE`) |
| Colis | `GET` | `/api/v1/colis/{colis_id}` | `200, 404, 422` | Récupérer un colis |
| Colis | `PATCH` | `/api/v1/colis/{colis_id}` | `200, 400, 404, 422` | Mettre à jour un colis (hors statut) |
| Colis | `DELETE` | `/api/v1/colis/{colis_id}` | `204, 404, 422` | Supprimer un colis (cascade sur `historique`) |
| Colis | `PATCH` | `/api/v1/colis/{colis_id}/statut` | `200, 400, 404, 422` | Changer le statut et journaliser l'historique |
| Colis | `PATCH` | `/api/v1/colis/{colis_id}/assigner` | `200, 400, 404, 422` | Assigner un livreur de la même zone |
| Colis | `GET` | `/api/v1/colis/{colis_id}/suivi` | `200, 404, 422` | Suivi simplifié (vue destinataire) |
| Colis | `GET` | `/api/v1/colis/{colis_id}/historique` | `200, 400, 404, 422` | Historique paginé d'un colis |
| Historique | `GET` | `/api/v1/historique` | `200, 400, 422` | Lister l'historique (`colis_id`, `statut_colis`) |
| Historique | `GET` | `/api/v1/historique/{historique_id}` | `200, 404, 422` | Récupérer une entrée d'historique |
| Chatbot | `POST` | `/api/v1/chatbot/ask` | `200, 404, 422, 502` | Interroger l'assistant IA SmartLogi |

## Tests

```powershell
pytest -v
```

La suite comprend **81 tests** d'intégration exécutés sur PostgreSQL (avec transport HTTP mocké pour `chatbot`). Un avertissement `StarletteDeprecationWarning` concernant l'usage de `httpx` avec `starlette.testclient` peut apparaître sans bloquer l'exécution.
