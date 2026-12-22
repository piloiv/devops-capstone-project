"""
Account API Service Test Suite

Test cases can be run with the following:
  nosetests -v --with-spec --spec-color
  coverage report -m
"""
import os
import logging
from unittest import TestCase
from tests.factories import AccountFactory
from service.common import status  # HTTP Status Codes
from service.models import db, Account, init_db
from service.routes import app
from service import talisman

DATABASE_URI = os.getenv(
    "DATABASE_URI", "postgresql://postgres:postgres@localhost:5432/postgres"
)

BASE_URL = "/accounts"
HTTPS_ENVIRON = {"wsgi.url_scheme": "https"}


######################################################################
#  T E S T   C A S E S
######################################################################
class TestAccountService(TestCase):
    """Account Service Tests"""

    @classmethod
    def setUpClass(cls):
        """Run once before all tests"""
        app.config["TESTING"] = True
        app.config["DEBUG"] = False
        app.config["SQLALCHEMY_DATABASE_URI"] = DATABASE_URI
        app.logger.setLevel(logging.CRITICAL)

        # Disable forced HTTPS during testing
        cls.original_force_https = talisman.force_https
        talisman.force_https = False

        init_db(app)

    @classmethod
    def tearDownClass(cls):
        """Run once after all tests"""
        talisman.force_https = cls.original_force_https

    def setUp(self):
        """Runs before each test"""
        db.session.query(Account).delete()  # clean up the last tests
        db.session.commit()

        self.client = app.test_client()

    def tearDown(self):
        """Runs once after each test case"""
        db.session.remove()

    ######################################################################
    #  H E L P E R   M E T H O D S
    ######################################################################

    def _create_accounts(self, count):
        """Factory method to create accounts in bulk"""
        accounts = []
        for _ in range(count):
            account = AccountFactory()
            response = self.client.post(BASE_URL, json=account.serialize())
            self.assertEqual(
                response.status_code,
                status.HTTP_201_CREATED,
                "Could not create test Account",
            )
            new_account = response.get_json()
            account.id = new_account["id"]
            accounts.append(account)
        return accounts

    ######################################################################
    #  A C C O U N T   T E S T   C A S E S
    ######################################################################

    def test_index(self):
        """It should get 200_OK from the Home Page"""
        response = self.client.get("/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_health(self):
        """It should be healthy"""
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "OK")

    def test_create_account(self):
        """It should Create a new Account"""
        account = AccountFactory()
        response = self.client.post(
            BASE_URL,
            json=account.serialize(),
            content_type="application/json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        # Make sure location header is set
        location = response.headers.get("Location", None)
        self.assertIsNotNone(location)

        # Check the data is correct
        new_account = response.get_json()
        self.assertEqual(new_account["name"], account.name)
        self.assertEqual(new_account["email"], account.email)
        self.assertEqual(new_account["address"], account.address)
        self.assertEqual(new_account["phone_number"], account.phone_number)
        self.assertEqual(new_account["date_joined"], str(account.date_joined))

    def test_bad_request(self):
        """It should not Create an Account when sending the wrong data"""
        response = self.client.post(BASE_URL, json={"name": "not enough data"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_unsupported_media_type(self):
        """It should not Create an Account when sending the wrong media type"""
        account = AccountFactory()
        response = self.client.post(
            BASE_URL,
            json=account.serialize(),
            content_type="test/html"
        )
        self.assertEqual(response.status_code, status.HTTP_415_UNSUPPORTED_MEDIA_TYPE)

    # ADD YOUR TEST CASES HERE ...
    def test_read_an_account(self):
        """It should Read an existing Account"""
        account = self._create_accounts(1)[0]

        response = self.client.get(f"{BASE_URL}/{account.id}")

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        data = response.get_json()
        self.assertEqual(data["id"], account.id)
        self.assertEqual(data["name"], account.name)
        self.assertEqual(data["email"], account.email)
        self.assertEqual(data["address"], account.address)
        self.assertEqual(data["phone_number"], account.phone_number)
        self.assertEqual(data["date_joined"], str(account.date_joined))

    def test_account_not_found(self):
        """It should return 404 when an Account is not found"""
        response = self.client.get(f"{BASE_URL}/0")
        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

    def test_method_not_allowed(self):
        """It should return 405 for an unsupported HTTP method"""
        response = self.client.post(f"{BASE_URL}/0")
        self.assertEqual(
            response.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED
        )

    def test_update_an_account(self):
        """It should Update an existing Account"""
        account = self._create_accounts(1)[0]

        # Change the customer's address
        data = account.serialize()
        data["address"] = "456 Updated Street"

        # Send the update request
        response = self.client.put(
            f"{BASE_URL}/{account.id}",
            json=data,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Verify the returned account
        updated_account = response.get_json()
        self.assertEqual(updated_account["id"], account.id)
        self.assertEqual(updated_account["address"], data["address"])
        self.assertEqual(updated_account["name"], account.name)
        self.assertEqual(updated_account["email"], account.email)

        # Verify the changes were persisted
        response = self.client.get(f"{BASE_URL}/{account.id}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.get_json()["address"], data["address"]
        )

    def test_update_account_not_found(self):
        """It should return 404 when updating a missing Account"""
        account = AccountFactory()

        response = self.client.put(
            f"{BASE_URL}/0",
            json=account.serialize(),
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )
        self.assertEqual(len(Account.all()), 0)

    def test_delete_an_account(self):
        """It should Delete an existing Account"""
        account, other_account = self._create_accounts(2)

        # Delete the first account
        response = self.client.delete(
            f"{BASE_URL}/{account.id}"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT
        )
        self.assertEqual(response.data, b"")

        # Verify the deleted account no longer exists
        response = self.client.get(
            f"{BASE_URL}/{account.id}"
        )
        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

        # Verify the other account remains unchanged
        response = self.client.get(
            f"{BASE_URL}/{other_account.id}"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.get_json(),
            other_account.serialize()
        )

    def test_delete_account_twice(self):
        """It should return 204 when deleting an Account twice"""
        account = self._create_accounts(1)[0]

        # First deletion
        response = self.client.delete(
            f"{BASE_URL}/{account.id}"
        )
        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT
        )

        # Second deletion
        response = self.client.delete(
            f"{BASE_URL}/{account.id}"
        )
        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT
        )
        self.assertEqual(response.data, b"")

    def test_list_all_accounts(self):
        """It should List all Accounts"""
        accounts = self._create_accounts(5)

        response = self.client.get(BASE_URL)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        data = response.get_json()

        # Verify the response is a list
        self.assertIsInstance(data, list)

        # Verify all five accounts are returned
        self.assertEqual(len(data), 5)

        # Verify account details regardless of order
        expected = [account.serialize() for account in accounts]
        self.assertCountEqual(data, expected)

    def test_list_empty_accounts(self):
        """It should return an empty list when no Accounts exist"""
        response = self.client.get(BASE_URL)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        data = response.get_json()

        self.assertIsInstance(data, list)
        self.assertEqual(data, [])

    def test_security_headers(self):
        """It should return the required security headers"""
        response = self.client.get(
            "/",
            environ_overrides=HTTPS_ENVIRON
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        headers = response.headers

        self.assertEqual(
            headers.get("X-Frame-Options"),
            "SAMEORIGIN"
        )
        self.assertEqual(
            headers.get("X-Content-Type-Options"),
            "nosniff"
        )
        self.assertEqual(
            headers.get("Content-Security-Policy"),
            "default-src 'self'; object-src 'none'"
        )
        self.assertEqual(
            headers.get("Referrer-Policy"),
            "strict-origin-when-cross-origin"
        )

    def test_cors_headers(self):
        """It should return the required CORS header"""
        response = self.client.get(
            "/",
            environ_overrides=HTTPS_ENVIRON
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            response.headers.get("Access-Control-Allow-Origin"),
            "*"
        )
