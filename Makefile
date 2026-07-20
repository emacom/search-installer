# Wygodne skróty do zarządzania środowiskiem lokalnym (Faza 0).
# Użycie:  make up | make down | make logs | make ps | make reset

COMPOSE := docker compose

.DEFAULT_GOAL := help

.PHONY: help build up down logs ps reset health meili-setup meili-show eval verify-isolation

help: ## Pokaż dostępne komendy
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

build: ## Zbuduj obrazy serwisów (vectorizer eksportuje model do ONNX)
	$(COMPOSE) build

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

meili-setup: ## Skonfiguruj indeks Meilisearch (Faza 1)
	python3 engine/meili/setup_index.py

meili-show: ## Pokaż aktualne ustawienia indeksu
	python3 engine/meili/setup_index.py --show

eval: ## Ewaluacja jakości: hybrid vs keyword na zapytaniach PL
	python3 engine/eval/run_eval.py

verify-isolation: ## Weryfikacja izolacji multi-merchant (Faza 2): klucz A nie widzi danych B
	python3 engine/verify_isolation.py

reset: ## UWAGA: zatrzymaj i SKASUJ wolumeny (czysty start)
	$(COMPOSE) down -v
