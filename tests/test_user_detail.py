import unittest
from unittest.mock import Mock, call, patch

from main import app


class UserDetailTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|admin"})
    def test_admin_gets_instructor_details_and_course_links(
        self, decode, get_datastore
    ):
        client = get_datastore.return_value
        user_query = Mock()
        user_query.fetch.return_value = iter(
            [
                {
                    "id": 200,
                    "sub": "auth0|instructor",
                    "role": "instructor",
                    "avatar_object_name": "random.png",
                }
            ]
        )
        caller_query = Mock()
        caller_query.fetch.return_value = iter([{"role": "admin"}])
        course_query = Mock()
        course_query.fetch.return_value = [
            {"id": 302, "instructor_id": 200},
            {"id": 301, "instructor_id": 200},
        ]
        client.query.side_effect = [user_query, caller_query, course_query]

        response = self.client.get("/users/200")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {
                "id": 200,
                "role": "instructor",
                "sub": "auth0|instructor",
                "avatar_url": "http://localhost/users/200/avatar",
                "courses": [
                    "http://localhost/courses/301",
                    "http://localhost/courses/302",
                ],
            },
        )
        user_query.add_filter.assert_called_once_with("id", "=", 200)
        caller_query.add_filter.assert_called_once_with(
            "sub", "=", "auth0|admin"
        )
        course_query.add_filter.assert_called_once_with("instructor_id", "=", 200)

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|student"})
    def test_student_gets_own_details_and_enrolled_course_links(
        self, decode, get_datastore
    ):
        client = get_datastore.return_value
        user_query = Mock()
        user_query.fetch.return_value = iter(
            [{"id": 500, "sub": "auth0|student", "role": "student"}]
        )
        enrollment_query = Mock()
        enrollment_query.fetch.return_value = [
            {"course_id": 702},
            {"course_id": 701},
        ]
        client.query.side_effect = [user_query, enrollment_query]
        client.key.side_effect = ["course-702", "course-701"]
        client.get_multi.return_value = [{"id": 702}, {"id": 701}]

        response = self.client.get("/users/500")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {
                "id": 500,
                "role": "student",
                "sub": "auth0|student",
                "courses": [
                    "http://localhost/courses/701",
                    "http://localhost/courses/702",
                ],
            },
        )
        enrollment_query.add_filter.assert_called_once_with("student_id", "=", 500)
        client.get_multi.assert_called_once_with(["course-702", "course-701"])

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|admin"})
    def test_admin_details_omit_courses(self, decode, get_datastore):
        client = get_datastore.return_value
        user_query = Mock()
        user_query.fetch.return_value = iter(
            [{"id": 100, "sub": "auth0|admin", "role": "admin"}]
        )
        client.query.return_value = user_query

        response = self.client.get("/users/100")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {"id": 100, "role": "admin", "sub": "auth0|admin"},
        )
        client.query.assert_called_once_with(kind="users")

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|student"})
    def test_student_without_enrollments_has_empty_courses(
        self, decode, get_datastore
    ):
        client = get_datastore.return_value
        user_query = Mock()
        user_query.fetch.return_value = iter(
            [{"id": 500, "sub": "auth0|student", "role": "student"}]
        )
        enrollment_query = Mock()
        enrollment_query.fetch.return_value = []
        client.query.side_effect = [user_query, enrollment_query]

        response = self.client.get("/users/500")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["courses"], [])
        client.get_multi.assert_not_called()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", side_effect=ValueError("Invalid JWT"))
    def test_detail_requires_valid_jwt(self, decode, get_datastore):
        response = self.client.get("/users/999")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json(), {"Error": "Unauthorized"})
        get_datastore.assert_not_called()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={})
    def test_detail_rejects_token_without_subject(self, decode, get_datastore):
        response = self.client.get("/users/999")

        self.assertEqual(response.status_code, 403)
        get_datastore.assert_not_called()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|admin"})
    def test_missing_user_returns_forbidden(self, decode, get_datastore):
        client = get_datastore.return_value
        user_query = Mock()
        user_query.fetch.return_value = iter([])
        client.query.return_value = user_query

        response = self.client.get("/users/999")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            response.get_json(),
            {"Error": "You don't have permission on this resource"},
        )
        client.query.assert_called_once_with(kind="users")

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|student2"})
    def test_non_admin_cannot_get_another_users_details(
        self, decode, get_datastore
    ):
        client = get_datastore.return_value
        target_query = Mock()
        target_query.fetch.return_value = iter(
            [{"id": 500, "sub": "auth0|student1", "role": "student"}]
        )
        caller_query = Mock()
        caller_query.fetch.return_value = iter(
            [{"sub": "auth0|student2", "role": "student"}]
        )
        client.query.side_effect = [target_query, caller_query]

        response = self.client.get("/users/500")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            response.get_json(),
            {"Error": "You don't have permission on this resource"},
        )
        client.query.assert_has_calls(
            [call(kind="users"), call(kind="users")]
        )


if __name__ == "__main__":
    unittest.main()
