PYTHON := ./ap_venv/bin/python3
MANAGE := $(PYTHON) manage.py

.PHONY: makemigrations migrate db check test runserver add commit push save worker celery-ping

makemigrations:
	$(MANAGE) makemigrations

migrate:
	$(MANAGE) migrate

db: makemigrations migrate

check:
	$(MANAGE) check

test:
	$(MANAGE) test --noinput $(ARGS)

runserver:
	$(MANAGE) runserver

add:
	git add .

commit:
	@test -n "$(MESSAGE)" || (echo 'Usage: make commit MESSAGE="your commit message"' && exit 1)
	git commit -m "$(MESSAGE)"

push:
	git push

save:
	add commit push

worker:
	celery -A controller.celery:app worker --loglevel=info

celery-ping:
	celery -A controller.celery:app inspect ping
