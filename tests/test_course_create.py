import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from main import app


COURSE_BODY = {
    "subject": "CS",
    "number": 493,
    "title": "Cloud Application Development",
    "term": "fall-24",
    "instructor_id": 200,
}


class CourseCreateTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    @patch("main._decode_bearer_token")
    @patch("main._get_datastore_client")
    def test_missing_fields_return_400_before_authentication(
        self, get_datastore, decode
    ):
        response = self.client.post("/courses", json={"subject": "CS"})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.get_json(), {"Error": "The request body is invalid"}
        )
        decode.assert_not_called()
        get_datastore.assert_not_called()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", side_effect=ValueError("Invalid JWT"))
    def test_invalid_token_returns_401(self, decode, get_datastore):
        response = self.client.post("/courses", json=COURSE_BODY)

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json(), {"Error": "Unauthorized"})
        get_datastore.assert_not_called()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|instructor"})
    def test_non_admin_returns_403_before_instructor_validation(
        self, decode, get_datastore
    ):
        client = get_datastore.return_value
        query = Mock()
        query.fetch.return_value = iter(
            [{"sub": "auth0|instructor", "role": "instructor"}]
        )
        client.query.return_value = query

        response = self.client.post("/courses", json=COURSE_BODY)

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            response.get_json(),
            {"Error": "You don't have permission on this resource"},
        )
        client.query.assert_called_once_with(kind="users")

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|admin"})
    def test_invalid_instructor_returns_409(self, decode, get_datastore):
        client = get_datastore.return_value
        admin_query = Mock()
        admin_query.fetch.return_value = iter([{"role": "admin"}])
        instructor_query = Mock()
        instructor_query.fetch.return_value = iter([])
        client.query.side_effect = [admin_query, instructor_query]

        response = self.client.post("/courses", json=COURSE_BODY)

        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.get_json(), {"Error": "The value of instructor_id is invalid"}
        )
        client.allocate_ids.assert_not_called()
        client.put.assert_not_called()

    @patch("main._decode_bearer_token", return_value={"sub": "auth0|admin"})
    @patch("main._get_datastore_client")
    def test_admin_creates_course_with_generated_id_and_self_url(
        self, get_datastore, decode
    ):
        client = get_datastore.return_value
        admin_query = Mock()
        admin_query.fetch.return_value = iter([{"role": "admin"}])
        instructor_query = Mock()
        instructor_query.fetch.return_value = iter(
            [{"id": 200, "role": "instructor"}]
        )
        client.query.side_effect = [admin_query, instructor_query]
        client.key.return_value = "courses-parent-key"
        course_key = SimpleNamespace(id=900)
        client.allocate_ids.return_value = [course_key]

        with patch("main.datastore.Entity") as entity_class:
            course = Mock()
            entity_class.return_value = course
            response = self.client.post("/courses", json=COURSE_BODY)

        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            response.get_json(),
            {
                "id": 900,
                "instructor_id": 200,
                "number": 493,
                "self": "http://localhost/courses/900",
                "subject": "CS",
                "term": "fall-24",
                "title": "Cloud Application Development",
            },
        )
        client.allocate_ids.assert_called_once_with("courses-parent-key", 1)
        entity_class.assert_called_once_with(key=course_key)
        course.update.assert_called_once_with(
            {
                "id": 900,
                "subject": "CS",
                "number": 493,
                "title": "Cloud Application Development",
                "term": "fall-24",
                "instructor_id": 200,
            }
        )
        client.put.assert_called_once_with(course)
        instructor_query.add_filter.assert_has_calls(
            [
                unittest.mock.call("id", "=", 200),
                unittest.mock.call("role", "=", "instructor"),
            ]
        )


if __name__ == "__main__":
    unittest.main()
