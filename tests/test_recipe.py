from app.firebase import store
from tests.conftest import create_uid


# /generateRecipe is left out since it calls the live AI models

NEW_RECIPE = {
    "recipeName": "Tomato Soup",
    "description": "Simple soup",
    "prepTime": 10,
    "cookTime": 20,
    "servings": 4,
    "ingredientsUsed": 1,
    "ingredients": [{"name": "Tomato", "quantity": 4, "unit": "whole"}],
    "instructions": ["Chop", "Simmer"],
    "category": "soup",
}


def recipe_ref(owner, recipe_id):
    return store.collection("users").document(owner).collection("recipes").document(recipe_id)


def test_add_recipe(client, uid):
    # owner fields are only for the family list, so sending them shouldn't save them
    new_recipe = {**NEW_RECIPE, "ownerId": "someone-else", "ownerName": "Someone"}

    response = client.post("/addRecipe", json=new_recipe)

    assert response.status_code == 200
    recipe_id = response.json()["id"]

    saved = recipe_ref(uid, recipe_id).get()
    assert saved.exists
    data = saved.to_dict()

    assert data["recipeName"] == "Tomato Soup"
    assert "ownerId" not in data
    assert "ownerName" not in data

    recipes = client.get("/getAllRecipes").json()
    assert recipe_id in [recipe["id"] for recipe in recipes]


def test_get_family_recipes(client, uid, family, make_recipe):
    own_id = make_recipe()
    member_id = make_recipe(owner=family)

    response = client.get("/familyRecipes")

    assert response.status_code == 200
    recipes = {}
    for recipe in response.json():
        recipes[recipe["id"]] = recipe

    # the test user has no first name, so their email is shown
    assert recipes[own_id]["ownerId"] == uid
    assert recipes[own_id]["ownerName"] == f"{uid}@test.com"
    assert recipes[member_id]["ownerId"] == family
    assert recipes[member_id]["ownerName"] == "User2"


def test_get_family_recipes_without_family(client):
    response = client.get("/familyRecipes")

    assert response.status_code == 404


def test_get_family_recipes_member_without_user_doc(client, uid, family, make_recipe):
    missing_uid = create_uid()
    family_id = store.collection("users").document(uid).get().to_dict()["familyId"]
    store.collection("family").document(family_id).update({"members": [uid, family, missing_uid]})

    # the recipe exists but users/{missing_uid} itself was never written
    recipe_id = make_recipe(owner=missing_uid)

    # the family fixture doesn't know about this user, so always clean it up
    try:
        response = client.get("/familyRecipes")
    finally:
        store.recursive_delete(store.collection("users").document(missing_uid))

    assert response.status_code == 200
    recipes = {}
    for recipe in response.json():
        recipes[recipe["id"]] = recipe
    assert recipes[recipe_id]["ownerId"] == missing_uid
    assert recipes[recipe_id]["ownerName"] is None


def test_edit_recipe(client, uid, make_recipe):
    recipe_id = make_recipe()
    edit = {
        "recipeName": "Banana Pancakes",
        "description": "With banana",
        "prepTime": 8,
        "cookTime": 12,
        "servings": 3,
        "ingredients": [
            {"name": "Milk", "quantity": 1, "unit": "cup"},
            {"name": "Banana", "quantity": 2, "unit": "whole", "productType": "kept-type"},
        ],
        "instructions": ["Mash", "Mix", "Cook"],
        "category": "dessert",
    }

    response = client.put(f"/editRecipe/{recipe_id}", json=edit)

    assert response.status_code == 200
    data = recipe_ref(uid, recipe_id).get().to_dict()

    assert data["recipeName"] == "Banana Pancakes"
    assert data["servings"] == 3
    assert data["category"] == "dessert"
    assert data["instructions"] == ["Mash", "Mix", "Cook"]

    # only the blank type gets matched from the name
    assert data["ingredients"][0]["productType"] == "milk"
    assert data["ingredients"][1]["productType"] == "kept-type"

    # fields the edit doesn't send stay as they were
    assert data["ingredientsUsed"] == 1
    assert data["createdAt"] is not None


def test_delete_recipe(client, uid, make_recipe):
    recipe_id = make_recipe()

    response = client.delete(f"/deleteRecipe/{recipe_id}")

    assert response.status_code == 200
    assert not recipe_ref(uid, recipe_id).get().exists


def test_add_feedback_on_family_recipe(client, uid, family, make_recipe, make_product):
    recipe_id = make_recipe(owner=family)
    product_id = make_product()
    recipe_before = recipe_ref(family, recipe_id).get().to_dict()

    feedback = {"productIds": [product_id], "makeAgain": True, "leftovers": "little"}
    response = client.post(f"/addRecipeFeedback/{recipe_id}", json=feedback)

    assert response.status_code == 200
    feedback_id = response.json()["id"]

    # saved under the person who made it, not the recipe's owner
    user_ref = store.collection("users").document(uid)
    saved = user_ref.collection("recipeFeedback").document(feedback_id).get()
    assert saved.exists
    data = saved.to_dict()

    assert data["recipeId"] == recipe_id
    assert data["productIds"] == [product_id]
    assert data["makeAgain"] is True
    assert data["leftovers"] == "little"

    assert recipe_ref(family, recipe_id).get().to_dict() == recipe_before

    product = user_ref.collection("products").document(product_id).get().to_dict()
    assert product["outcome"] == "usedInRecipe"
    assert product["outcomeAt"] is not None


def test_add_feedback_missing_recipe(client):
    response = client.post("/addRecipeFeedback/no-such-recipe", json={"productIds": []})

    assert response.status_code == 404

def test_save_missing_suggested_recipe(client):
    response = client.post("/saveSuggestedRecipe/no-such-pool-recipe")

    assert response.status_code == 404
