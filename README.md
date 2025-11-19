To run database locally:
```shell
docker compose up
```

To run webapp locally:
```shell
docker build -t acme .
docker run -p 80:80 acme
```

Go to http://0.0.0.0/ to access the app

Tech stack used:
- FastAPI, Postgres, SQLAlchemy
- FastAPI Background Workers for processing CSV file (the load is mostly I/O (write calls to DB), so decided to use it instead of celery workers)
- Docker, Docker Compose for containerization
- Polling for displaying progress of csv import

Deployed at https://acme-ff-backend.onrender.com

Other features:
- Upgrade to websockets instead of polling
- Use full text search (GIN index in postgres) for filters