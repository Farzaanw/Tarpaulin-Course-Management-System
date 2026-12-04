# Tarpaulin Datastore Data Model

Proposed model for the Assignment 6 API. Datastore kind and property names are case-sensitive.

## `users`

Contains exactly the nine predefined Auth0 users. Their `id`, `sub`, and `role` are seeded once and must not be changed by the API.

| Property | Type | Required | Notes |
|---|---|---:|---|
| `id` | Integer | Yes | Generated numeric Datastore key ID, also stored as the property value. |
| `sub` | String | Yes | Auth0 subject; unique per user. |
| `role` | String | Yes | One of `admin`, `instructor`, or `student`. |
| `avatar_object_name` | String | No | Random object name for this user's PNG in Cloud Storage; not a URL. |

- `id`: use as the public user ID and as the reference from courses and enrollments.
- `sub`: match a verified JWT to its Datastore user.
- `role`: use for authorization and role-specific user responses.
- `avatar_object_name`: absent until an avatar is uploaded; replace on upload and remove on deletion.

## `courses`

One entity per course. Use a generated numeric Datastore key and keep its integer value in `id`.

| Property | Type | Required | Notes |
|---|---|---:|---|
| `id` | Integer | Yes | Generated numeric Datastore key ID. |
| `subject` | String | Yes | Subject code; up to 4 characters. |
| `number` | Integer | Yes | Course number. |
| `title` | String | Yes | Course title; up to 50 characters. |
| `term` | String | Yes | Term; up to 10 characters. |
| `instructor_id` | Integer | Yes | ID of a user whose role is `instructor`. |

- `subject` is indexed for the required course-list ordering.
- Enrollment is stored separately and is not included in course-list or course-detail responses.

## `enrollments`

One entity per student/course relationship. Use a deterministic string key such as `<course_id>_<student_id>` to prevent duplicate enrollment records.

| Property | Type | Required | Notes |
|---|---|---:|---|
| `course_id` | Integer | Yes | ID of the enrolled course; indexed for course enrollment lookup and cleanup. |
| `student_id` | Integer | Yes | ID of a user whose role is `student`; indexed for a student's course lookup. |

- `course_id` and `student_id` refer to entity IDs in `courses` and `users`.
- Adding an existing relationship is a no-op; removing a missing relationship is a no-op.
- Deleting a course also deletes its enrollment entities.

## Storage and response notes

- Avatar file bytes live in the configured Google Cloud Storage bucket; Datastore stores only `avatar_object_name`.
- Avatar uploads use `GCS_BUCKET` when set, otherwise the App Engine default bucket `<project-id>.appspot.com`.
- Generate `self`, `avatar_url`, and other API URLs in responses. Do not store URLs in Datastore.
- Keep Auth0 usernames and passwords in Auth0, not in Datastore.
- The one-time `scripts/seed_users.py` utility reads Auth0 subjects from the ignored local `.users.seed.json`; never commit that file.
- Preview the seed input with `python scripts/seed_users.py --project=h1-farzaanw --dry-run`, then omit `--dry-run` to write the records.
