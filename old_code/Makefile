# Wygodne skróty do zarządzania środowiskiem lokalnym.
# Użycie:  make up | make down | make logs | make ps | make reset

COMPOSE := docker compose

.DEFAULT_GOAL := help

.PHONY: help build up down logs ps reset health meili-setup meili-show eval verify-isolation bench lint

help: ## Pokaż dostępne komendy
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

build: ## Zbuduj obraz search-core (stage builder eksportuje model do ONNX)
	$(COMPOSE) build

up: ## Wstań wszystkie serwisy w tle (gateway + embed + worker + Meili/Redis/PG)
	$(COMPOSE) up -d

down: ## Zatrzymaj serwisy (wolumeny zostają)
	$(COMPOSE) down

logs: ## Podążaj za logami wszystkich serwisów
	$(COMPOSE) logs -f --tail=100

ps: ## Status serwisów
	$(COMPOSE) ps

health: ## Sprawdź healthchecki
	@$(COMPOSE) ps --format 'table {{.Name}}\t{{.Status}}'

meili-setup: ## Skonfiguruj indeks Meilisearch (krok deploymentu; domyślnie `products`)
	python3 infra/meili/setup_index.py

meili-show: ## Pokaż aktualne ustawienia indeksu
	python3 infra/meili/setup_index.py --show

eval: ## Ewaluacja jakości: hybrid vs keyword na zapytaniach PL
	python3 core/tools/eval/run_eval.py

bench: ## Pomiar latencji roli `embed` (cel: p50 15–30 ms)
	python3 core/tools/bench.py http://localhost:$${EMBED_PORT:-8081} 200

verify-isolation: ## Weryfikacja izolacji multi-merchant (Faza 2): klucz A nie widzi danych B
	python3 core/tools/verify_isolation.py

lint: ## Flake8 na kodzie Pythona (config: core/.flake8)
	@# flake8 czyta config WYŁĄCZNIE z katalogu uruchomienia — stąd `cd core`.
	@# Skrypty z infra/ lintujemy tą samą konfiguracją, podając je jako ścieżkę.
	cd core && python3 -m flake8 . ../infra

reset: ## UWAGA: zatrzymaj i SKASUJ wolumeny (czysty start)
	$(COMPOSE) down -v
