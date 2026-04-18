COMPOSE = docker compose

.PHONY: build up down restart logs api-logs worker-logs shell api-shell worker-shell \
	db-shell migrate db-create db-drop db-recreate test clean

build:
	$(COMPOSE) build

up:
	$(COMPOSE) up -d db redis
	$(COMPOSE) run --rm migrate
	$(COMPOSE) up -d api worker

down:
	$(COMPOSE) down

restart: down up

logs:
	$(COMPOSE) logs -f api worker db redis

api-logs:
	$(COMPOSE) logs -f api

worker-logs:
	$(COMPOSE) logs -f worker

shell:
	$(COMPOSE) exec api /bin/sh

api-shell:
	$(COMPOSE) exec api /bin/sh

worker-shell:
	$(COMPOSE) exec worker /bin/sh

db-shell:
	$(COMPOSE) exec db psql -U $(DB_USER) -d $(DB_NAME)

db-create:
	$(COMPOSE) run --rm api python3 -m app.cli create

db-drop:
	$(COMPOSE) run --rm api python3 -m app.cli drop

db-recreate:
	$(COMPOSE) run --rm api python3 -m app.cli recreate
	$(COMPOSE) run --rm api python3 -m app.cli migration

migrate:
	$(COMPOSE) run --rm migrate

test:
	python3 -m pytest

clean:
	$(COMPOSE) down -v
