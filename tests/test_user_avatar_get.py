import unittest
from unittest.mock import Mock, patch

from main import app


class UserAvatarGetTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", side_effect=ValueError("Invalid JWT"))
    def test_invalid_token_returns_401(self, decode, get_datastore):
        response = self.client.get("/users/500/avatar")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json(), {"Error": "Unauthorized"})
        get_datastore.assert_not_called()

    @patch("main._get_storage_bucket")
    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|other"})
    def test_another_user_cannot_get_avatar(
        self, decode, get_datastore, get_storage_bucket
    ):
        client = get_datastore.return_value
        query = Mock()
        query.fetch.return_value = iter(
            [{"id": 500, "sub": "auth0|student", "avatar_object_name": "avatar.png"}]
        )
        client.query.return_value = query

        response = self.client.get("/users/500/avatar")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            response.get_json(),
            {"Error": "You don't have permission on this resource"},
        )
        get_storage_bucket.assert_not_called()

    @patch("main._get_storage_bucket")
    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|student"})
    def test_missing_avatar_returns_404(
        self, decode, get_datastore, get_storage_bucket
    ):
        client = get_datastore.return_value
        query = Mock()
        query.fetch.return_value = iter(
            [{"id": 500, "sub": "auth0|student", "role": "student"}]
        )
        client.query.return_value = query

        response = self.client.get("/users/500/avatar")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.get_json(), {"Error": "Not found"})
        get_storage_bucket.assert_not_called()

    @patch("main._get_storage_bucket")
    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|student"})
    def test_get_returns_stored_image_bytes(
        self, decode, get_datastore, get_storage_bucket
    ):
        client = get_datastore.return_value
        query = Mock()
        query.fetch.return_value = iter(
            [
                {
                    "id": 500,
                    "sub": "auth0|student",
                    "avatar_object_name": "random-object.png",
                }
            ]
        )
        client.query.return_value = query
        blob = get_storage_bucket.return_value.blob.return_value
        blob.download_as_bytes.return_value = b"png-image-bytes"

        response = self.client.get("/users/500/avatar")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, b"png-image-bytes")
        self.assertEqual(response.content_type, "image/png")
        blob.download_as_bytes.assert_called_once_with()
        get_storage_bucket.return_value.blob.assert_called_once_with(
            "random-object.png"
        )


if __name__ == "__main__":
    unittest.main()
