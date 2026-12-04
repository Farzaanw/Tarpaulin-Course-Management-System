import unittest
from unittest.mock import Mock, patch

from main import app


class CourseStudentsGetTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", side_effect=ValueError("Invalid JWT"))
    def test_invalid_token_returns_401_before_course_lookup(
        self, decode, get_datastore
    ):
        response = self.client.get("/courses/700/students")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json(), {"Error": "Unauthorized"})
        get_datastore.assert_not_called()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|instructor"})
    def test_missing_course_returns_403(self, decode, get_datastore):
        client = get_datastore.return_value
        client.key.return_value = "course-key"
        client.get.return_value = None

        response = self.client.get("/courses/700/students")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            response.get_json(),
            {"Error": "You don't have permission on this resource"},
        )
        client.query.assert_not_called()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|instructor"})
    def test_course_instructor_gets_enrolled_student_ids(
        self, decode, get_datastore
    ):
        client = get_datastore.return_value
        client.key.return_value = "course-key"
        client.get.return_value = {"id": 700, "instructor_id": 200}
        caller_query = Mock()
        caller_query.fetch.return_value = iter(
            [{"id": 200, "role": "instructor", "sub": "auth0|instructor"}]
        )
        enrollment_query = Mock()
        enrollment_query.fetch.return_value = [
            {"course_id": 700, "student_id": 502},
            {"course_id": 700, "student_id": 500},
            {"course_id": 700, "student_id": 501},
        ]
        client.query.side_effect = [caller_query, enrollment_query]

        response = self.client.get("/courses/700/students")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), [500, 501, 502])
        enrollment_query.add_filter.assert_called_once_with("course_id", "=", 700)

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|admin"})
    def test_admin_gets_empty_array_when_no_students_enrolled(
        self, decode, get_datastore
    ):
        client = get_datastore.return_value
        client.key.return_value = "course-key"
        client.get.return_value = {"id": 700, "instructor_id": 200}
        admin_query = Mock()
        admin_query.fetch.return_value = iter(
            [{"id": 100, "role": "admin", "sub": "auth0|admin"}]
        )
        enrollment_query = Mock()
        enrollment_query.fetch.return_value = []
        client.query.side_effect = [admin_query, enrollment_query]

        response = self.client.get("/courses/700/students")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), [])

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|instructor2"})
    def test_other_instructor_is_forbidden(self, decode, get_datastore):
        client = get_datastore.return_value
        client.key.return_value = "course-key"
        client.get.return_value = {"id": 700, "instructor_id": 200}
        caller_query = Mock()
        caller_query.fetch.return_value = iter(
            [{"id": 201, "role": "instructor", "sub": "auth0|instructor2"}]
        )
        client.query.return_value = caller_query

        response = self.client.get("/courses/700/students")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            response.get_json(),
            {"Error": "You don't have permission on this resource"},
        )
        self.assertEqual(client.query.call_count, 1)


if __name__ == "__main__":
    unittest.main()
