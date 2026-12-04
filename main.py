import os
from io import BytesIO
from typing import Optional
from uuid import uuid4

import requests
from flask import Flask, request, send_file
from google.cloud import datastore
from google.cloud import storage
from jose import jwk, jwt
from jose.exceptions import JWTError


app = Flask(__name__)
datastore_client: Optional[datastore.Client] = None
PASSWORD_REALM_GRANT = "http://auth0.com/oauth/grant-type/password-realm"
DATABASE_CONNECTION = "Username-Password-Authentication"
INVALID_BODY = {"Error": "The request body is invalid"}
UNAUTHORIZED = {"Error": "Unauthorized"}
FORBIDDEN = {"Error": "You don't have permission on this resource"}
INVALID_INSTRUCTOR = {"Error": "The value of instructor_id is invalid"}
INVALID_ENROLLMENT = {"Error": "Enrollment data is invalid"}


def _get_datastore_client() -> datastore.Client:
    global datastore_client
    if datastore_client is None:
        datastore_client = datastore.Client()
    return datastore_client


def _get_storage_bucket() -> storage.Bucket:
    client = storage.Client()
    bucket_name = os.environ.get("GCS_BUCKET")
    if not bucket_name:
        if not client.project:
            raise RuntimeError("Google Cloud project is not configured")
        bucket_name = f"{client.project}.appspot.com"
    return client.bucket(bucket_name)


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
    if response.status_code == 403:
        try:
            auth0_error = response.json().get("error")
        except (ValueError, AttributeError):
            auth0_error = None
        if auth0_error == "invalid_grant":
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


# Return one user's public details to admins or that user.
@app.get("/users/<user_id>")
def get_user(user_id: str):
    try:
        claims = _decode_bearer_token()
    except RuntimeError:
        return {"Error": "Auth0 configuration is incomplete"}, 500
    except ValueError:
        return UNAUTHORIZED, 401

    subject = claims.get("sub")
    if not subject:
        return FORBIDDEN, 403

    try:
        numeric_user_id = int(user_id)
    except ValueError:
        return FORBIDDEN, 403

    client = _get_datastore_client()
    user_query = client.query(kind="users")
    user_query.add_filter("id", "=", numeric_user_id)
    user = next(iter(user_query.fetch(limit=1)), None)
    if user is None:
        return FORBIDDEN, 403

    if subject != user.get("sub"):
        caller_query = client.query(kind="users")
        caller_query.add_filter("sub", "=", subject)
        caller = next(iter(caller_query.fetch(limit=1)), None)
        if caller is None or caller.get("role") != "admin":
            return FORBIDDEN, 403

    response = {
        "id": user["id"],
        "role": user["role"],
        "sub": user["sub"],
    }
    if user.get("avatar_object_name"):
        response["avatar_url"] = (
            f"{request.url_root.rstrip('/')}/users/{numeric_user_id}/avatar"
        )

    if user["role"] in ("instructor", "student"):
        base_url = request.url_root.rstrip("/")
        if user["role"] == "instructor":
            course_query = client.query(kind="courses")
            course_query.add_filter("instructor_id", "=", numeric_user_id)
            courses = course_query.fetch()
        else:
            enrollment_query = client.query(kind="enrollments")
            enrollment_query.add_filter("student_id", "=", numeric_user_id)
            enrollments = enrollment_query.fetch()
            course_ids = [enrollment["course_id"] for enrollment in enrollments]
            courses = (
                client.get_multi(
                    [client.key("courses", course_id) for course_id in course_ids]
                )
                if course_ids
                else []
            )
            courses = [course for course in courses if course is not None]

        response["courses"] = [
            f"{base_url}/courses/{course['id']}"
            for course in sorted(courses, key=lambda course: course["id"])
        ]

    return response, 200


# Store or replace a user's avatar in Cloud Storage.
@app.post("/users/<user_id>/avatar")
def upload_user_avatar(user_id: str):
    avatar_file = request.files.get("file")
    if avatar_file is None or not avatar_file.filename:
        return INVALID_BODY, 400

    try:
        claims = _decode_bearer_token()
    except RuntimeError:
        return {"Error": "Auth0 configuration is incomplete"}, 500
    except ValueError:
        return UNAUTHORIZED, 401

    subject = claims.get("sub")
    if not subject:
        return FORBIDDEN, 403

    try:
        numeric_user_id = int(user_id)
    except ValueError:
        return FORBIDDEN, 403

    client = _get_datastore_client()
    query = client.query(kind="users")
    query.add_filter("id", "=", numeric_user_id)
    user = next(iter(query.fetch(limit=1)), None)
    if user is None or user.get("sub") != subject:
        return FORBIDDEN, 403

    bucket = _get_storage_bucket()
    object_name = f"{uuid4().hex}.png"
    blob = bucket.blob(object_name)
    blob.upload_from_file(avatar_file, content_type="image/png")

    previous_object_name = user.get("avatar_object_name")
    user["avatar_object_name"] = object_name
    client.put(user)
    if previous_object_name:
        bucket.blob(previous_object_name).delete()

    return {
        "avatar_url": (
            f"{request.url_root.rstrip('/')}/users/{numeric_user_id}/avatar"
        )
    }, 200


# Return the authenticated user's avatar bytes from Cloud Storage.
@app.get("/users/<user_id>/avatar")
def get_user_avatar(user_id: str):
    try:
        claims = _decode_bearer_token()
    except RuntimeError:
        return {"Error": "Auth0 configuration is incomplete"}, 500
    except ValueError:
        return UNAUTHORIZED, 401

    subject = claims.get("sub")
    if not subject:
        return FORBIDDEN, 403

    try:
        numeric_user_id = int(user_id)
    except ValueError:
        return FORBIDDEN, 403

    client = _get_datastore_client()
    query = client.query(kind="users")
    query.add_filter("id", "=", numeric_user_id)
    user = next(iter(query.fetch(limit=1)), None)
    if user is None or user.get("sub") != subject:
        return FORBIDDEN, 403
    if not user.get("avatar_object_name"):
        return {"Error": "Not found"}, 404

    bucket = _get_storage_bucket()
    blob = bucket.blob(user["avatar_object_name"])
    return send_file(
        BytesIO(blob.download_as_bytes()),
        mimetype="image/png",
        download_name="avatar.png",
    )


# Delete the authenticated user's avatar from Cloud Storage.
@app.delete("/users/<user_id>/avatar")
def delete_user_avatar(user_id: str):
    try:
        claims = _decode_bearer_token()
    except RuntimeError:
        return {"Error": "Auth0 configuration is incomplete"}, 500
    except ValueError:
        return UNAUTHORIZED, 401

    subject = claims.get("sub")
    if not subject:
        return FORBIDDEN, 403

    try:
        numeric_user_id = int(user_id)
    except ValueError:
        return FORBIDDEN, 403

    client = _get_datastore_client()
    query = client.query(kind="users")
    query.add_filter("id", "=", numeric_user_id)
    user = next(iter(query.fetch(limit=1)), None)
    if user is None or user.get("sub") != subject:
        return FORBIDDEN, 403

    object_name = user.get("avatar_object_name")
    if not object_name:
        return {"Error": "Not found"}, 404

    bucket = _get_storage_bucket()
    bucket.blob(object_name).delete()
    del user["avatar_object_name"]
    client.put(user)
    return "", 204


# Create a course for a valid instructor; admins only.
@app.post("/courses")
def create_course():
    body = request.get_json(silent=True)
    required_fields = {"subject", "number", "title", "term", "instructor_id"}
    if not isinstance(body, dict) or not required_fields.issubset(body):
        return INVALID_BODY, 400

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
    admin_query = client.query(kind="users")
    admin_query.add_filter("sub", "=", subject)
    admin = next(iter(admin_query.fetch(limit=1)), None)
    if admin is None or admin.get("role") != "admin":
        return FORBIDDEN, 403

    instructor_query = client.query(kind="users")
    instructor_query.add_filter("id", "=", body["instructor_id"])
    instructor_query.add_filter("role", "=", "instructor")
    instructor = next(iter(instructor_query.fetch(limit=1)), None)
    if instructor is None:
        return INVALID_INSTRUCTOR, 409

    key = next(iter(client.allocate_ids(client.key("courses"), 1)))
    course = datastore.Entity(key=key)
    course.update(
        {
            "id": key.id,
            "subject": body["subject"],
            "number": body["number"],
            "title": body["title"],
            "term": body["term"],
            "instructor_id": body["instructor_id"],
        }
    )
    client.put(course)

    course_url = f"{request.url_root.rstrip('/')}/courses/{key.id}"
    return {
        "id": key.id,
        "instructor_id": body["instructor_id"],
        "number": body["number"],
        "self": course_url,
        "subject": body["subject"],
        "term": body["term"],
        "title": body["title"],
    }, 201


# Return courses sorted by subject in pages of three; admins only.
@app.get("/courses")
def list_courses():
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
    admin_query = client.query(kind="users")
    admin_query.add_filter("sub", "=", subject)
    admin = next(iter(admin_query.fetch(limit=1)), None)
    if admin is None or admin.get("role") != "admin":
        return FORBIDDEN, 403

    offset = request.args.get("offset", default=0, type=int)
    limit = request.args.get("limit", default=3, type=int)
    query = client.query(kind="courses")
    query.order = ["subject"]
    courses = list(query.fetch(limit=limit, offset=offset))
    base_url = request.url_root.rstrip("/")
    response = {
        "courses": [
            {
                "id": course["id"],
                "instructor_id": course["instructor_id"],
                "number": course["number"],
                "self": f"{base_url}/courses/{course['id']}",
                "subject": course["subject"],
                "term": course["term"],
                "title": course["title"],
            }
            for course in courses
        ]
    }
    if len(courses) == limit:
        next_offset = offset + limit
        response["next"] = (
            f"{base_url}/courses?offset={next_offset}&limit={limit}"
        )
    return response, 200


# Return one public course record without enrollment details.
@app.get("/courses/<course_id>")
def get_course(course_id: str):
    try:
        numeric_course_id = int(course_id)
    except ValueError:
        return {"Error": "Not found"}, 404

    client = _get_datastore_client()
    course = client.get(client.key("courses", numeric_course_id))
    if course is None:
        return {"Error": "Not found"}, 404

    base_url = request.url_root.rstrip("/")
    return {
        "id": course["id"],
        "instructor_id": course["instructor_id"],
        "number": course["number"],
        "self": f"{base_url}/courses/{course['id']}",
        "subject": course["subject"],
        "term": course["term"],
        "title": course["title"],
    }, 200


# Apply a partial course update; admins only.
@app.patch("/courses/<course_id>")
def update_course(course_id: str):
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return INVALID_BODY, 400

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
    admin_query = client.query(kind="users")
    admin_query.add_filter("sub", "=", subject)
    admin = next(iter(admin_query.fetch(limit=1)), None)
    if admin is None or admin.get("role") != "admin":
        return FORBIDDEN, 403

    try:
        numeric_course_id = int(course_id)
    except ValueError:
        return FORBIDDEN, 403

    course = client.get(client.key("courses", numeric_course_id))
    if course is None:
        return FORBIDDEN, 403

    if "instructor_id" in body:
        instructor_query = client.query(kind="users")
        instructor_query.add_filter("id", "=", body["instructor_id"])
        instructor_query.add_filter("role", "=", "instructor")
        instructor = next(iter(instructor_query.fetch(limit=1)), None)
        if instructor is None:
            return INVALID_INSTRUCTOR, 409

    course.update(body)
    client.put(course)
    base_url = request.url_root.rstrip("/")
    return {
        "id": course["id"],
        "instructor_id": course["instructor_id"],
        "number": course["number"],
        "self": f"{base_url}/courses/{course['id']}",
        "subject": course["subject"],
        "term": course["term"],
        "title": course["title"],
    }, 200


# Delete a course and its student enrollment records; admins only.
@app.delete("/courses/<course_id>")
def delete_course(course_id: str):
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
    admin_query = client.query(kind="users")
    admin_query.add_filter("sub", "=", subject)
    admin = next(iter(admin_query.fetch(limit=1)), None)
    if admin is None or admin.get("role") != "admin":
        return FORBIDDEN, 403

    try:
        numeric_course_id = int(course_id)
    except ValueError:
        return FORBIDDEN, 403

    course_key = client.key("courses", numeric_course_id)
    course = client.get(course_key)
    if course is None:
        return FORBIDDEN, 403

    enrollment_query = client.query(kind="enrollments")
    enrollment_query.add_filter("course_id", "=", numeric_course_id)
    enrollments = list(enrollment_query.fetch())
    if enrollments:
        client.delete_multi([enrollment.key for enrollment in enrollments])
    client.delete(course_key)
    return "", 204


# Enroll or disenroll students for an admin or the course instructor.
@app.patch("/courses/<course_id>/students")
def update_course_students(course_id: str):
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
    try:
        numeric_course_id = int(course_id)
    except ValueError:
        return FORBIDDEN, 403
    course = client.get(client.key("courses", numeric_course_id))
    if course is None:
        return FORBIDDEN, 403

    caller_query = client.query(kind="users")
    caller_query.add_filter("sub", "=", subject)
    caller = next(iter(caller_query.fetch(limit=1)), None)
    if caller is None or (
        caller.get("role") != "admin"
        and not (
            caller.get("role") == "instructor"
            and caller.get("id") == course.get("instructor_id")
        )
    ):
        return FORBIDDEN, 403

    body = request.get_json(silent=True)
    if (
        not isinstance(body, dict)
        or not isinstance(body.get("add"), list)
        or not isinstance(body.get("remove"), list)
    ):
        return INVALID_ENROLLMENT, 409

    students_to_add = set(body["add"])
    students_to_remove = set(body["remove"])
    if students_to_add & students_to_remove:
        return INVALID_ENROLLMENT, 409

    for student_id in students_to_add | students_to_remove:
        student_query = client.query(kind="users")
        student_query.add_filter("id", "=", student_id)
        student_query.add_filter("role", "=", "student")
        student = next(iter(student_query.fetch(limit=1)), None)
        if student is None:
            return INVALID_ENROLLMENT, 409

    for student_id in sorted(students_to_add):
        enrollment_key = client.key(
            "enrollments", f"{numeric_course_id}_{student_id}"
        )
        if client.get(enrollment_key) is None:
            enrollment = datastore.Entity(key=enrollment_key)
            enrollment.update(
                {"course_id": numeric_course_id, "student_id": student_id}
            )
            client.put(enrollment)

    for student_id in sorted(students_to_remove):
        enrollment_key = client.key(
            "enrollments", f"{numeric_course_id}_{student_id}"
        )
        if client.get(enrollment_key) is not None:
            client.delete(enrollment_key)

    return "", 200


# Return the enrolled student IDs for an admin or course instructor.
@app.get("/courses/<course_id>/students")
def get_course_students(course_id: str):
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
    try:
        numeric_course_id = int(course_id)
    except ValueError:
        return FORBIDDEN, 403
    course = client.get(client.key("courses", numeric_course_id))
    if course is None:
        return FORBIDDEN, 403

    caller_query = client.query(kind="users")
    caller_query.add_filter("sub", "=", subject)
    caller = next(iter(caller_query.fetch(limit=1)), None)
    if caller is None or (
        caller.get("role") != "admin"
        and not (
            caller.get("role") == "instructor"
            and caller.get("id") == course.get("instructor_id")
        )
    ):
        return FORBIDDEN, 403

    enrollment_query = client.query(kind="enrollments")
    enrollment_query.add_filter("course_id", "=", numeric_course_id)
    enrollments = enrollment_query.fetch()
    return sorted(enrollment["student_id"] for enrollment in enrollments), 200


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 8080)))
