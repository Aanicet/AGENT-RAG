# Ceiba RAG Agent

Agent IA d'entreprise (RAG — Retrieval-Augmented Generation) qui répond aux questions des utilisateurs en s'appuyant exclusivement sur leur propre base documentaire. Upload de documents (PDF, DOCX, PPTX, XLSX, CSV, TXT, MD, HTML — y compris PDF scannés via OCR), indexation vectorielle, recherche sémantique, chat avec citations des sources, export des conversations, gestion des utilisateurs.

## Sommaire

- [Fonctionnalités](#fonctionnalités)
- [Architecture](#architecture)
- [Stack technique](#stack-technique)
- [Prérequis](#prérequis)
- [Installation (développement local)](#installation-développement-local)
- [Configuration (.env)](#configuration-env)
- [Lancement en développement](#lancement-en-développement)
- [Commandes Docker](#commandes-docker)
- [Commandes de migration](#commandes-de-migration)
- [Commandes de test](#commandes-de-test)
- [Déploiement en production](#déploiement-en-production)
- [Structure du projet](#structure-du-projet)
- [FAQ / Résolution des problèmes](#faq--résolution-des-problèmes)

---

## Fonctionnalités

**Authentification & utilisateurs**
- JWT (access + refresh token), rôles admin/utilisateur, hash bcrypt
- Gestion complète des utilisateurs (créer, modifier, désactiver, réinitialiser mot de passe, supprimer)
- Journal des connexions

**Documents**
- Upload par glisser-déposer, formats : PDF, DOCX, PPTX, XLSX, CSV, TXT, MD, HTML
- OCR automatique pour les PDF scannés (Tesseract + correction de rotation)
- Indexation asynchrone (Celery + Redis) — l'upload répond immédiatement, l'indexation se fait en arrière-plan
- Versionning (un nouvel upload du même nom de fichier crée une nouvelle version liée)
- Aperçu du contenu extrait, téléchargement, réindexation, suppression

**Recherche & Chat (RAG)**
- Recherche sémantique (embeddings multilingues) sur ChromaDB
- Réponses strictement basées sur les documents, avec citation systématique de la source (nom + page)
- Repli explicite : *"Je ne trouve aucune information dans votre base documentaire."*
- Historique de conversation, titres automatiques, favoris
- Export des conversations en Markdown, Word (.docx) et PDF
- **Deux fournisseurs LLM interchangeables** : Claude (Anthropic) et Groq (Llama, GPT-OSS, Kimi) — architecture en abstraction (`LLMProvider`) permettant d'ajouter OpenAI/Gemini/Mistral/Ollama sans modifier le reste du code

**Administration**
- Tableau de bord : nombre de documents/utilisateurs/questions, temps de réponse moyen, coût API estimé, documents les plus utilisés

**Qualité & infrastructure**
- API REST documentée (Swagger `/docs`, ReDoc `/redoc`)
- Migrations Alembic
- Logs structurés JSON (Loguru) avec rotation
- Rate limiting (Redis)
- Suite de tests automatisés (pytest)
- Dockerfiles + docker-compose (dev et production) + Nginx (reverse proxy, HTTPS-ready)

---

## Architecture

```
                        ┌──────────────┐
                        │    Nginx     │  (reverse proxy, HTTPS-ready)
                        └──────┬───────┘
                    ┌──────────┴──────────┐
                    ▼                     ▼
            ┌───────────────┐     ┌───────────────┐
            │   Streamlit   │     │    FastAPI     │
            │   (frontend)  │────▶│   (backend)    │
            └───────────────┘     └───────┬────────┘
                                           │
                ┌──────────────┬──────────┼──────────────┬───────────────┐
                ▼              ▼          ▼               ▼               ▼
          ┌──────────┐  ┌───────────┐ ┌────────┐  ┌──────────────┐ ┌────────────┐
          │PostgreSQL│  │  ChromaDB │ │ Redis  │  │Celery worker │ │Claude/Groq │
          │ (données)│  │ (vecteurs)│ │(broker)│◀─┤ (indexation) │ │   (LLM)    │
          └──────────┘  └───────────┘ └────────┘  └──────────────┘ └────────────┘
```

Couches applicatives (backend) : `routers` (API) → `services` (logique métier) → `repositories` (accès données) → `models` (SQLAlchemy) — avec injection de dépendances FastAPI et une abstraction `LLMProvider` découplant le reste du code du fournisseur d'IA choisi.

---

## Stack technique

Python 3.12 · FastAPI · Streamlit · PostgreSQL · SQLAlchemy · Alembic · ChromaDB · Sentence-Transformers · Anthropic Claude / Groq · JWT · Docker · Nginx · PyMuPDF · python-docx/pptx/openpyxl · Tesseract OCR · Redis · Celery · Loguru · Pydantic v2 · pytest

---

## Prérequis

- **Docker Desktop** (ou Docker Engine + Docker Compose v2) — requis pour toutes les méthodes de lancement décrites ci-dessous
- **Python 3.12** — uniquement si vous voulez lancer le backend/frontend hors Docker
- Une clé API **Anthropic** (`sk-ant-...`) et/ou **Groq** (`gsk_...`) — au moins une des deux
- (Optionnel, dev local hors Docker) **Tesseract OCR** et **Poppler** installés sur la machine pour l'OCR des PDF scannés

---

## Installation (développement local)

Cette méthode lance Postgres/Redis en conteneurs, et le backend/frontend/worker directement sur la machine (rechargement à chaud, débogage facile).

### 1. Cloner et configurer

```sh
cd "AGENT RAG"
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
```

Éditez `backend/.env` et renseignez au minimum :
- `ANTHROPIC_API_KEY` et/ou `GROQ_API_KEY`
- `SECRET_KEY` et `JWT_SECRET_KEY` (chaînes aléatoires — ne gardez pas les valeurs par défaut en production)

### 2. Créer l'environnement Python

```sh
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate

pip install -r backend/requirements.txt
pip install -r frontend/requirements.txt
```

### 3. Démarrer Postgres + Redis

```sh
docker compose up -d postgres redis
```

### 4. Appliquer les migrations

```sh
cd backend
alembic upgrade head
```

### 5. Créer le compte administrateur

```sh
python scripts/create_admin.py --email admin@votre-domaine.com --password VotreMotDePasse123! --name "Administrateur"
```

### 6. Lancer les services

Dans trois terminaux séparés (depuis `backend/`, sauf le dernier depuis `frontend/`) :

```sh
# Terminal 1 — API
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 — worker d'indexation asynchrone
celery -A app.core.celery_app worker --loglevel=info --pool=solo   # --pool=solo requis sur Windows

# Terminal 3 (depuis frontend/) — interface web
streamlit run app.py --server.port 8501
```

Accès :
- Interface : http://localhost:8501
- API + Swagger : http://localhost:8000/docs

---

## Configuration (.env)

Toutes les variables sont documentées dans `backend/.env.example`. Points clés :

| Variable | Rôle |
|---|---|
| `DATABASE_URL` | Connexion PostgreSQL |
| `JWT_SECRET_KEY`, `SECRET_KEY` | Secrets — **à régénérer** avant toute mise en production |
| `ANTHROPIC_API_KEY` / `GROQ_API_KEY` | Clés des fournisseurs LLM (au moins une requise) |
| `DEFAULT_LLM_MODEL` | Modèle utilisé par défaut (ex. `llama-3.3-70b-versatile`, `claude-opus-4-8`) |
| `CHROMA_MODE` | `persistent` (dev, embarqué) ou `http` (prod, serveur ChromaDB dédié) |
| `MAX_UPLOAD_SIZE_MB` | Taille maximale des fichiers uploadés |
| `OCR_LANGUAGES` | Langues Tesseract pour l'OCR (ex. `fra+eng`) |

---

## Lancement en développement

Voir [Installation](#installation-développement-local) ci-dessus. Pour relancer après un redémarrage :

```sh
docker compose up -d postgres redis
# puis, dans backend/ et frontend/ respectivement :
uvicorn app.main:app --host 127.0.0.1 --port 8000
celery -A app.core.celery_app worker --loglevel=info --pool=solo
streamlit run app.py --server.port 8501
```

---

## Commandes Docker

### Développement (Postgres + Redis uniquement)

```sh
docker compose up -d postgres redis      # démarrer
docker compose down                      # arrêter
docker compose logs -f postgres          # logs
```

### Production (stack complète)

```sh
# Construire les images
docker compose -f docker-compose.prod.yml build

# Démarrer toute la stack (Postgres, Redis, ChromaDB, migrations, backend,
# worker Celery, frontend, Nginx)
docker compose -f docker-compose.prod.yml up -d

# Statut des services
docker compose -f docker-compose.prod.yml ps

# Logs d'un service
docker compose -f docker-compose.prod.yml logs -f backend

# Créer l'administrateur (une fois la stack démarrée)
docker exec rag_backend python scripts/create_admin.py \
  --email admin@votre-domaine.com --password VotreMotDePasse123! --name "Administrateur"

# Arrêter
docker compose -f docker-compose.prod.yml down

# Arrêter et supprimer les volumes (⚠️ perte de données)
docker compose -f docker-compose.prod.yml down -v
```

Accès une fois démarré : **http://localhost** (ou votre domaine).

---

## Commandes de migration

```sh
cd backend

# Appliquer toutes les migrations
alembic upgrade head

# Revenir en arrière d'une révision
alembic downgrade -1

# Créer une nouvelle migration après modification des modèles
alembic revision --autogenerate -m "description du changement"

# Historique des migrations
alembic history
```

En production (conteneurisé), les migrations sont appliquées automatiquement par le service `migrate` au démarrage (`docker-compose.prod.yml`) ; pour les relancer manuellement :

```sh
docker compose -f docker-compose.prod.yml run --rm migrate
```

---

## Commandes de test

```sh
cd backend
pip install -r requirements-dev.txt

# Lancer toute la suite
pytest

# Avec couverture de code
pytest --cov=app --cov-report=term-missing

# Un seul fichier
pytest tests/test_chat.py -v
```

Les tests créent et utilisent une base `rag_test_db` dédiée sur le même serveur PostgreSQL (aucun risque pour les données de développement), et utilisent une collection ChromaDB isolée (`test_documents_pytest`, nettoyée après chaque test). Les appels LLM sont simulés (stub) pour rester rapides, gratuits et déterministes.

---

## Déploiement en production

### 1. Préparer le serveur (Ubuntu / VPS / cloud)

```sh
# Installer Docker
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER

# Cloner le projet sur le serveur, puis configurer
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
nano backend/.env   # renseigner les clés API, secrets, et adapter CORS_ORIGINS
```

**Impératif avant mise en production** : générer des valeurs aléatoires fortes pour `SECRET_KEY` et `JWT_SECRET_KEY` (ex. `openssl rand -hex 32`), et ne jamais réutiliser les valeurs par défaut du dépôt.

### 2. Démarrer la stack

```sh
docker compose -f docker-compose.prod.yml build
docker compose -f docker-compose.prod.yml up -d
docker exec rag_backend python scripts/create_admin.py --email admin@... --password ... --name "Admin"
```

### 3. Activer HTTPS

```sh
# Certificats Let's Encrypt (certbot doit être installé sur l'hôte)
sudo certbot certonly --standalone -d votre-domaine.com
cp /etc/letsencrypt/live/votre-domaine.com/fullchain.pem nginx/ssl/
cp /etc/letsencrypt/live/votre-domaine.com/privkey.pem nginx/ssl/
```

Puis décommentez le bloc `server { listen 443 ssl; ... }` dans `nginx/nginx.conf` (remplacez `your-domain.example.com` par votre domaine) et redémarrez Nginx :

```sh
docker compose -f docker-compose.prod.yml restart nginx
```

Renouvellement automatique du certificat : ajoutez une tâche cron `certbot renew` qui recopie les fichiers dans `nginx/ssl/` et relance Nginx.

### 4. Déploiement cloud (AWS / Azure / Google Cloud / cPanel)

- **AWS / Azure / GCP** : provisionnez une VM (EC2, Azure VM, Compute Engine) avec Docker installé, ouvrez les ports 80/443, et suivez les étapes 1-3 ci-dessus. Pour une base de données managée, remplacez le service `postgres` par une instance RDS/Azure Database/Cloud SQL en ajustant `DATABASE_URL`.
- **cPanel** : la plupart des hébergements cPanel ne supportent pas Docker nativement. Si votre hébergeur propose "Docker Manager" ou un accès SSH avec Docker, les mêmes étapes s'appliquent. Sinon, cPanel n'est pas recommandé pour cette architecture multi-conteneurs (Postgres, Redis, ChromaDB, Celery) — préférez un VPS avec accès root.

### 5. Sauvegarde et restauration

```sh
# Sauvegarde de la base de données
docker exec rag_postgres pg_dump -U rag_user rag_db > backup_$(date +%Y%m%d).sql

# Sauvegarde des documents uploadés
docker run --rm -v agentrag_uploads_data:/data -v $(pwd):/backup alpine \
  tar czf /backup/uploads_backup_$(date +%Y%m%d).tar.gz -C /data .

# Restauration de la base de données
cat backup_20260101.sql | docker exec -i rag_postgres psql -U rag_user rag_db

# Restauration des documents
docker run --rm -v agentrag_uploads_data:/data -v $(pwd):/backup alpine \
  tar xzf /backup/uploads_backup_20260101.tar.gz -C /data
```

---

## Structure du projet

```
AGENT RAG/
├── backend/
│   ├── app/
│   │   ├── core/          # config, sécurité, logging, exceptions, Celery
│   │   ├── db/            # session SQLAlchemy, types
│   │   ├── models/        # modèles SQLAlchemy
│   │   ├── schemas/       # schémas Pydantic
│   │   ├── repositories/  # accès aux données
│   │   ├── services/      # logique métier (RAG, documents, LLM, export...)
│   │   ├── routers/       # endpoints FastAPI
│   │   ├── middleware/    # rate limiting
│   │   ├── tasks/         # tâches Celery
│   │   └── utils/         # utilitaires (fichiers, chunking)
│   ├── alembic/           # migrations
│   ├── scripts/           # create_admin.py
│   ├── tests/             # suite pytest
│   ├── Dockerfile
│   └── requirements*.txt
├── frontend/
│   ├── app.py             # page de connexion + tableau de bord
│   ├── pages/              # Documents, Chat, Admin
│   ├── utils/api_client.py
│   └── Dockerfile
├── nginx/
│   ├── nginx.conf
│   └── ssl/                # certificats TLS (non versionnés)
├── docker-compose.yml       # dev : Postgres + Redis uniquement
├── docker-compose.prod.yml  # production : stack complète
└── storage/, logs/          # données locales (dev)
```

---

## FAQ / Résolution des problèmes

**"Je ne trouve aucune information dans votre base documentaire" pour une question qui devrait avoir une réponse**
Vérifiez que le document est bien indexé (statut `indexed`, page Documents) et que le worker Celery tourne (`docker compose -f docker-compose.prod.yml logs celery_worker` ou le terminal du worker en dev).

**L'upload reste bloqué sur "pending"**
Le worker Celery n'est pas démarré, ou n'arrive pas à joindre Redis/ChromaDB. Vérifiez `celery -A app.core.celery_app worker --loglevel=info` (dev) ou `docker compose -f docker-compose.prod.yml logs celery_worker` (prod).

**Erreur "Invalid Anthropic API key" / "Invalid Groq API key"**
Vérifiez `ANTHROPIC_API_KEY` / `GROQ_API_KEY` dans `backend/.env`, puis redémarrez le backend et le worker (les variables d'environnement sont lues au démarrage).

**OCR ne fonctionne pas / texte scanné non extrait**
En dev local hors Docker, vérifiez que Tesseract et Poppler sont installés et dans le `PATH` (`tesseract --version`, `pdftoppm -v`). En Docker, ils sont installés automatiquement dans l'image backend.

**`alembic upgrade head` échoue avec une erreur de connexion**
Vérifiez que Postgres est démarré et que `DATABASE_URL` dans `.env` pointe vers le bon hôte (`localhost` en dev hors Docker, `postgres` à l'intérieur des conteneurs).

**Rate limit atteint trop vite**
Ajustez `requests_per_minute` dans `app/middleware/rate_limit.py` (`RateLimitMiddleware`).

**Emails de test/démo rejetés ("special-use or reserved name")**
La validation d'email (`email-validator`) rejette les domaines réservés (`.local`, `.test`, `.example`, `.invalid`). Utilisez un domaine valide même fictif (ex. `@votredomaine.com`) pour les comptes de démonstration.
# AGENT-RAG
