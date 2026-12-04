import unittest
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

from main import app


class CourseStudentsUpdateTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", side_effect=ValueError("Invalid JWT"))
    def test_invalid_token_returns_401_before_course_lookup(
        self, decode, get_datastore
    ):
        response = self.client.patch(
            "/courses/700/students", json={"add": [500], "remove": []}
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json(), {"Error": "Unauthorized"})
        get_datastore.assert_not_called()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|instructor"})
    def test_missing_course_returns_403(self, decode, get_datastore):
        client = get_datastore.return_value
        client.key.return_value = "course-key"
        client.get.return_value = None

        response = self.client.patch(
            "/courses/700/students", json={"add": [500], "remove": []}
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            response.get_json(),
            {"Error": "You don't have permission on this resource"},
        )
        client.query.assert_not_called()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|instructor"})
    def test_only_course_instructor_or_admin_can_update(
        self, decode, get_datastore
    ):
        client = get_datastore.return_value
        client.key.return_value = "course-key"
        client.get.return_value = {"id": 700, "instructor_id": 200}
        caller_query = Mock()
        caller_query.fetch.return_value = iter(
            [{"id": 201, "role": "instructor", "sub": "auth0|instructor"}]
        )
        client.query.return_value = caller_query

        response = self.client.patch(
            "/courses/700/students", json={"add": [500], "remove": []}
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            response.get_json(),
            {"Error": "You don't have permission on this resource"},
        )
        self.assertEqual(client.query.call_count, 1)

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|admin"})
    def test_overlapping_add_and_remove_returns_409_before_mutation(
        self, decode, get_datastore
    ):
        client = get_datastore.return_value
        client.key.return_value = "course-key"
        client.get.return_value = {"id": 700, "instructor_id": 200}
        caller_query = Mock()
        caller_query.fetch.return_value = iter([{"role": "admin"}])
        client.query.return_value = caller_query

        response = self.client.patch(
            "/courses/700/students", json={"add": [500], "remove": [500]}
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.get_json(), {"Error": "Enrollment data is invalid"}
        )
        self.assertEqual(client.query.call_count, 1)
        client.put.assert_not_called()
        client.delete.assert_not_called()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|admin"})
    def test_non_student_id_returns_409_without_partial_updates(
        self, decode, get_datastore
    ):
        client = get_datastore.return_value
        client.key.return_value = "course-key"
        client.get.return_value = {"id": 700, "instructor_id": 200}
        caller_query = Mock()
        caller_query.fetch.return_value = iter([{"role": "admin"}])
        student_query = Mock()
        student_query.fetch.return_value = iter([])
        client.query.side_effect = [caller_query, student_query]

        response = self.client.patch(
            "/courses/700/students", json={"add": [999], "remove": []}
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.get_json(), {"Error": "Enrollment data is invalid"}
        )
        client.put.assert_not_called()
        client.delete.assert_not_called()
        student_query.add_filter.assert_has_calls(
            [call("id", "=", 999), call("role", "=", "student")]
        )

    @patch("main.datastore.Entity")
    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|admin"})
    def test_updates_enrollments_idempotently_with_empty_success_body(
        self, decode, get_datastore, entity_class
    ):
        client = get_datastore.return_value
        course_key = "course-key"
        client.key.side_effect = [
            course_key,
            "enrollment-add-500",
            "enrollment-add-501",
            "enrollment-remove-502",
        ]
        course = {"id": 700, "instructor_id": 200}
        client.get.side_effect = [
            course,
            None,
            "existing-enrollment",
            "existing-enrollment",
        ]

        caller_query = Mock()
        caller_query.fetch.return_value = iter([{"role": "admin"}])
        student_queries = []
        for student_id in (500, 501, 502):
            query = Mock()
            query.fetch.return_value = iter(
                [{"id": student_id, "role": "student"}]
            )
            student_queries.append(query)
        client.query.side_effect = [caller_query, *student_queries]

        enrollment = Mock()
        entity_class.return_value = enrollment

        response = self.client.patch(
            "/courses/700/students",
            json={"add": [500, 501], "remove": [502]},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, b"")
        entity_class.assert_called_once_with(key="enrollment-add-500")
        enrollment.update.assert_called_once_with(
            {"course_id": 700, "student_id": 500}
        )
        client.put.assert_called_once_with(enrollment)
        client.delete.assert_called_once_with("enrollment-remove-502")

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|admin"})
    def test_missing_enrollment_to_remove_is_a_no_op(self, decode, get_datastore):
        client = get_datastore.return_value
        client.key.side_effect = ["course-key", "enrollment-remove"]
        client.get.side_effect = [
            {"id": 700, "instructor_id": 200},
            None,
        ]
        caller_query = Mock()
        caller_query.fetch.return_value = iter([{"role": "admin"}])
        student_query = Mock()
        student_query.fetch.return_value = iter([{"id": 500, "role": "student"}])
        client.query.side_effect = [caller_query, student_query]

        response = self.client.patch(
            "/courses/700/students", json={"add": [], "remove": [500]}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, b"")
        client.put.assert_not_called()
        client.delete.assert_not_called()


if __name__ == "__main__":
    unittest.main()
