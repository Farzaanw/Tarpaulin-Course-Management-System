# Tarpaulin Course Management API

## Local setup

Create a Python virtual environment, install dependencies, and configure the
ignored `.env` file with the GCP project and Auth0 settings:

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
gcloud auth application-default login
```

Start the API from the project directory:

```sh
set -a; source .env; set +a
.venv/bin/python main.py
```

## Tests

Run unit tests:

```sh
.venv/bin/python -m unittest discover -s tests -q
```

Run the Postman collection with Newman from the project directory. The checked-in
`postman/files/student1.png` is used for avatar upload tests; the deployed API
stores the uploaded image in Cloud Storage.

```sh
newman run postman/assignment6.postman_collection.json \
  --environment postman/assignment6.postman_environment.json
```

The Postman environment's `app_url` should target the running API.

## Deploy

Source `.env` and run the deployment helper. It supplies the Auth0 client
secret from the environment through a temporary deployment config; do not put
the secret in `app.yaml`.

```sh
set -a; source .env; set +a
.venv/bin/python scripts/deploy_app.py --dry-run
.venv/bin/python scripts/deploy_app.py
```

## External resources

- [Google Cloud Console project](https://console.cloud.google.com/home/dashboard?project=h1-farzaanw)
- [Auth0 application settings](https://manage.auth0.com/dashboard/us/dev-f1tzbalgi4o4yoki/applications/snSOlWZXg59qRwRusXR9EJx62JYiT9qj/settings)

## Design reference

See [System Design Master Guide](docs/SYSTEM_DESIGN_MASTER_GUIDE.md) for a
general guide to system architecture, API design, implementation, testing, and
deployment.
