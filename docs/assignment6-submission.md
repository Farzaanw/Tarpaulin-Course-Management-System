# Assignment 6 Submission

## Deployed REST API URL

https://hw6-dot-h1-farzaanw.uw.r.appspot.com

## Shared password for all nine predefined users

Replace this line with the shared password before exporting the submission PDF.

## Datastore data model

### users

| Property | Data type | Required? | Notes |
|---|---|---|---|
| `id` | Integer | Yes | Numeric Datastore key ID, also stored as an entity property. |
| `sub` | String | Yes | Unique Auth0 subject for the user. |
| `role` | String | Yes | User role: `admin`, `instructor`, or `student`. |
| `avatar_object_name` | String | No | Cloud Storage object name for the user's avatar. |

### courses

| Property | Data type | Required? | Notes |
|---|---|---|---|
| `id` | Integer | Yes | Numeric Datastore key ID, also stored as an entity property. |
| `subject` | String | Yes | Course subject code, up to 4 characters. |
| `number` | Integer | Yes | Course number. |
| `title` | String | Yes | Course title, up to 50 characters. |
| `term` | String | Yes | Course term, up to 10 characters. |
| `instructor_id` | Integer | Yes | ID of the instructor who teaches the course. |

### enrollments

Each entity has a deterministic key `<course_id>_<student_id>`.

| Property | Data type | Required? | Notes |
|---|---|---|---|
| `course_id` | Integer | Yes | ID of the enrolled course. |
| `student_id` | Integer | Yes | ID of the enrolled student. |
