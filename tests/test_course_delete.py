import unittest
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

from main import app


class CourseDeleteTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", side_effect=ValueError("Invalid JWT"))
    def test_invalid_token_returns_401_before_course_lookup(
        self, decode, get_datastore
    ):
        response = self.client.delete("/courses/700")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json(), {"Error": "Unauthorized"})
        get_datastore.assert_not_called()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|instructor"})
    def test_non_admin_returns_403(self, decode, get_datastore):
        client = get_datastore.return_value
        query = Mock()
        query.fetch.return_value = iter([{"role": "instructor"}])
        client.query.return_value = query

        response = self.client.delete("/courses/700")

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

        response = self.client.delete("/courses/999")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            response.get_json(),
            {"Error": "You don't have permission on this resource"},
        )
        client.query.assert_called_once_with(kind="users")
        client.delete.assert_not_called()
        client.delete_multi.assert_not_called()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|admin"})
    def test_delete_removes_course_and_all_enrollments(
        self, decode, get_datastore
    ):
        client = get_datastore.return_value
        admin_query = Mock()
        admin_query.fetch.return_value = iter([{"role": "admin"}])
        enrollment_query = Mock()
        enrollment1 = SimpleNamespace(
            course_id=700, student_id=500, key="enrollment-700-500"
        )
        enrollment2 = SimpleNamespace(
            course_id=700, student_id=501, key="enrollment-700-501"
        )
        enrollment_query.fetch.return_value = [enrollment1, enrollment2]
        client.query.side_effect = [admin_query, enrollment_query]
        course_key = "course-700"
        client.key.return_value = course_key
        client.get.return_value = {"id": 700, "instructor_id": 200}

        response = self.client.delete("/courses/700")

        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.data, b"")
        client.query.assert_has_calls(
            [call(kind="users"), call(kind="enrollments")]
        )
        enrollment_query.add_filter.assert_called_once_with("course_id", "=", 700)
        client.delete_multi.assert_called_once_with(
            ["enrollment-700-500", "enrollment-700-501"]
        )
        client.delete.assert_called_once_with(course_key)

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|admin"})
    def test_delete_course_with_no_enrollments(
        self, decode, get_datastore
    ):
        client = get_datastore.return_value
        admin_query = Mock()
        admin_query.fetch.return_value = iter([{"role": "admin"}])
        enrollment_query = Mock()
        enrollment_query.fetch.return_value = []
        client.query.side_effect = [admin_query, enrollment_query]
        client.key.return_value = "course-700"
        client.get.return_value = {"id": 700, "instructor_id": 200}

        response = self.client.delete("/courses/700")

        self.assertEqual(response.status_code, 204)
        client.delete_multi.assert_not_called()
        client.delete.assert_called_once_with("course-700")


if __name__ == "__main__":
    unittest.main()
