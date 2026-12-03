import os, uuid
import pytest

# getting dev database 
os.environ.setdefault("GOOGLE_CLOUD_PROJECT", "nowastemate-dev")
os.environ.setdefault("DB_ENV", "DEV")

# https://stackoverflow.com/questions/71418185/how-to-run-pytest-conftest-before-everything-is-imported/78224946#78224946
from fastapi.testclient import TestClient
from app.main import app
from app.firebase import store
from app.actions.authorization_actions import authorization_actions

# checking to see if database in firestore is prod, and if it is exit the test
# python fixture is a way to prepare the data for the tests associated
if store.project != "nowastemate-dev":
    pytest.exit(f"Tests must run against nowastemate-dev, not {store.project}", returncode=1)


# using a different uid for each test for the demonstrations
@pytest.fixture
def uid():
    return f"pytest-{uuid.uuid4().hex[:8]}"

@pytest.fixture
def client(uid):
    # using a fake login, every route depending on verify_user_token gets the this instead
    # https://stackoverflow.com/questions/71457448/how-can-i-skip-authentication-in-a-single-test-with-a-fixture-in-fast-api-togeth
    app.dependency_overrides[authorization_actions.verify_user_token] = lambda: {"uid": uid}
    yield TestClient(app)
    app.dependency_overrides.clear()

    # deleting the test user's document on the dev database
    # this is to ensure that when the tests are done, it would delete and no leftover data
    store.recursive_delete(store.collection("users").document(uid))