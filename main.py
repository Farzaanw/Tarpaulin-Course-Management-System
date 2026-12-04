import os
from typing import Optional

import requests
from flask import Flask, request
from google.cloud import datastore
from jose import jwk, jwt
from jose.exceptions import JWTError


app = Flask(__name__)
datastore_client: Optional[datastore.Client] = None
PASSWORD_REALM_GRANT = "http://auth0.com/oauth/grant-type/password-realm"
DATABASE_CONNECTION = "Username-Password-Authentication"
INVALID_BODY = {"Error": "The request body is invalid"}
UNAUTHORIZED = {"Error": "Unauthorized"}
FORBIDDEN = {"Error": "You don't have permission on this resource"}


def _get_datastore_client() -> datastore.Client:
    global datastore_client
    if datastore_client is None:
        datastore_client = datastore.Client()
    return datastore_client


def _auth0_domain() -> str:
    domain = (
        os.environ.get("AUTH0_DOMAIN", "")
        .removeprefix("https://")
        .removeprefix("http://")
        .rstrip("/")
    )
    if not domain:
        raise RuntimeError("Auth0 configuration is incomplete")
    return domain


def _login_config() -> tuple[str, str, str, str]:
    domain = _auth0_domain()
    client_id = os.environ.get("AUTH0_CLIENT_ID")
    client_secret = os.environ.get("AUTH0_CLIENT_SECRET")
    audience = os.environ.get("AUTH0_AUDIENCE")
    if not all((client_id, client_secret, audience)):
        raise RuntimeError("Auth0 configuration is incomplete")
    return domain, client_id, client_secret, audience


@app.post("/users/login")
def login():
    body = request.get_json(silent=True)
    if (
        not isinstance(body, dict)
        or not isinstance(body.get("username"), str)
        or not body["username"]
        or not isinstance(body.get("password"), str)
        or not body["password"]
    ):
        return INVALID_BODY, 400

    try:
        domain, client_id, client_secret, audience = _login_config()
    except RuntimeError:
        return {"Error": "Auth0 configuration is incomplete"}, 500

    try:
        response = requests.post(
            f"https://{domain}/oauth/token",
            json={
                "grant_type": PASSWORD_REALM_GRANT,
                "username": body["username"],
                "password": body["password"],
                "audience": audience,
                "scope": "openid profile email",
                "client_id": client_id,
                "client_secret": client_secret,
                "realm": DATABASE_CONNECTION,
            },
            timeout=10,
        )
    except requests.RequestException:
        return {"Error": "The request to Auth0 failed"}, 502

    if response.status_code == 401:
        return UNAUTHORIZED, 401
    if not response.ok:
        return {"Error": "Auth0 could not issue a token"}, 502

    try:
        token = response.json().get("access_token")
    except (ValueError, AttributeError):
        token = None
    if not isinstance(token, str) or not token:
        return {"Error": "Auth0 response did not contain a token"}, 502
    return {"token": token}, 200


def _decode_bearer_token() -> dict:
    authorization = request.headers.get("Authorization", "")
    scheme, separator, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not separator or not token.strip():
        raise ValueError("Missing or invalid JWT")
    token = token.strip()

    domain = _auth0_domain()
    audience = os.environ.get("AUTH0_AUDIENCE")
    if not audience:
        raise RuntimeError("Auth0 configuration is incomplete")

    try:
        header = jwt.get_unverified_header(token)
        if (
            not isinstance(header, dict)
            or header.get("alg") != "RS256"
            or not header.get("kid")
        ):
            raise ValueError("Invalid JWT")
        response = requests.get(
            f"https://{domain}/.well-known/jwks.json", timeout=10
        )
        response.raise_for_status()
        jwks = response.json()
        if not isinstance(jwks, dict) or not isinstance(jwks.get("keys"), list):
            raise ValueError("Invalid JWKS response")
        keys = jwks["keys"]
        signing_key = next(
            key
            for key in keys
            if isinstance(key, dict) and key.get("kid") == header["kid"]
        )
        return jwt.decode(
            token,
            jwk.construct(signing_key),
            algorithms=["RS256"],
            audience=audience,
            issuer=f"https://{domain}/",
        )
    except (
        requests.RequestException,
        ValueError,
        TypeError,
        AttributeError,
        KeyError,
        StopIteration,
        JWTError,
    ):
        raise ValueError("Invalid JWT") from None


# Return the public user summary for admins only.
@app.get("/users")
def list_users():
    try:
        claims = _decode_bearer_token()
    except RuntimeError:
        return {"Error": "Auth0 configuration is incomplete"}, 500
    except ValueError:
        return UNAUTHORIZED, 401

    subject = claims.get("sub")
    if not subject:
        return FORBIDDEN, 403

    client = _get_datastore_client()
    query = client.query(kind="users")
    query.add_filter("sub", "=", subject)
    user = next(iter(query.fetch(limit=1)), None)
    if user is None or user.get("role") != "admin":
        return FORBIDDEN, 403

    users = client.query(kind="users").fetch()
    return [
        {"id": entity["id"], "role": entity["role"], "sub": entity["sub"]}
        for entity in sorted(users, key=lambda entity: entity["id"])
    ], 200


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 8080)))
