DB_NAME=meters
DB_USER=username
DB_PASSWORD=password
DB_HOST=localhost
DB_PORT=5432
SERVICE=postgresql@16

db: db-start db-create

start: migrate run

stop: db-stop

db-start:
	@echo "Setting up postgres..."
	@if command -v brew >/dev/null 2>&1; then \
		brew services list | grep -q "^$(SERVICE).*started*" || \
		brew services start $(SERVICE); \
	else \
		echo "Brew not found"; \
	fi

db-create:
	@echo "Waiting for postgres..."
	@pg_isready -h $(DB_HOST) -p $(DB_PORT) > /dev/null || \
		(echo "Postgres is not available yet" && exit 1)

	@psql postgres -tc "CREATE USER $(DB_USER) WITH PASSWORD '$(DB_PASSWORD)';" > /dev/null 2>&1 || \
		(echo "User already exists")

	@psql postgres -tc "CREATE DATABASE $(DB_NAME) OWNER $(DB_USER);" > /dev/null 2>&1 || \
		(echo "Database already exists")

	@psql postgres -tc "ALTER USER $(DB_USER) CREATEDB;" > /dev/null

	@echo "Postgres is ready!"

db-stop:
	@echo "Shutting down postgres..."
	@if command -v brew >/dev/null 2>&1; then \
		brew services stop $(SERVICE); \
	else \
		echo "Brew not found"; \
	fi


migrate:
	@cd src && python3 manage.py migrate

run:
	@cd src && python3 manage.py runserver

test:
	@cd src && python3 manage.py test