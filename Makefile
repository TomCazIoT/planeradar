SHELL := /bin/sh
COMPOSE := docker compose

.DEFAULT_GOAL := help

.PHONY: help env up down build ps logs shell dbshell migrate makemigrations \
	test-backend test-frontend lint-backend lint-frontend check config clean

help: ## Affiche cette aide
	@awk 'BEGIN {FS = ":.*##"; printf "Commandes AirTracker :\n\n"} /^[a-zA-Z_-]+:.*##/ {printf "  %-18s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

.env:
	@cp .env.example .env
	@secret=$$(openssl rand -hex 32); sed -i "s|^DJANGO_SECRET_KEY=.*|DJANGO_SECRET_KEY=$$secret|" .env
	@password=$$(openssl rand -hex 16); sed -i "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$$password|" .env
	@echo ".env créé avec des secrets générés."
	@echo "Les identifiants OpenSky seront à renseigner à la phase 3."

env: .env ## Crée .env avec des secrets aléatoires si absent

up: .env ## Construit et démarre tous les services
	docker compose up -d --build
	@echo "AirTracker démarré sur http://localhost:8090"

down: ## Arrête les services (les données sont conservées)
	docker compose down

build: ## Construit les images
	docker compose build

ps: ## Affiche l'état des services
	docker compose ps

logs: ## Suit les journaux de tous les services
	docker compose logs -f --tail=100

shell: ## Ouvre un shell Django dans le backend
	docker compose exec backend python manage.py shell

dbshell: ## Ouvre psql sur la base applicative
	docker compose exec db sh -c 'psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'

migrate: ## Applique les migrations Django
	docker compose exec backend python manage.py migrate

makemigrations: ## Crée les migrations Django
	docker compose exec backend python manage.py makemigrations

test-backend: .env ## Lance les tests backend dans les conteneurs
	docker compose run --rm backend pytest

test-frontend: ## Lance les tests frontend (Node 24 requis)
	cd frontend && npm ci && npm test

lint-backend: .env ## Vérifie le style et le lint Python
	docker compose run --rm backend sh -c "ruff check . && ruff format --check ."

lint-frontend: ## Vérifie le lint et le formatage TypeScript
	cd frontend && npm run lint && npm run format:check && npm run build

check: lint-backend test-backend lint-frontend test-frontend ## Lance tous les contrôles

config: .env ## Valide la configuration Docker Compose
	docker compose config -q
	@echo "Configuration Docker Compose valide."

clean: ## Supprime les artefacts locaux de test
	rm -rf backend/.pytest_cache backend/.ruff_cache frontend/coverage frontend/dist
