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
	@curl -s https://api.github.com/users/ilhansamiadakli-cpu/repos?per_page=100 > repos.json
	@echo "repos.json güncellendi."

clone:
	@URL="$(CLONE_URL)"; \
	if [ -z "$$URL" ]; then URL="$$(pbpaste)"; fi; \
	if [ -z "$$URL" ]; then \
		echo "Hata: URL bulunamadı."; \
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