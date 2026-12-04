import io
import unittest
from unittest.mock import Mock, call, patch

from main import app


class UserAvatarUploadTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    @patch("main._decode_bearer_token")
    @patch("main._get_datastore_client")
    def test_missing_file_returns_400_before_authentication(
        self, get_datastore, decode
    ):
        response = self.client.post("/users/500/avatar")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.get_json(), {"Error": "The request body is invalid"}
        )
        decode.assert_not_called()
        get_datastore.assert_not_called()

    @patch("main._get_storage_bucket")
    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", side_effect=ValueError("Invalid JWT"))
    def test_invalid_token_returns_401(
        self, decode, get_datastore, get_storage_bucket
    ):
        response = self.client.post(
            "/users/500/avatar",
            data={"file": (io.BytesIO(b"image-bytes"), "avatar.png")},
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json(), {"Error": "Unauthorized"})
        get_datastore.assert_not_called()
        get_storage_bucket.assert_not_called()

    @patch("main._get_storage_bucket")
    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|other"})
    def test_another_user_cannot_upload_avatar(
        self, decode, get_datastore, get_storage_bucket
    ):
        client = get_datastore.return_value
        query = Mock()
        query.fetch.return_value = iter(
            [{"id": 500, "sub": "auth0|student", "role": "student"}]
        )
        client.query.return_value = query

        response = self.client.post(
            "/users/500/avatar",
            data={"file": (io.BytesIO(b"image-bytes"), "avatar.png")},
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            response.get_json(),
            {"Error": "You don't have permission on this resource"},
        )
        get_storage_bucket.assert_not_called()

    @patch("main.uuid4")
    @patch("main._get_storage_bucket")
    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|student"})
    def test_upload_stores_random_object_and_replaces_previous_avatar(
        self, decode, get_datastore, get_storage_bucket, uuid
    ):
        uuid.return_value.hex = "random-object-id"
        client = get_datastore.return_value
        user = {"id": 500, "sub": "auth0|student", "role": "student"}
        user_query = Mock()
        user_query.fetch.return_value = iter([user])
        client.query.return_value = user_query

        bucket = get_storage_bucket.return_value
        new_blob = Mock()
        old_blob = Mock()
        bucket.blob.side_effect = [new_blob, old_blob]
        uploaded_bytes = []
        new_blob.upload_from_file.side_effect = (
            lambda uploaded_file, **kwargs: uploaded_bytes.append(
                uploaded_file.read()
            )
        )
        user["avatar_object_name"] = "old-object.png"

        response = self.client.post(
            "/users/500/avatar",
            data={"file": (io.BytesIO(b"png-bytes"), "original-name.png")},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {"avatar_url": "http://localhost/users/500/avatar"},
        )
        self.assertEqual(user["avatar_object_name"], "random-object-id.png")
        bucket.blob.assert_has_calls(
            [call("random-object-id.png"), call("old-object.png")]
        )
        new_blob.upload_from_file.assert_called_once()
        self.assertEqual(uploaded_bytes, [b"png-bytes"])
        self.assertEqual(
            new_blob.upload_from_file.call_args.kwargs,
            {"content_type": "image/png"},
        )
        client.put.assert_called_once_with(user)
        old_blob.delete.assert_called_once_with()

    @patch("main.uuid4")
    @patch("main._get_storage_bucket")
    @patch("main._get_datastore_client")
    @patch("main._decode_bearer_token", return_value={"sub": "auth0|student"})
    def test_upload_saves_avatar_when_user_has_no_previous_avatar(
        self, decode, get_datastore, get_storage_bucket, uuid
    ):
        uuid.return_value.hex = "new-object-id"
        client = get_datastore.return_value
        user = {"id": 500, "sub": "auth0|student", "role": "student"}
        query = Mock()
        query.fetch.return_value = iter([user])
        client.query.return_value = query

        blob = get_storage_bucket.return_value.blob.return_value
        response = self.client.post(
            "/users/500/avatar",
            data={"file": (io.BytesIO(b"png-bytes"), "avatar.png")},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(user["avatar_object_name"], "new-object-id.png")
        client.put.assert_called_once_with(user)
        blob.upload_from_file.assert_called_once()
        blob.delete.assert_not_called()


if __name__ == "__main__":
    unittest.main()
