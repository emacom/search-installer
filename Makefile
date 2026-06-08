# Wygodne skróty do zarządzania środowiskiem lokalnym (Faza 0).
# Użycie:  make up | make down | make logs | make ps | make reset

COMPOSE := docker compose

.DEFAULT_GOAL := help

.PHONY: help up down logs ps reset health

help: ## Pokaż dostępne komendy
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

up: ## Wstań wszystkie serwisy w tle
	$(COMPOSE) up -d

down: ## Zatrzymaj serwisy (wolumeny zostają)
	$(COMPOSE) down

logs: ## Podążaj za logami wszystkich serwisów
	$(COMPOSE) logs -f --tail=100

ps: ## Status serwisów
	$(COMPOSE) ps

health: ## Sprawdź healthchecki
	@$(COMPOSE) ps --format 'table {{.Name}}\t{{.Status}}'

reset: ## UWAGA: zatrzymaj i SKASUJ wolumeny (czysty start)
	$(COMPOSE) down -v
