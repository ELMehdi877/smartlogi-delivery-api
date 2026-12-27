# SmartLogi Delivery API (SDMS)

API REST sécurisée de gestion de livraisons construite avec **FastAPI**, **SQLAlchemy 2** et **PostgreSQL 18**, intégrant l'authentification **JWT / Argon2id**, le contrôle d'accès par rôles (**RBAC**) et propriété (*ownership*), un suivi public sans compte pour les destinataires, un assistant IA connecté à un LLM local compatible OpenAI (`/v1/chat/completions`), une suite de **129 tests automatisés** (**95,25 %** de couverture) et un déploiement complet **Docker Compose**.

## Architecture

Le projet suit une architecture en **monolithe modulaire** (`Router -> Service -> Repository`) avec séparation stricte :
- **Aucune requête SQLAlchemy** dans les routers ou services.
- **Aucun `commit` / `rollback`** dans les repositories (transactions gérées dans la couche Service).
- **Aucun `HTTPException`** dans les routers (exceptions métier centralisées dans `app/core/exceptions.py`).
- **Sécurité à deux niveaux** : contrôle du rôle RBAC au niveau du **Router** (`Depends(require_roles(...))`) et contrôle de propriété / isolation des données au niveau du **Service**.

### Arborescence principale

```text
smartlogi-delivery-api/
├── alembic/
│   └── versions/
│       ├── 94cb7345ba69_create_initial_tables.py
│       └── 4a990dec02ad_create_users_table.py
├── app/
│   ├── core/
│   │   ├── config.py           # Settings Pydantic (.env)
│   │   ├── database.py         # Engine, SessionLocal, get_db, naming_convention
│   │   ├── exceptions.py       # Contrat uniforme d'erreurs (400/401/403/404/409/422/500/502)
│   │   ├── logging.py          # Configuration homogène des logs métier
│   │   ├── mixins.py           # TimestampMixin, UserMixin
│   │   ├── models.py           # Registre central des modèles SQLAlchemy
│   │   ├── pagination.py       # PageParams, PagedResponse
│   │   └── security.py         # Hashage Argon2id (pwdlib) & encodage/décodage JWT (PyJWT)
│   ├── modules/
│   │   ├── auth/               # Modèle Utilisateur, register/login/me/livreurs, RBAC Depends()
│   │   ├── chatbot/            # Assistant IA asynchrone (httpx) sans données personnelles
│   │   ├── clients/            # CRUD clients expéditeurs + recherche
│   │   ├── colis/              # CRUD, assignation, transitions statut, suivi & suivi public
│   │   ├── destinataires/      # CRUD destinataires + recherche
│   │   ├── historique/         # Consultation de l'historique des changements de statut
│   │   ├── livreurs/           # CRUD livreurs + filtre zone + recherche
│   │   └── zones/              # CRUD zones géographiques + recherche
│   └── main.py                 # Lifespan (bootstrap admin), CORS, security headers, routers
├── docs/
│   ├── diagramme_de_classes.drawio
│   └── rapport_couverture.txt  # Rapport terminal pytest-cov (livrable)
├── htmlcov/                    # Rapport HTML interactif pytest-cov (livrable)
├── tests/
│   ├── unit/                   # 31 tests unitaires isolés (repositories simulés, JWT, Argon2, mappers)
│   └── integration/            # 98 tests d'intégration PostgreSQL (auth, 401/403, isolation, cycle colis)
├── .coveragerc
├── .dockerignore
├── .env.example
├── Dockerfile
├── alembic.ini
├── docker-compose.yml
├── pytest.ini
├── requirements-dev.txt
└── requirements.txt
```

## Stack technique

- **Python** `3.13`
- **FastAPI** `0.168.1`, **Starlette** `1.10.0` & **Uvicorn** `0.57.0`
- **Sécurité** : **PyJWT** `2.15.1` (`HS256`) & **pwdlib[argon2]** `0.4.2` (`argon2-cffi==25.1.0`)
- **SQLAlchemy** `2.1.10`, **psycopg2-binary** `2.9.13` & **Alembic** `1.20.1`
- **PostgreSQL** `18` (`postgres:18-alpine`)
- **Pydantic** `2.14.4`, **pydantic-settings** `2.16.4`, **email-validator** `2.4.0`
- **httpx** `0.29.0` (client HTTP asynchrone vers le serveur LLM)
- **Qualité & tests** : **pytest** `9.2.0`, **pytest-cov** `7.1.0` (`coverage==7.18.1`)

## Déploiement et lancement

### Option A — Déploiement complet avec Docker Compose (Backend + Base de données)

1. Créer le fichier `.env` à partir du modèle et personnaliser `POSTGRES_PASSWORD`, `JWT_SECRET_KEY` (>= 32 caractères) et les identifiants du premier gestionnaire :

```powershell
Copy-Item .env.example .env
```

2. Construire et démarrer l'ensemble de la stack (`smartlogi-db` + `smartlogi-api`) :

```powershell
docker compose up -d --build
```

Au démarrage, le conteneur `smartlogi-api` (exécuté sous l'utilisateur non-root `appuser`) :
- attend que `smartlogi-db` soit `healthy` (`pg_isready`),
- exécute automatiquement `alembic upgrade head`,
- initialise le premier compte `GESTIONNAIRE` si `FIRST_ADMIN_EMAIL` et `FIRST_ADMIN_PASSWORD` sont renseignés,
- expose l'API sur `http://localhost:8000` (`/docs`, `/redoc`, `/health`).

### Option B — Développement local Python (`.venv` + PostgreSQL Docker)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env

docker compose up -d db
alembic upgrade head
uvicorn app.main:app --reload
```

### Variables d'environnement (`.env.example`)

| Variable | Rôle | Exemple / défaut |
| :--- | :--- | :--- |
| `APP_NAME` | Nom de l'application | `SmartLogi Delivery API` |
| `APP_ENV` | Environnement d'exécution | `development` |
| `DEBUG` | Mode debug FastAPI / echo SQL local (`false` forcé en conteneur) | `false` |
| `API_PORT` | Port hôte exposé pour le conteneur `smartlogi-api` | `8000` |
| `POSTGRES_USER` | Utilisateur PostgreSQL | `smartlogi` |
| `POSTGRES_PASSWORD` | Mot de passe PostgreSQL | `change_me` |
| `POSTGRES_DB` | Base PostgreSQL principale | `smartlogi_db` |
| `DATABASE_URL` | URL SQLAlchemy locale (port hôte `5433`) | `postgresql+psycopg2://smartlogi:change_me@localhost:5433/smartlogi_db` |
| `JWT_SECRET_KEY` | Clé secrète de signature JWT (minimum 32 caractères) | `change_me_with_a_32_bytes_minimum_random_secret_key` |
| `JWT_ALGORITHM` | Algorithme de signature JWT | `HS256` |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | Durée de vie de l'access token (minutes) | `30` |
| `CORS_ORIGINS` | Origines CORS autorisées (séparées par des virgules) | `http://localhost:3000,http://localhost:8000` |
| `FIRST_ADMIN_EMAIL` | Email du 1er compte `GESTIONNAIRE` créé au démarrage | `admin@smartlogi.ma` |
| `FIRST_ADMIN_PASSWORD` | Mot de passe initial du 1er `GESTIONNAIRE` (>= 8 car.) | `ChangeMeAdmin123!` |
| `CHATBOT_API_URL` | Endpoint compatible OpenAI `/v1/chat/completions` | `http://localhost:11434/v1/chat/completions` |
| `CHATBOT_API_KEY` | Clé Bearer optionnelle pour le service LLM | *(vide)* |
| `CHATBOT_MODEL` | Nom du modèle envoyé dans la requête LLM | *(ex. `qwen2.5-1.5b-instruct`)* |
| `CHATBOT_TIMEOUT_SECONDS` | Timeout HTTP du client chatbot (secondes) | `60` |

## Sécurité, Authentification JWT & RBAC

- **Authentification JWT** :
  - `POST /api/v1/auth/register` crée de manière transactionnelle le profil `ClientExpediteur` et son compte `Utilisateur` (`role = CLIENT_EXPEDITEUR`).
  - `POST /api/v1/auth/login` vérifie le mot de passe hashé en **Argon2id** et l'état `actif == true`, puis retourne un *access token* court contenant `sub` (ID utilisateur), `role`, `iat` et `exp`.
  - `GET /api/v1/auth/me` retourne le profil de l'utilisateur courant.
  - `POST /api/v1/auth/livreurs` permet à un `GESTIONNAIRE` de créer un profil `Livreur` et son compte `Utilisateur` (`role = LIVREUR`).
  - Dans Swagger UI (`/docs`), le bouton **Authorize** (`BearerAuth`) permet de renseigner directement le jeton JWT.
- **Durcissement HTTP** : `CORSMiddleware` restreint aux origines configurées + en-têtes systématiques `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` et `Referrer-Policy: strict-origin-when-cross-origin`.

### Matrice des permissions (RBAC Router & Ownership Service)

| Ressource / Opération | Public | `CLIENT_EXPEDITEUR` | `LIVREUR` | `GESTIONNAIRE` |
| :--- | :---: | :---: | :---: | :---: |
| `GET /health` | Oui | Oui | Oui | Oui |
| `POST /api/v1/chatbot/ask` | Oui | Oui | Oui | Oui |
| `GET /api/v1/public/colis/{id}/statut` | Oui *(3 champs non sensibles)* | Oui | Oui | Oui |
| `POST /api/v1/auth/register`, `POST /auth/login` | Oui | Oui | Oui | Oui |
| `GET /api/v1/auth/me` | `401` | Son profil | Son profil | Son profil |
| `POST /api/v1/auth/livreurs` | `401` | `403` | `403` | Oui |
| `GET /api/v1/zones`, `GET /zones/{id}` | `401` | Lecture | `403` | Complet |
| `POST/PATCH/DELETE /api/v1/zones*` | `401` | `403` | `403` | Complet |
| `GET`, `GET /{id}`, `POST /api/v1/destinataires` | `401` | Oui | `403` | Complet |
| `PATCH/DELETE /api/v1/destinataires/{id}` | `401` | `403` | `403` | Complet |
| `/api/v1/clients*`, `/api/v1/livreurs*`, `/api/v1/historique*` | `401` | `403` | `403` | Complet |
| `GET /api/v1/colis` | `401` | **Ses colis uniquement** | **Ses colis assignés** | Tous + tous filtres |
| `GET /api/v1/colis/{id}` (+ `/suivi`, `/historique`) | `401` | Propriétaire (`403` sinon) | Assigné (`403` sinon) | Tous |
| `POST /api/v1/colis` | `401` | Pour son propre `client_id` (`403` sinon) | `403` | Tous |
| `PATCH /api/v1/colis/{id}/statut` | `401` | `403` | Assigné (`403` sinon) | Tous |
| `PATCH /colis/{id}`, `PATCH /colis/{id}/assigner`, `DELETE /colis/{id}` | `401` | `403` | `403` | Oui |

### Suivi public destinataire (sans compte)

`GET /api/v1/public/colis/{colis_id}/statut` est accessible sans authentification et expose **exclusivement** le statut actuel, la date de dernière mise à jour et la ville de destination :

```json
{
  "statut": "COLLECTE",
  "updated_at": "2026-12-25T17:31:54.220061Z",
  "ville_destination": "Rabat"
}
```

## Cycle de vie des colis & Assistant IA

- **Progression linéaire stricte** : `CREE -> COLLECTE -> EN_STOCK -> EN_TRANSIT -> LIVRE` (chaque transition journalise automatiquement une entrée `HistoriqueLivraison`).
- **Affectation** : `PATCH /api/v1/colis/{colis_id}/assigner` interdit l'assignation si le colis est déjà `LIVRE` ou si la zone du livreur diffère de celle du colis.
- **Chatbot IA (`POST /api/v1/chatbot/ask`)** : accessible publiquement, interroge un serveur compatible OpenAI (`stream: false`) en injectant le contexte de suivi **sans aucune donnée personnelle** (ni email, ni téléphone, ni adresse).

## Pagination, tri, recherche et format d'erreur

- **Pagination & recherche** : `page >= 1`, `size` (`1..100`), `sort_by`, `order=asc|desc` et `search` sur `zones`, `clients`, `destinataires`, `livreurs` et `colis`.
- **Contrat d'erreur uniforme** : `{"code", "message", "details"}`

| Code HTTP | `code` | Cas typique |
| :---: | :--- | :--- |
| `400` | `BUSINESS_RULE_VIOLATION` | Tri invalide, champ non nullable à `null`, transition de statut ou zone incompatible |
| `401` | `UNAUTHORIZED` | Jeton Bearer absent, expiré, falsifié, identifiants incorrects ou compte désactivé (`WWW-Authenticate: Bearer`) |
| `403` | `FORBIDDEN` | Rôle RBAC non autorisé ou tentative d'accès au colis d'un autre client/livreur |
| `404` | `ENTITY_NOT_FOUND` | Ressource ou clé étrangère introuvable |
| `409` | `CONFLICT` | Doublon (nom de zone, email) ou suppression bloquée par contrainte `RESTRICT` |
| `422` | `VALIDATION_ERROR` | Payload JSON ou paramètre de requête invalide |
| `502` | `EXTERNAL_SERVICE_ERROR` | Chatbot non configuré, timeout, erreur réseau ou réponse LLM invalide |
| `500` | `INTERNAL_SERVER_ERROR` | Erreur serveur non gérée |

## Endpoints API (23 chemins / 38 opérations)

- **Opérations publiques (5)** : `GET /health`, `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `GET /api/v1/public/colis/{colis_id}/statut`, `POST /api/v1/chatbot/ask`.
- **Opérations protégées `BearerAuth` (33)** : `GET /api/v1/auth/me`, `POST /api/v1/auth/livreurs`, ainsi que l'ensemble des opérations CRUD et métier sur `/api/v1/zones`, `/api/v1/livreurs`, `/api/v1/clients`, `/api/v1/destinataires`, `/api/v1/colis` et `/api/v1/historique`.

## Tests automatisés & Couverture (`pytest` / `pytest-cov`)

La suite est séparée en deux niveaux complémentaires (**129 tests au total**) :
- **`tests/unit/` (31 tests, 0 appel base de données)** : repositories simulés (`MagicMock`), hashage Argon2id, validation JWT (valide, expiré, signature/secret falsifiés, claims invalides), mappers des modules et logique complète de la couche Service (**89 % de couverture sur les services uniquement via les tests unitaires**).
- **`tests/integration/` (98 tests sur PostgreSQL `smartlogi_db_test`)** : transactions isolées par savepoint, flux `register -> login -> /auth/me -> route protégée`, cas `401` et `403`, isolation stricte entre clients et entre livreurs, cycle complet multi-acteurs d'un colis (`CREE -> LIVRE`), pagination/filtres/recherche, accès public destinataire et chatbot (`httpx.MockTransport`).

```powershell
# Exécuter uniquement les tests unitaires (sans base de données)
pytest tests/unit -v

# Exécuter uniquement les tests d'intégration (nécessite smartlogi-db sur 5433)
pytest tests/integration -v

# Exécuter toute la suite avec contrôle de couverture (>= 80 %) et rapport HTML
pytest --cov=app --cov-report=term-missing --cov-report=html --cov-fail-under=80
```

### Livrables de couverture inclus

- **Couverture totale mesurée** : **`95.25 %`** (`1979` instructions, chaque service entre `84 %` et `100 %`).
- **Rapport terminal** : `docs/rapport_couverture.txt`
- **Rapport HTML interactif** : `htmlcov/index.html`
