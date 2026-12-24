.PHONY: build test demo browser-check bench clean

PORT ?= 8765

# The one build command: data/misspellings.csv + vendored Inter -> build/
build:
	uv run python -m spellfont.build

test:
	uv run pytest -q

# Builds, then serves the repository at http://localhost:$(PORT)/demo/
demo: build
	@echo "Open http://localhost:$(PORT)/demo/"
	uv run python -m http.server $(PORT) --bind 127.0.0.1

# Real-browser checks (needs: npm install, and the Playwright browsers)
browser-check: build
	uv run python -m spellfont.build --no-underline --name SelfSpellcheck-NoUnderline
	node tools/browser_check.mjs

bench: build
	uv run python tools/bench.py

clean:
	rm -rf build
