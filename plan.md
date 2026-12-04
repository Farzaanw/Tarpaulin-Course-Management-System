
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
- [ ] Implement role-based route authorization.
- [x] Implement admin-only `GET /users` with exactly `id`, `role`, and `sub` for each user.
- [x] Implement user listing/detail, including role-specific course lists.
- [x] Implement avatar upload/update using randomly named Google Cloud Storage objects.
- [ ] Implement avatar retrieval and deletion from Google Cloud Storage.
- [ ] Implement course creation, paginated listing (page size 3, ordered by subject), retrieval, partial update, and deletion.
- [ ] Implement enrollment updates and listing, including student validation and course-deletion cleanup.
- [ ] Match the API specification's response shapes, status codes, and authorization/error precedence.

### Testing and delivery
- [ ] Run the provided Postman collection/Newman tests; set only the environment's `app_url` and `password`.
- [ ] Add tests for user course lists and endpoints 10–13; verify actual avatar file contents as well.
- [ ] Test roles, error/status cases, pagination, enrollment edge cases, and course deletion cleanup.
- [ ] Commit coherent feature slices frequently, with relevant tests passing for each slice.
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
7. [ ] **Implement users and avatars:** Add user list/detail with role-specific course links and the authenticated Cloud Storage avatar endpoints.
8. [ ] **Implement courses:** Add create, paginated list, detail, partial update, and delete.
9. [ ] **Implement enrollment:** Add admin/instructor authorization, student validation, add/remove semantics, retrieval, and course-deletion cleanup.
10. [ ] **Test and commit feature-by-feature:** Run targeted tests for each slice; cover the documented Postman cases and uncovered behaviors.
11. [ ] **Deploy and submit:** Run the full Postman/Newman checks against App Engine, then prepare the data-model PDF and source ZIP.

## Test coverage note

The provided Postman collection covers endpoints 1, 2, and 4–9. Endpoint 3 is only partially covered: add tests for instructor/student course lists. Write project tests for endpoints 10–13, and verify avatar file contents because the provided tests do not check them.
