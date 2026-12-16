.PHONY: help repos clone clean push
.DEFAULT_GOAL := help

ifeq (clone,$(firstword $(MAKECMDGOALS)))
CLONE_URL := $(wordlist 2,$(words $(MAKECMDGOALS)),$(MAKECMDGOALS))
%:
	@:
endif

help:
	@echo "Kullanılabilir komutlar:"
	@echo "  make repos              - GitHub repolarını çekip repos.json dosyasını günceller"
	@echo "  make clone [URL]        - Referans repoyu clone/ klasörüne indirir (URL verilmezse panodan okur)"
	@echo "  make clean              - clone/ klasörü içindeki indirilen referans repoları siler"
	@echo "  make push               - Yerel commit'leri GitHub (origin main) üzerine gönderir"
	@echo "  make help               - Bu yardım mesajını gösterir"

repos:
	@echo "GitHub repoları çekiliyor..."
	@curl -fsSL https://api.github.com/users/ilhansamiadakli-cpu/repos?per_page=100 -o repos.json.tmp && \
	mv repos.json.tmp repos.json && \
	echo "repos.json güncellendi." || \
	(rm -f repos.json.tmp; echo "Hata: GitHub API'den veri çekilemedi, mevcut repos.json korundu."; exit 1)

clone:
	@URL="$(CLONE_URL)"; \
	if [ -z "$$URL" ]; then \
		if [ "$$(uname -s)" = "Darwin" ] && command -v pbpaste >/dev/null 2>&1; then \
			URL="$$(pbpaste)"; \
		elif command -v wl-paste >/dev/null 2>&1; then \
			URL="$$(wl-paste)"; \
		elif command -v xclip >/dev/null 2>&1; then \
			URL="$$(xclip -o -selection clipboard)"; \
		elif command -v xsel >/dev/null 2>&1; then \
			URL="$$(xsel --clipboard --output)"; \
		fi; \
	fi; \
	if [ -z "$$URL" ]; then \
		echo "Hata: URL bulunamadı. Kullanım: make clone <URL>"; \
		exit 1; \
	fi; \
	mkdir -p clone && cd clone && git clone --depth 1 "$$URL" && \
	echo "Repo clone/ klasörüne indirildi."

clean:
	@echo "clone/ klasörü temizleniyor..."
	@rm -rf clone/*
	@echo "clone/ klasörü temizlendi."

push:
	@echo "Commit'ler GitHub'a gönderiliyor..."
	@git push origin main