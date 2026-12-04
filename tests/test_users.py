import unittest
from unittest.mock import Mock, patch

from main import app


class UserListTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", side_effect=ValueError("Invalid JWT"))
    def test_users_requires_valid_jwt(self, decode, get_datastore):
        response = self.client.get("/users")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json(), {"Error": "Unauthorized"})
        get_datastore.assert_not_called()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|student"})
    def test_users_denies_non_admin(self, decode, get_datastore):
        client = get_datastore.return_value
        query = Mock()
        query.fetch.return_value = iter([{"id": 101, "role": "student"}])
        client.query.return_value = query

        response = self.client.get("/users", headers={"Authorization": "Bearer token"})

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            response.get_json(),
            {"Error": "You don't have permission on this resource"},
        )
        client.query.assert_called_once_with(kind="users")
        query.add_filter.assert_called_once_with("sub", "=", "auth0|student")

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|admin"})
    def test_users_returns_exact_summary_fields_for_admin(self, decode, get_datastore):
        client = get_datastore.return_value
        lookup = Mock()
        lookup.fetch.return_value = iter([{"id": 100, "role": "admin"}])
        listing = Mock()
        listing.fetch.return_value = [
            {
                "id": 102,
                "role": "student",
                "sub": "auth0|student",
                "avatar_object_name": "private.png",
            },
            {"id": 100, "role": "admin", "sub": "auth0|admin"},
        ]
        client.query.side_effect = [lookup, listing]

        response = self.client.get("/users", headers={"Authorization": "Bearer token"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            [
                {"id": 100, "role": "admin", "sub": "auth0|admin"},
                {"id": 102, "role": "student", "sub": "auth0|student"},
            ],
        )
        self.assertEqual(client.query.call_count, 2)

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={})
    def test_users_denies_token_without_subject(self, decode, get_datastore):
        response = self.client.get("/users", headers={"Authorization": "Bearer token"})

        self.assertEqual(response.status_code, 403)
        get_datastore.assert_not_called()


if __name__ == "__main__":
    unittest.main()
