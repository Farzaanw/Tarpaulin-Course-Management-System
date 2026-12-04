
# Tarpaulin Assignment 6 Gameplan

## Plan by category

### Platform and repository
- [x] Create the GitHub repository and establish the Python 3 project structure.
- [x] Add `.gitignore` and a safe configuration approach; keep credentials and local environments out of version control.
- [x] Create the GCP project/App Engine app before initializing Datastore.
- [x] Configure the App Engine service identity and access to Datastore and Google Cloud Storage.

### Authentication and data
- [x] Configure the Auth0 API/application and create the nine required users with one shared password.
- [x] Keep Auth0 secrets and the shared password out of source control.
- [x] Design the Datastore model, preserving exactly the nine seeded `users` records with `id`, `sub`, and `role`.
- [x] Choose course and enrollment representations that support instructor/student course lookups, enrollment updates, and course deletion.
- [x] Map verified JWT subjects to Datastore users; never hard-code or cache user records.
- [x] Generate resource URLs in API responses rather than storing URLs in Datastore.

### API implementation
- [x] Implement user login and JWT verification.
- [x] Implement role-based route authorization, including admin-only `GET /courses`.
- [x] Implement admin-only `GET /users` with exactly `id`, `role`, and `sub` for each user.
- [x] Implement user listing/detail, including role-specific course lists.
- [x] Implement avatar upload/update, retrieval, and deletion using Google Cloud Storage.
- [x] Implement course creation, paginated listing (page size 3, ordered by subject), retrieval, partial update, and deletion.
- [x] Implement enrollment updates and listing, including student validation and course-deletion cleanup.
- [x] Reconcile the Postman `GET /courses` requests with admin-only access by adding the admin bearer token to both listing requests; verify remaining response shapes, status codes, and authorization/error precedence.

### Testing and delivery
- [ ] Run the provided Postman collection/Newman tests after resolving its `GET /courses` auth mismatch; configure the intended `app_url` and password safely.
- [x] Add unit tests for user course lists and endpoints 10–13; verify avatar upload bytes are passed to Cloud Storage.
- [ ] Verify avatar bytes and authorization against the actual deployed Google Cloud services.
- [x] Test key roles, error/status cases, pagination, enrollment edge cases, and course deletion cleanup with unit tests.
- [x] Commit coherent feature slices with relevant tests passing for each slice.
- [x] Add `app.yaml` based on HW-5 and configure it for Assignment 6.
- [ ] Configure production Auth0 variables and confirm the actual Cloud Storage bucket before deployment; keep secrets out of source control.
- [ ] Deploy to Google App Engine and test the deployed API URL without a trailing slash.
- [ ] Prepare the submission PDF with the deployed URL, shared user password, and complete Datastore data model.
- [ ] Prepare the source ZIP without Python environments or test files.

## Ordered master to-do list

1. [x] **Create the repository and baseline:** Set up the Python 3 project, deployment skeleton, `.gitignore`, and configuration approach.
2. [x] **Provision cloud resources:** Create the GCP project and App Engine app first; then configure Datastore, a Cloud Storage bucket, and service permissions.
3. [x] **Set up Auth0:** Configure the API/application and create the nine required accounts with a shared password kept out of source control.
4. [x] **Design the data model:** Define the exact `users` kind and course/enrollment kinds or entities, supporting the required lookups and cleanup.
5. [x] **Implement login and JWT verification:** Add `/users/login` and validate Auth0 access tokens against the API audience, issuer, and JWKS.
6. [x] **Seed/map users:** Populate the nine Auth0 `sub` values in Datastore without hard-coding or caching user records.
7. [x] **Implement users and avatars:** Add user list/detail with role-specific course links and the authenticated Cloud Storage avatar endpoints.
8. [x] **Implement courses:** Add create, admin-only paginated list, detail, partial update, and delete.
9. [x] **Implement enrollment:** Add admin/instructor authorization, student validation, add/remove semantics, retrieval, and course-deletion cleanup.
10. [x] **Test and commit feature-by-feature:** Run targeted tests for each slice; the local suite currently passes 71 unit tests.
11. [ ] **Deploy and submit:** Run the full Postman/Newman checks against App Engine, then prepare the data-model PDF and source ZIP.

## Test coverage note

The provided Postman collection covers login, users, avatars, and course endpoints 7–9, but not endpoints 10–13. Both `GET /courses` requests now use the admin JWT, matching the route's admin-only requirement. Local unit tests cover instructor/student user course lists and endpoints 10–13; real Cloud Storage and deployed API behavior still need live validation.

## Technical requirements check

- Datastore stores users, courses, and enrollment relationships; users are looked up dynamically from verified JWT subjects rather than hard-coded or cached.
- Course listing uses Datastore ordering plus limit/offset pagination; filtered lookups are used for role, subject, and relationship queries.
- Resource URLs are constructed in API responses and are not persisted.
- Avatar image bytes are uploaded to and retrieved from Google Cloud Storage; Datastore stores only each user's avatar object name.
