# Python + Django App

This is a basic application that can ingest a "flow file" with meter readings and provide a basic user interface for interacting with that data.

## How to run

Dependencies:

- MacOS & homebrew
- postgresql@16

```sh
brew install postgresql@16 
```

Install python dependencies:

``` sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Set up database

``` sh
make db
```

This will start a new postgres instance and create the user and database.

### Run application

``` sh
make start
```

This will run the database migrations and start the application at <http://localhost:8000/meters/>

### Stop database

``` sh
make stop
```

This will stop the postgres database service.

### Run tests

``` sh
make test
```

This will run all the tests.

### Run management command

``` sh
cd src
python manage.py import_readings ../DTC5259515123502080915D0010.uff
```
