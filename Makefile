PYTHON := ./ap_venv/bin/python3
MANAGE := $(PYTHON) manage.py

.PHONY: makemigrations migrate db check runserver add commit push save

makemigrations:
	$(MANAGE) makemigrations

migrate:
	$(MANAGE) migrate

db: makemigrations migrate

check:
	$(MANAGE) check

runserver:
	$(MANAGE) runserver

add:
	git add .

commit:
	@test -n "$(MESSAGE)" || (echo 'Usage: make commit MESSAGE="your commit message"' && exit 1)
	git commit -m "$(MESSAGE)"

push:
	git push

save: add commit push
