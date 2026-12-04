import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

from scripts import seed_users


class FakeEntity(dict):
    pass


class SeedUsersTests(unittest.TestCase):
    def setUp(self):
        self.users = [
            {"email": "admin@example.com", "role": "admin", "sub": "auth0|admin"},
            {"email": "instructor1@example.com", "role": "instructor", "sub": "auth0|i1"},
            {"email": "instructor2@example.com", "role": "instructor", "sub": "auth0|i2"},
            *[
                {"email": f"student{i}@example.com", "role": "student", "sub": f"auth0|s{i}"}
                for i in range(1, 7)
            ],
        ]

    def test_load_users_validates_nine_accounts_and_role_counts(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "users.json"
            path.write_text(json.dumps(self.users))

            self.assertEqual(seed_users.load_users(path), self.users)

    def test_load_users_rejects_duplicate_subjects(self):
        duplicate = [*self.users]
        duplicate[1] = {**duplicate[1], "sub": self.users[0]["sub"]}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "users.json"
            path.write_text(json.dumps(duplicate))

            with self.assertRaisesRegex(ValueError, "must be unique"):
                seed_users.load_users(path)

    @patch("scripts.seed_users.datastore.Entity")
    def test_seed_users_allocates_ids_and_writes_required_properties(self, entity_class):
        client = Mock()
        client.query.return_value.fetch.return_value = []
        client.key.return_value = "incomplete-users-key"
        keys = [SimpleNamespace(id=100 + index) for index in range(9)]
        client.allocate_ids.return_value = keys
        entities = [Mock() for _ in keys]
        entity_class.side_effect = entities

        created = seed_users.seed_users(self.users, client)

        self.assertEqual(created, 9)
        client.allocate_ids.assert_called_once_with("incomplete-users-key", 9)
        client.put_multi.assert_called_once_with(entities)
        entity_class.assert_has_calls([call(key=key) for key in keys])
        for key, entity, user in zip(keys, entities, self.users):
            entity.update.assert_called_once_with(
                {"id": key.id, "sub": user["sub"], "role": user["role"]}
            )

    def test_seed_users_is_idempotent_for_existing_matching_entities(self):
        client = Mock()
        entity = FakeEntity(id=100, sub=self.users[0]["sub"], role="admin")
        entity.key = SimpleNamespace(id=100)
        client.query.return_value.fetch.return_value = [entity]
        client.key.return_value = "incomplete-users-key"
        client.allocate_ids.return_value = [
            SimpleNamespace(id=101 + index) for index in range(8)
        ]

        created = seed_users.seed_users(self.users, client)

        self.assertEqual(created, 8)
        client.put_multi.assert_called_once()

    def test_seed_users_rejects_unexpected_existing_users(self):
        client = Mock()
        entity = FakeEntity(id=1, sub="auth0|unexpected", role="student")
        entity.key = SimpleNamespace(id=1)
        client.query.return_value.fetch.return_value = [entity]

        with self.assertRaisesRegex(ValueError, "not present"):
            seed_users.seed_users(self.users, client)

        client.put_multi.assert_not_called()


if __name__ == "__main__":
    unittest.main()
