import unittest
from unittest.mock import Mock, call, patch

from main import app


class CourseListTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", side_effect=ValueError("Invalid JWT"))
    def test_invalid_token_returns_401(self, decode, get_datastore):
        response = self.client.get("/courses")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json(), {"Error": "Unauthorized"})
        get_datastore.assert_not_called()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|instructor"})
    def test_non_admin_returns_403(self, decode, get_datastore):
        client = get_datastore.return_value
        admin_query = Mock()
        admin_query.fetch.return_value = iter(
            [{"sub": "auth0|instructor", "role": "instructor"}]
        )
        client.query.return_value = admin_query

        response = self.client.get("/courses")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            response.get_json(),
            {"Error": "You don't have permission on this resource"},
        )
        client.query.assert_called_once_with(kind="users")

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|admin"})
    def test_first_page_requires_admin_and_has_next_link(
        self, decode, get_datastore
    ):
        client = get_datastore.return_value
        admin_query = Mock()
        admin_query.fetch.return_value = iter(
            [{"sub": "auth0|admin", "role": "admin"}]
        )
        query = Mock()
        query.fetch.return_value = [
            {
                "id": 101,
                "subject": "AI",
                "number": 534,
                "title": "Machine Learning",
                "term": "fall-24",
                "instructor_id": 201,
            },
            {
                "id": 103,
                "subject": "CS",
                "number": 493,
                "title": "Cloud Application Development",
                "term": "fall-24",
                "instructor_id": 200,
                "student_ids": [500],
            },
            {
                "id": 102,
                "subject": "ECE",
                "number": 271,
                "title": "Digital Logic Design",
                "term": "fall-24",
                "instructor_id": 200,
            },
        ]
        client.query.side_effect = [admin_query, query]

        response = self.client.get("/courses", headers={"Authorization": "Bearer token"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {
                "courses": [
                    {
                        "id": 101,
                        "instructor_id": 201,
                        "number": 534,
                        "self": "http://localhost/courses/101",
                        "subject": "AI",
                        "term": "fall-24",
                        "title": "Machine Learning",
                    },
                    {
                        "id": 103,
                        "instructor_id": 200,
                        "number": 493,
                        "self": "http://localhost/courses/103",
                        "subject": "CS",
                        "term": "fall-24",
                        "title": "Cloud Application Development",
                    },
                    {
                        "id": 102,
                        "instructor_id": 200,
                        "number": 271,
                        "self": "http://localhost/courses/102",
                        "subject": "ECE",
                        "term": "fall-24",
                        "title": "Digital Logic Design",
                    },
                ],
                "next": "http://localhost/courses?offset=3&limit=3",
            },
        )
        self.assertEqual(
            [call.kwargs for call in client.query.call_args_list],
            [{"kind": "users"}, {"kind": "courses"}],
        )
        admin_query.add_filter.assert_called_once_with("sub", "=", "auth0|admin")
        self.assertEqual(query.order, ["subject"])
        query.fetch.assert_called_once_with(limit=3, offset=0)

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|admin"})
    def test_later_page_uses_supplied_offset_and_limit(
        self, decode, get_datastore
    ):
        admin_query = Mock()
        admin_query.fetch.return_value = iter([{"role": "admin"}])
        query = Mock()
        query.fetch.return_value = [
            {
                "id": 104,
                "subject": "MATH",
                "number": 100,
                "title": "Math",
                "term": "fall-24",
                "instructor_id": 201,
            }
        ]
        get_datastore.return_value.query.side_effect = [admin_query, query]

        response = self.client.get(
            "/courses?limit=3&offset=3", headers={"Authorization": "Bearer token"}
        )

        self.assertEqual(response.status_code, 200)
        query.fetch.assert_called_once_with(limit=3, offset=3)
        self.assertNotIn("next", response.get_json())

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|admin"})
    def test_empty_page_returns_empty_courses_without_next(
        self, decode, get_datastore
    ):
        admin_query = Mock()
        admin_query.fetch.return_value = iter([{"role": "admin"}])
        query = Mock()
        query.fetch.return_value = []
        get_datastore.return_value.query.side_effect = [admin_query, query]

        response = self.client.get(
            "/courses", headers={"Authorization": "Bearer token"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"courses": []})


if __name__ == "__main__":
    unittest.main()
