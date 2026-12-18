# Run `make serve`, then open http://localhost:8000.

PORT ?= 8000

.PHONY: serve serve-local

serve: ## Start the visualizer server (pulls, and pushes your edits)
	uv run search/visualizer/server.py --port $(PORT)

serve-local: ## Start the visualizer server without any git pulls or pushes
	uv run search/visualizer/server.py --port $(PORT) --no-git
