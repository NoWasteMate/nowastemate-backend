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
from datetime import datetime, timezone, timedelta

# checking to see if database in firestore is prod, and if it is exit the test
# python fixture is a way to prepare the data for the tests associated
if store.project != "nowastemate-dev":
    pytest.exit(f"Tests must run against nowastemate-dev, not {store.project}", returncode=1)

def create_uid():
    return f"pytest-{uuid.uuid4().hex[:8]}"

# using a different uid for each test for the demonstrations
@pytest.fixture
def uid():
    return create_uid()

@pytest.fixture
def client(uid):

    store.collection("users").document(uid).set({"email": f"{uid}@test.com"})

    # using a fake login, every route depending on verify_user_token gets the this instead
    # https://stackoverflow.com/questions/71457448/how-can-i-skip-authentication-in-a-single-test-with-a-fixture-in-fast-api-togeth
    app.dependency_overrides[authorization_actions.verify_user_token] = lambda: {"uid": uid}
    yield TestClient(app)
    app.dependency_overrides.clear()

    # deleting the test user's document on the dev database
    # this is to ensure that when the tests are done, it would delete and no leftover data
    store.recursive_delete(store.collection("users").document(uid))

# Having methods predefined for test_product.py:
# Writing a product straight into Firestore so a test can pick its dates and outcome
@pytest.fixture
def make_product(uid):

    def create_product(owner = None, **fields):
        data = {
            "name": "Milk", "quantity": 1, "category": "dairy", "outcome": "active",
            "createdAt": datetime.now(timezone.utc) - timedelta(days=5),
            **fields,
        }
        ref = store.collection("users").document(owner or uid).collection("products").document()
        ref.set(data)
        return ref.id

    return create_product


# Same idea for a saved recipe, with no image or pool link unless a test passes one
@pytest.fixture
def make_recipe(uid):

    def create_recipe(owner = None, **fields):
        data = {
            "recipeName": "Pancakes", "description": "Quick breakfast", "prepTime": 5, "cookTime": 10,
            "servings": 2, "ingredientsUsed": 1,
            "ingredients": [{"name": "Milk", "quantity": 1, "unit": "cup"}],
            "instructions": ["Mix", "Cook"], "category": "breakfast",
            "createdAt": datetime.now(timezone.utc),
            **fields,
        }
        ref = store.collection("users").document(owner or uid).collection("recipes").document()
        ref.set(data)
        return ref.id

    return create_recipe


# Putting the test user in a family with one other made-up user
@pytest.fixture
def family(uid, client):
    member_uid = create_uid()
    family_ref = store.collection("family").document()
    family_ref.set({"title": "test family", "members": [uid, member_uid]})

    store.collection("users").document(member_uid).set({"email": f"{member_uid}@test.com", "firstName": "User2", "familyId": family_ref.id})

    store.collection("users").document(uid).update({"familyId": family_ref.id})

    # after yielding, we delete the users and family to ensure clean database
    yield member_uid

    store.recursive_delete(store.collection("users").document(member_uid))
    family_ref.delete()