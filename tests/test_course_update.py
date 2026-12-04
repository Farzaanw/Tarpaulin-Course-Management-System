import unittest
from unittest.mock import Mock, call, patch

from main import app


ORIGINAL_COURSE = {
    "id": 700,
    "subject": "CS",
    "number": 493,
    "title": "Cloud Application Development",
    "term": "fall-24",
    "instructor_id": 200,
}


class CourseUpdateTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", side_effect=ValueError("Invalid JWT"))
    def test_invalid_token_returns_401_before_course_lookup(
        self, decode, get_datastore
    ):
        response = self.client.patch("/courses/700", json={"title": "New title"})

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json(), {"Error": "Unauthorized"})
        get_datastore.assert_not_called()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|student"})
    def test_non_admin_returns_403(self, decode, get_datastore):
        client = get_datastore.return_value
        query = Mock()
        query.fetch.return_value = iter([{"role": "student"}])
        client.query.return_value = query

        response = self.client.patch("/courses/700", json={"title": "New title"})

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            response.get_json(),
            {"Error": "You don't have permission on this resource"},
        )
        client.get.assert_not_called()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|admin"})
    def test_missing_course_returns_403(self, decode, get_datastore):
        client = get_datastore.return_value
        admin_query = Mock()
        admin_query.fetch.return_value = iter([{"role": "admin"}])
        client.query.return_value = admin_query
        client.get.return_value = None

        response = self.client.patch("/courses/999", json={})

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            response.get_json(),
            {"Error": "You don't have permission on this resource"},
        )
        client.put.assert_not_called()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|admin"})
    def test_invalid_instructor_returns_409_without_updating_course(
        self, decode, get_datastore
    ):
        client = get_datastore.return_value
        admin_query = Mock()
        admin_query.fetch.return_value = iter([{"role": "admin"}])
        instructor_query = Mock()
        instructor_query.fetch.return_value = iter([])
        client.query.side_effect = [admin_query, instructor_query]
        course = dict(ORIGINAL_COURSE)
        client.get.return_value = course

        response = self.client.patch("/courses/700", json={"instructor_id": 999})

        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.get_json(), {"Error": "The value of instructor_id is invalid"}
        )
        self.assertEqual(course, ORIGINAL_COURSE)
        client.put.assert_not_called()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|admin"})
    def test_partial_update_preserves_other_course_fields(
        self, decode, get_datastore
    ):
        client = get_datastore.return_value
        admin_query = Mock()
        admin_query.fetch.return_value = iter([{"role": "admin"}])
        client.query.return_value = admin_query
        course = {**ORIGINAL_COURSE, "student_ids": [500]}
        client.get.return_value = course

        response = self.client.patch(
            "/courses/700", json={"title": "New title"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {
                "id": 700,
                "instructor_id": 200,
                "number": 493,
                "self": "http://localhost/courses/700",
                "subject": "CS",
                "term": "fall-24",
                "title": "New title",
            },
        )
        self.assertEqual(course["subject"], "CS")
        self.assertEqual(course["student_ids"], [500])
        self.assertEqual(course["title"], "New title")
        client.put.assert_called_once_with(course)

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|admin"})
    def test_empty_object_is_valid_and_returns_unchanged_course(
        self, decode, get_datastore
    ):
        client = get_datastore.return_value
        admin_query = Mock()
        admin_query.fetch.return_value = iter([{"role": "admin"}])
        client.query.return_value = admin_query
        course = dict(ORIGINAL_COURSE)
        client.get.return_value = course

        response = self.client.patch("/courses/700", json={})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["title"], ORIGINAL_COURSE["title"])
        client.put.assert_called_once_with(course)


if __name__ == "__main__":
    unittest.main()
