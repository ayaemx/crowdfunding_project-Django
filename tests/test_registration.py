from django.contrib.auth import get_user_model
from django.test import TestCase


class RegistrationTests(TestCase):
    def register(self, email, phone):
        return self.client.post(
            "/api/auth/register/",
            {
                "email": email,
                "password": "Tall-River-4821",
                "confirm_password": "Tall-River-4821",
                "first_name": "Ahmed",
                "last_name": "Ali",
                "phone_number": phone,
            },
            content_type="application/json",
        )

    def test_same_name_at_two_email_providers(self):
        self.assertEqual(self.register("ahmed@gmail.com", "01000000001").status_code, 201)
        response = self.register("ahmed@yahoo.com", "01000000002")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(get_user_model().objects.count(), 2)
