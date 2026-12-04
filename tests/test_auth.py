import unittest
from unittest.mock import Mock, patch

from main import app, _decode_bearer_token


AUTH0_ENV = {
    "AUTH0_DOMAIN": "example.auth0.com",
    "AUTH0_CLIENT_ID": "client-id",
    "AUTH0_CLIENT_SECRET": "client-secret",
    "AUTH0_AUDIENCE": "https://api.example.com",
}
JWT_ENV = {
    "AUTH0_DOMAIN": "example.auth0.com",
    "AUTH0_AUDIENCE": "https://api.example.com",
}


class AuthTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    @patch.dict("os.environ", AUTH0_ENV, clear=True)
    @patch("main.requests.post")
    def test_login_returns_only_access_token(self, post):
        post.return_value = Mock(
            ok=True,
            status_code=200,
            json=lambda: {"access_token": "signed-token", "expires_in": 3600},
        )

        response = self.client.post(
            "/users/login",
            json={"username": "student1@osu.com", "password": "test-password"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"token": "signed-token"})
        payload = post.call_args.kwargs["json"]
        self.assertEqual(
            payload["grant_type"],
            "http://auth0.com/oauth/grant-type/password-realm",
        )
        self.assertEqual(payload["realm"], "Username-Password-Authentication")
        self.assertEqual(payload["audience"], AUTH0_ENV["AUTH0_AUDIENCE"])

    @patch.dict("os.environ", AUTH0_ENV, clear=True)
    @patch("main.requests.post")
    def test_login_rejects_invalid_credentials(self, post):
        post.return_value = Mock(ok=False, status_code=401)

        response = self.client.post(
            "/users/login",
            json={"username": "student1@osu.com", "password": "wrong"},
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json(), {"Error": "Unauthorized"})

    @patch.dict("os.environ", AUTH0_ENV, clear=True)
    @patch("main.requests.post")
    def test_login_maps_auth0_invalid_grant_forbidden_to_401(self, post):
        post.return_value = Mock(
            ok=False,
            status_code=403,
            json=lambda: {"error": "invalid_grant"},
        )

        response = self.client.post(
            "/users/login",
            json={"username": "student1@osu.com", "password": "wrong"},
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json(), {"Error": "Unauthorized"})

    def test_login_rejects_invalid_body(self):
        response = self.client.post("/users/login", json={"username": "student"})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json(), {"Error": "The request body is invalid"})

    @patch.dict("os.environ", JWT_ENV, clear=True)
    @patch("main.jwt.decode")
    @patch("main.jwt.get_unverified_header")
    @patch("main.jwk.construct")
    @patch("main.requests.get")
    def test_bearer_verification_uses_api_audience_and_issuer(
        self, get, construct, get_header, decode
    ):
        get.return_value = Mock(
            json=lambda: {"keys": [{"kid": "key-id"}]},
        )
        get_header.return_value = {"alg": "RS256", "kid": "key-id"}
        construct.return_value = "public-key"
        decode.return_value = {"sub": "auth0|user"}

        with app.test_request_context(
            "/", headers={"Authorization": "Bearer signed-token"}
        ):
            claims = _decode_bearer_token()

        self.assertEqual(claims, {"sub": "auth0|user"})
        decode.assert_called_once_with(
            "signed-token",
            "public-key",
            algorithms=["RS256"],
            audience=AUTH0_ENV["AUTH0_AUDIENCE"],
            issuer="https://example.auth0.com/",
        )

    def test_bearer_verification_rejects_missing_token(self):
        with app.test_request_context("/"):
            with self.assertRaisesRegex(ValueError, "Missing or invalid JWT"):
                _decode_bearer_token()


if __name__ == "__main__":
    unittest.main()
