import unittest
from unittest.mock import Mock, patch

from main import app


class CourseDetailTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    @patch("main._get_datastore_client")
    def test_existing_course_returns_public_fields_without_enrollment(
        self, get_datastore
    ):
        client = get_datastore.return_value
        client.key.return_value = "course-key"
        client.get.return_value = {
            "id": 700,
            "subject": "CS",
            "number": 493,
            "title": "Cloud Application Development",
            "term": "fall-24",
            "instructor_id": 200,
            "student_ids": [500],
        }

        response = self.client.get("/courses/700")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {
                "id": 700,
                "instructor_id": 200,
                "number": 493,
                "self": "http://localhost/courses/700",
                "subject": "CS",
                "term": "fall-24",
                "title": "Cloud Application Development",
            },
        )
        client.key.assert_called_once_with("courses", 700)
        client.get.assert_called_once_with("course-key")

    @patch("main._get_datastore_client")
    def test_missing_course_returns_404(self, get_datastore):
        client = get_datastore.return_value
        client.get.return_value = None

        response = self.client.get("/courses/999")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.get_json(), {"Error": "Not found"})

    @patch("main._get_datastore_client")
    def test_non_numeric_course_id_returns_404(self, get_datastore):
        response = self.client.get("/courses/not-a-number")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.get_json(), {"Error": "Not found"})
        get_datastore.assert_not_called()


if __name__ == "__main__":
    unittest.main()
