.PHONY: help repos clone clean push push-branch promote rollback drop-branch
.DEFAULT_GOAL := help

ifeq (clone,$(firstword $(MAKECMDGOALS)))
CLONE_URL := $(wordlist 2,$(words $(MAKECMDGOALS)),$(MAKECMDGOALS))
%:
	@:
endif

ifeq (drop-branch,$(firstword $(MAKECMDGOALS)))
DROP_TARGET := $(wordlist 2,$(words $(MAKECMDGOALS)),$(MAKECMDGOALS))
%:
	@:
endif

help:
	@echo "Kullanılabilir komutlar:"
	@echo "  make repos              - GitHub repolarını çekip repos.json dosyasını günceller"
	@echo "  make clone [URL]        - Referans repoyu clone/ klasörüne indirir (URL verilmezse panodan okur)"
	@echo "  make clean              - clone/ klasörü içindeki indirilen referans repoları siler"
	@echo "  make push               - Yerel commit'leri GitHub (origin main) üzerine gönderir"
	@echo "  make push-branch        - Aktif test/özellik dalını önizleme için GitHub'a gönderir"
	@echo "  make promote            - Aktif test dalını --no-ff ile main dalına birleştirir (push yapmaz)"
	@echo "  make rollback           - main dalındaki son commit/merge işlemini güvenli biçimde geri alır"
	@echo "  make drop-branch [DAL]  - Belirtilen (veya aktif) test dalını yerelden ve origin'den siler"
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
	@BRANCH=$$(git rev-parse --abbrev-ref HEAD); \
	if [ "$$BRANCH" != "main" ]; then \
		echo "Hata: Şu an '$$BRANCH' dalındasın. Canlıya almak için önce 'main' dalına geç veya 'make push-branch' kullan."; \
		exit 1; \
	fi
	@echo "main dalı GitHub'a gönderiliyor..."
	@git push origin main

push-branch:
	@BRANCH=$$(git rev-parse --abbrev-ref HEAD); \
	if [ "$$BRANCH" = "main" ]; then \
		echo "Zaten main dalındasın, 'make push' kullan."; \
		exit 1; \
	elif [ "$$BRANCH" = "HEAD" ]; then \
		echo "Hata: Detached HEAD durumundasın. Önce bir dala geç."; \
		exit 1; \
	fi; \
	echo "'$$BRANCH' dalı önizleme için GitHub'a gönderiliyor..."; \
	git push -u origin "$$BRANCH"

promote:
	@BRANCH=$$(git rev-parse --abbrev-ref HEAD); \
	if [ "$$BRANCH" = "main" ] || [ "$$BRANCH" = "HEAD" ]; then \
		echo "Hata: 'make promote' yalnızca bir test/özellik dalındayken çalıştırılabilir (şu an: $$BRANCH)."; \
		exit 1; \
	fi; \
	if ! git diff --quiet || ! git diff --cached --quiet; then \
		echo "Hata: Commit'lenmemiş değişiklikler var. Önce değişiklikleri commit'le veya temizle."; \
		exit 1; \
	fi; \
	echo "'$$BRANCH' dalı main dalına (--no-ff) birleştiriliyor..."; \
	git checkout main && \
	git merge --no-ff "$$BRANCH" -m "chore(profile): merge $$BRANCH into main" && \
	echo "Birleştirme tamamlandı. Canlıya almak için 'make push' çalıştırabilirsin."

rollback:
	@BRANCH=$$(git rev-parse --abbrev-ref HEAD); \
	if [ "$$BRANCH" != "main" ]; then \
		echo "Hata: 'make rollback' yalnızca main dalında çalıştırılabilir (şu an: $$BRANCH)."; \
		exit 1; \
	fi; \
	if ! git diff --quiet || ! git diff --cached --quiet; then \
		echo "Hata: Commit'lenmemiş değişiklikler var. Önce çalışma ağacını temizle."; \
		exit 1; \
	fi; \
	if git rev-parse --verify HEAD^2 >/dev/null 2>&1; then \
		echo "Son merge commit geri alınıyor (git revert -m 1 HEAD)..."; \
		git revert -m 1 --no-edit HEAD; \
	else \
		echo "Son commit geri alınıyor (git revert HEAD)..."; \
		git revert --no-edit HEAD; \
	fi; \
	echo "Geri alma tamamlandı. GitHub'a yansıtmak için 'make push' çalıştırabilirsin."

drop-branch:
	@CURRENT=$$(git rev-parse --abbrev-ref HEAD); \
	TARGET="$(DROP_TARGET)"; \
	if [ -z "$$TARGET" ]; then TARGET="$$CURRENT"; fi; \
	if [ "$$TARGET" = "main" ] || [ "$$TARGET" = "HEAD" ]; then \
		echo "Hata: 'main' dalı veya detached HEAD silinemez."; \
		exit 1; \
	fi; \
	if ! git show-ref --verify --quiet "refs/heads/$$TARGET"; then \
		echo "Hata: '$$TARGET' adında yerel bir dal bulunamadı."; \
		exit 1; \
	fi; \
	if [ "$$CURRENT" = "$$TARGET" ]; then \
		if ! git diff --quiet || ! git diff --cached --quiet; then \
			echo "Hata: Commit'lenmemiş değişiklikler var. Önce bunları temizle veya sakla."; \
			exit 1; \
		fi; \
		git checkout main; \
	fi; \
	git branch -D "$$TARGET"; \
	if git ls-remote --exit-code --heads origin "$$TARGET" >/dev/null 2>&1; then \
		echo "'$$TARGET' dalı origin üzerinden de siliniyor..."; \
		git push origin --delete "$$TARGET"; \
	fi; \
	echo "'$$TARGET' dalı temizlendi."
