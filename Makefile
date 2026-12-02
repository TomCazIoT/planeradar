SHELL := /bin/sh
COMPOSE := docker compose

.DEFAULT_GOAL := help

.PHONY: help env up down build ps logs shell dbshell migrate makemigrations \
	test-backend test-frontend lint-backend lint-frontend check config pages clean

help: ## Affiche cette aide
	@awk 'BEGIN {FS = ":.*##"; printf "Commandes AirTracker :\n\n"} /^[a-zA-Z_-]+:.*##/ {printf "  %-18s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

.env:
	@cp .env.example .env
	@secret=$$(openssl rand -hex 32); sed -i "s|^DJANGO_SECRET_KEY=.*|DJANGO_SECRET_KEY=$$secret|" .env
	@password=$$(openssl rand -hex 16); sed -i "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$$password|" .env
	@admin_password=$$(openssl rand -hex 32); sed -i "s|^AIRTRACKER_ADMIN_PASSWORD=.*|AIRTRACKER_ADMIN_PASSWORD=$$admin_password|" .env
	@chmod 600 .env
	@echo ".env créé avec des secrets générés, dont le mot de passe admin."
	@echo "Les identifiants OpenSky seront à renseigner à la phase 3."

env: .env ## Crée ou complète .env avec des secrets aléatoires
	@if ! grep -q '^AIRTRACKER_ADMIN_USERNAME=.' .env; then \
		if grep -q '^AIRTRACKER_ADMIN_USERNAME=' .env; then \
			sed -i 's|^AIRTRACKER_ADMIN_USERNAME=.*|AIRTRACKER_ADMIN_USERNAME=admin|' .env; \
		else printf '\nAIRTRACKER_ADMIN_USERNAME=admin\n' >> .env; fi; \
	fi
	@if ! grep -q '^AIRTRACKER_ADMIN_EMAIL=.' .env; then \
		if grep -q '^AIRTRACKER_ADMIN_EMAIL=' .env; then \
			sed -i 's|^AIRTRACKER_ADMIN_EMAIL=.*|AIRTRACKER_ADMIN_EMAIL=admin@localhost|' .env; \
		else printf 'AIRTRACKER_ADMIN_EMAIL=admin@localhost\n' >> .env; fi; \
	fi
	@if ! grep -q '^AIRTRACKER_ADMIN_PASSWORD=.' .env; then \
		admin_password=$$(openssl rand -hex 32); \
		if grep -q '^AIRTRACKER_ADMIN_PASSWORD=' .env; then \
			sed -i "s|^AIRTRACKER_ADMIN_PASSWORD=.*|AIRTRACKER_ADMIN_PASSWORD=$$admin_password|" .env; \
		else printf 'AIRTRACKER_ADMIN_PASSWORD=%s\n' "$$admin_password" >> .env; fi; \
		echo "Mot de passe admin généré et enregistré dans .env."; \
	fi
	@chmod 600 .env

up: env ## Construit et démarre tous les services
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

makemigrations: .env ## Crée les migrations Django dans backend/ (code monté)
	docker compose build tests
	docker compose run --rm --no-deps --user "$$(id -u):$$(id -g)" \
		--volume "$(CURDIR)/backend:/app" --env RUFF_CACHE_DIR=/tmp/ruff \
		tests sh -c "python manage.py makemigrations && ruff format apps/*/migrations"

test-backend: .env ## Lance les tests backend (image de test, service tests)
	docker compose build tests
	docker compose run --rm tests

test-frontend: ## Lance les tests frontend (Node 24 requis)
	cd frontend && npm ci && npm test

lint-backend: .env ## Vérifie le style et le lint Python
	docker compose build tests
	docker compose run --rm --no-deps tests sh -c "ruff check . && ruff format --check ."

lint-frontend: ## Vérifie le lint et le formatage TypeScript
	cd frontend && npm run lint && npm run format:check && npm run build

check: lint-backend test-backend lint-frontend test-frontend ## Lance tous les contrôles

config: .env ## Valide la configuration Docker Compose
	docker compose config -q
	@echo "Configuration Docker Compose valide."

pages: ## Publie site/ sur la branche gh-pages (GitHub Pages depuis une branche)
	@if [ -n "$$(git status --porcelain -- site)" ]; then \
		echo "site/ contient des modifications non commitées : commitez-les d'abord."; \
		exit 1; \
	fi
	git subtree push --prefix site origin gh-pages
	@echo "Publié : https://tomcaziot.github.io/planeradar/ (quelques minutes de délai)"

clean: ## Supprime les artefacts locaux de test
	rm -rf backend/.pytest_cache backend/.ruff_cache frontend/coverage frontend/dist
