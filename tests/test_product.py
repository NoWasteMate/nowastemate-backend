from app.firebase import store


# User adds a product that communicates with backend
# Expected result: should retrieve the user id and add product into user's list

def test_add_product(client, uid):
    new_product = {"name": "Milk", "quantity": 2, "createdAt": "2026-12-03T00:00:00Z"}

    # app calling POST /products
    response = client.post("/products", json=new_product)

    # backend accepting it and gives back the new product's id
    assert response.status_code == 200
    product_id = response.json()["id"]

    # it was saved under this user's id in Firestore
    saved = store.collection("users").document(uid).collection("products").document(product_id).get()

    assert saved.exists
    data = saved.to_dict()

    assert data["name"] == "Milk"
    assert data["quantity"] == 2
    assert data["createdBy"] == uid
    assert data["outcome"] == "active"

    # it shows up in the user's product list
    products = client.get("/getProducts").json()
    assert product_id in [product["id"] for product in products]