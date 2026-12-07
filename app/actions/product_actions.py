from app.models.Product import Product, ProductUpdate, ProductCategory, ProductOutcome, WasteReason
from app.firebase import firestore, store
from app.actions.analytics_actions import analytics_actions
from app.actions.family_actions import family_actions

from typing import Optional

from datetime import datetime, timezone, timedelta

from fastapi import HTTPException, status

from app import openfoodfacts
from app.vocabulary.normalize import normalize_name
from app.vocabulary.product_types import PRODUCT_TYPES, VERSION


# since OFF tags are vocabulary mis-matched.
# set literals: https://docs.python.org/3/tutorial/datastructures.html#sets
category_priority = [
    (ProductCategory.frozen,   {"frozen-foods"}),
    (ProductCategory.canned,   {"canned-foods"}),
    (ProductCategory.beverage, {"beverages", "waters", "juices", "sodas"}),
    (ProductCategory.dairy,    {"dairies", "milks", "cheeses", "yogurts", "butters"}),
    (ProductCategory.meat,     {"meats", "poultry", "fishes", "seafood"}),
    (ProductCategory.produce,  {"fruits", "vegetables", "fresh-plant-based"}),
    (ProductCategory.grains,   {"cereals-and-potatoes", "cereals", "breads", "pastas", "rices"}),
]

class ProductActions:

    # seed_products is used to seed the user different kinds of products for testing.
    # (Subject to change)
    # Reference: https://firebase.google.com/docs/firestore/manage-data/transactions#batched-writes
    def seed_products(self, uid: str, products: list[Product]):

        doc_ref = store.collection("users").document(uid).collection("products")

        batch = store.batch()

        for product in products:
            prod_ref = doc_ref.document()
            product_type, product_type_source = normalize_name(product.name)
            category = self.pick_category(product_type, None)

            batch.set(prod_ref, {
                "name": product.name,
                "quantity": product.quantity,
                "createdAt": firestore.SERVER_TIMESTAMP,
                "category": category.value,
                "productType": product_type,
                "productTypeSource": product_type_source,
                "outcome": ProductOutcome.active.value
            })

        batch.commit()

        return {
            "message": "seed complete"
        }

    def add_product(self, uid: str, product: Product):

        # this is used to make the collection
        products_ref = (
            store.collection("users")
            .document(uid)
            .collection("products")
        )

        doc_ref = products_ref.document()

        product.productType, product.productTypeSource = normalize_name(product.name, product.categoryTags)
        product.category = self.pick_category(product.productType, product.categoryTags)

        doc_ref.set({
            # the server needs to decide outcome fields, never client
            **product.model_dump(exclude={"categoryTags", "ownerId", "ownerName", "outcome", "outcomeAt", "wasteReason", "splitFrom"}),
            "outcome": ProductOutcome.active.value,
            "createdAt": firestore.SERVER_TIMESTAMP,
            "createdBy": uid
        })

        return {"id": doc_ref.id, "message": "Product added"}

    # Want to make a get request to get the information of all products
    # https://stackoverflow.com/questions/62203845/firestore-list-subcollections-of-a-document-using-python
    def get_products(self, uid: str):
        products_ref = (
            store.collection("users")
            .document(uid)
            .collection("products")
        )

        #https://firebase.google.com/docs/firestore/query-data/get-data
        #https://firebase.google.com/docs/firestore/query-data/get-data#get_all_documents_in_a_collection
        products_document = products_ref.stream()

        products = []
        for document in products_document:
            data = document.to_dict()

            if data.get("outcome", ProductOutcome.active.value) != ProductOutcome.active.value:
                continue

            products.append({"id": document.id, **data})

        return products

    # getting the family user ids
    # def get_family_uids(self, uid: str) -> Optional[list[str]]:
    #     user = store.collection("users").document(uid).get().to_dict() or {}
    #     family_id = user.get("familyId")

    #     if family_id is None:
    #         return None

    #     family = store.collection("family").document(family_id).get()
    #     if not family.exists:
    #         return None

    #     members = family.to_dict().get("members", [])

    #     family_uids = [uid]
    #     for member in members:
    #         if member not in family_uids:
    #             family_uids.append(member)
    #     return family_uids

    def get_family_products(self, uid: str):
        members = family_actions.get_family_uids(uid)

        if members is None:
            raise HTTPException(status_code=404, detail="User does not have a family")

        # collects every member's products
        products = [] 

        for member in members:
            owner = store.collection("users").document(member).get().to_dict() or {}
            owner_name = owner.get("firstName") or owner.get("email")

            products_ref = (
                store.collection("users")
                .document(member)
                .collection("products")
            )
            
            for document in products_ref.stream():
                data = document.to_dict()

                if data.get("outcome", ProductOutcome.active.value) != ProductOutcome.active.value:
                    continue

                products.append({"id": document.id, **data, "ownerId": member, "ownerName": owner_name})

        return products

    # reference to a product in the caller's or a family member's collection
    def find_product_ref(self, uid: str, product_id: str):
        for member in family_actions.get_family_uids(uid) or [uid]:
            product_ref = store.collection("users").document(member).collection("products").document(product_id)

            if product_ref.get().exists:
                return product_ref
        raise HTTPException(status_code=404, detail="Product Not Found")

    # making a user delete a product based on its id
    # reference: https://firebase.google.com/docs/firestore/manage-data/delete-data#python_2
    def delete_product(self, uid: str, product_id: str):
        products_ref = (
            store.collection("users")
            .document(uid)
            .collection("products")
            .document(product_id)
        )

        product = products_ref.get()
        print(product)

        products_ref.delete()

        return {"message": "Product of that id has been deleted"}

    # making a user update a product based on its id
    # reference: https://firebase.google.com/docs/firestore/manage-data/add-data#update-data
    def update_product(self, uid: str, product_id: str, product: ProductUpdate):
        # products_ref = (
        #     store.collection("users")
        #     .document(uid)
        #     .collection("products")
        #     .document(product_id)
        # )

        #products_ref = self.find_product_ref(uid, product_id)

        update_data = product.model_dump(exclude_unset=True, exclude_none=True)

        # checking before Firestore checks
        if not update_data:
            raise HTTPException(status_code=422, detail="Nothing to update")

        # will return 404 if missing
        products_ref = self.find_product_ref(uid, product_id)

        # same rules and message as mark_product_outcome
        current = products_ref.get().to_dict() or {}

        if current.get("outcome", ProductOutcome.active.value) != ProductOutcome.active.value:
            raise HTTPException(status_code=409, detail="Product Already Marked")

        # Edit always sends the name so only redo the type on a real rename
        if "name" in update_data and update_data["name"] != current.get("name"):
            product_type, product_type_source = normalize_name(update_data["name"])
            update_data["productType"] = product_type
            update_data["productTypeSource"] = product_type_source

        # keeps the category picked in Edit
        # if product.name is not None:
        #     product_type, product_type_source = normalize_name(product.name)
        #     update_data["productType"] = product_type
        #     update_data["productTypeSource"] = product_type_source

        products_ref.update(update_data)

        return {"id": product_id, "message": "Product updated"}

    # marking a product as consumed or wasted (analytics)
    # reference: https://firebase.google.com/docs/firestore/manage-data/add-data#server_timestamp
    # reference: https://firebase.google.com/docs/firestore/manage-data/transactions#python
    def mark_product_outcome(self, uid: str, product_id: str, outcome: ProductOutcome, waste_reason: Optional[WasteReason] = None, quantity: Optional[int] = None):

        # user can only mark consumed or wasted
        if outcome not in (ProductOutcome.consumed, ProductOutcome.wasted):
            raise HTTPException(status_code=422, detail="Outcome must be consumed or wasted")

        # a wasted product error checking
        if outcome == ProductOutcome.wasted and waste_reason is None:
            raise HTTPException(status_code=422, detail="Waste reason is required when marking wasted")

        if outcome == ProductOutcome.consumed and waste_reason is not None:
            raise HTTPException(status_code=422, detail="Waste reason is only allowed when marking wasted")

    
        product_ref = self.find_product_ref(uid, product_id)

        outcome_fields = {
            "outcome": outcome.value,
            "outcomeAt": firestore.SERVER_TIMESTAMP,
            "wasteReason": waste_reason.value if waste_reason else None
        }

        # reading, check and write together so two family members can't mark the same units
        # https://firebase.google.com/docs/firestore/manage-data/transactions#python
        @firestore.transactional
        def mark(transaction):
            data = product_ref.get(transaction=transaction).to_dict()

            if data.get("outcome", ProductOutcome.active.value) != ProductOutcome.active.value:
                raise HTTPException(status_code=409, detail="Product Already Marked")

            quantity_left = data.get("quantity") or 1
            quantity_marked = quantity or quantity_left

            if quantity_marked > quantity_left:
                raise HTTPException(status_code=422, detail="Quantity is more than what is left")

            if quantity_marked == quantity_left:
                transaction.update(product_ref, outcome_fields)
            else:
                # the product logged keeps what is left, a copy of it holds the marked units
                transaction.update(product_ref, {"quantity": quantity_left - quantity_marked})
                transaction.set(product_ref.parent.document(), {**data, "quantity": quantity_marked, **outcome_fields, "splitFrom": product_id})

            return quantity_left - quantity_marked

        quantity_remaining = mark(store.transaction())

        # the product can belong to another family member, so their counts are refreshed
        # This find the uid of the user who owns the product
        owner_uid = product_ref.parent.parent.id
        analytics_actions.refresh_user_counts(owner_uid)

        return {"id": product_id, "outcome": outcome.value, "wasteReason": waste_reason.value if waste_reason else None, "remainingQuantity": quantity_remaining, "message": "Product Marked"}

    # barcode methods
    # maps OFF's categories_tags to one of our ProductCategory values.
    # tags are (en:Petit-déjeuners, fr:Nutella) for example
    # set intersection (&): https://docs.python.org/3/library/stdtypes.html#frozenset.intersection
    def map_category(self, tags: list[str] | None) -> ProductCategory:
        if not tags:
            return ProductCategory.other

        en_tags = {tag.lower()[3:] for tag in tags if tag.lower().startswith("en:")}

        for category, keywords in category_priority:
            if en_tags & keywords:
                return category

        return ProductCategory.other

    # falls back to the barcode tags when the type is "other"
    def pick_category(self, product_type: Optional[str], category_tags: Optional[list[str]]) -> ProductCategory:
        if product_type:
            category = PRODUCT_TYPES[product_type]["category"]
            if category != "other":
                return ProductCategory(category)

        return self.map_category(category_tags)

    def get_barcode_details(self, barcode: str) -> Product:

        try:
            raw = openfoodfacts.fetch_product(barcode)
        except openfoodfacts.BarcodeNotFoundError:
            raise HTTPException(status_code=404, detail="Product not found, add manually")
        except openfoodfacts.BarcodeOverloadedError:
            raise HTTPException(status_code=503, detail="Barcode service busy, try again")
        except openfoodfacts.BarcodeTimeoutError:
            raise HTTPException(status_code=504, detail="Barcode service timed out")
        except openfoodfacts.BarcodeUpstreamError:
            raise HTTPException(status_code=502, detail="Barcode service unavailable")

        product_name = raw.get("product_name") or ""
        categories_tags = raw.get("categories_tags")
        product_type, product_type_source = normalize_name(product_name, categories_tags)

        return Product(
            name=product_name,
            quantity=1,
            createdAt=datetime.now(timezone.utc).isoformat(),
            category=self.map_category(categories_tags),
            productType=product_type,
            productTypeSource=product_type_source,
            categoryTags=categories_tags,
        )

    # allergens and diet flags left out until the app needs them
    def get_product_types(self, version: Optional[int]):
        if version == VERSION:
            return {"upToDate": True}

        types = []
        for key, product_type in PRODUCT_TYPES.items():
            types.append({
                "key": key,
                "name": product_type["name"],
                "synonyms": product_type["synonyms"],
                "parents": product_type["parents"],
                "category": product_type["category"],
                #all fields only have potential value so we do a get, rest is handled by frontend if missing 
                "pantryGuidance": product_type.get("pantryGuidance"),
                "fridgeGuidance": product_type.get("fridgeGuidance"),
                "pantryTips": product_type.get("pantryTips"),
                "fridgeTips": product_type.get("fridgeTips")
            })

        return {"version": VERSION, "types": types}

    def resolve_product_type(self, name: str, category_tags: Optional[list[str]] = None):
        product_type, product_type_source = normalize_name(name, category_tags)
        return {
            "productType": product_type,
            "productTypeSource": product_type_source,
        }
    
    #TODO: Further logic could be implemented to use previous waste reasons 
    #ref timezones https://stackoverflow.com/questions/55714631/firestore-timestamp-fromdate-not-utc
    #              https://stackoverflow.com/questions/2331592/why-does-datetime-datetime-utcnow-not-contain-timezone-information 
    #ref timedelta https://www.geeksforgeeks.org/python/python-datetime-timedelta-function/
    def get_waste_diagnostic(self, uid: str, diagnostic_product: str):
            
            #getting specific product we are evaluating on
            # product_ref = (
            #     store.collection("users")
            #     .document(uid)
            #     .collection("products")
            #     .document(diagnostic_product)
            # )
            product_ref = self.find_product_ref(uid, diagnostic_product)
            
            # product_document = product_ref.get()

            # if product_document.exists == False:
            #     raise HTTPException(
            #         status_code=status.HTTP_404_NOT_FOUND, 
            #         detail="Product does not exist")

            # product = product_ref.get().to_dict()

            product = product_ref.get().to_dict() or {}

            category = product.get("category")
            quantity = product.get("quantity") or 0
            created_at = product.get("createdAt")
            expiration = product.get("dateExpiration")


            #getting product in categorie to calculate the average
            # products_ref = (
            # store.collection("users")
            # .document(uid)
            # .collection("products")
            # )
            # .parent parmeter is the owner's products collection, so averages use the owner's history
            products_ref = product_ref.parent

            #https://firebase.google.com/docs/firestore/query-data/get-data
            #https://firebase.google.com/docs/firestore/query-data/get-data#get_all_documents_in_a_collection
            products_document = products_ref.stream()

            category_products = []
            if category is not None:
                for document in products_document:
                    data = document.to_dict()

                    #filter out own product as well as products not in the selected category
                    if data.get("category") == category and document.id != diagnostic_product:
                        category_products.append({"id": document.id, **data})

            avg = 0
            large_diff = False
            wasted_count = 0

            avg_stored_wrong = 0
            stored_wrong = False

            if len(category_products) != 0:
                for document in category_products:
                    # other products may be missing quantity
                    avg += document.get("quantity") or 0

                    if document.get("outcome") == "wasted":
                        wasted_count += 1
                        if document.get("wasteReason") == "storedWrong":
                            avg_stored_wrong += 1

                avg = avg / len(category_products)

                #checking what percentage of products are stored wrong, if it is abnormally high, we suggest this
                if wasted_count != 0 and avg_stored_wrong != 0 and wasted_count >= 5:
                    stored_wrong_percentage = avg_stored_wrong / wasted_count
                    if stored_wrong_percentage > 0.5:
                        stored_wrong = True
                #trigger if the quantity is double that of the average and we have sufficient existing products logged
                #avg > 0 guards against dividing by zero when every quantity is 0
                if avg > 0 and quantity / avg >= 2 and len(category_products) > 5:
                    large_diff = True

            #having difference of time available
            time = datetime.now(timezone.utc)
            #just a guard, this should not be able to happen
            if created_at is None:
                return WasteReason.other
            #produce scenario
            if expiration is None:

                    # if we see product was added very recently, it was likely in error
                # this goes first and should take priority over any other cases
                if time - created_at <= timedelta(minutes=10):
                    return WasteReason.addedByMistake

                # bought too much
                if large_diff:
                    return WasteReason.boughtTooMuch

                if stored_wrong:
                    return WasteReason.storedWrong
                
                if time - created_at >= timedelta(days=14) and category == "produce":
                    return WasteReason.forgot
                
                if time - created_at >= timedelta(days=2) and category == "produce":
                    return WasteReason.spoiledEarly
                
                return WasteReason.other
            else:

                # if we see product was added very recently, it was likely in error
                # this goes first and should take priority over any other cases
                if time - created_at <= timedelta(minutes=10):
                    return WasteReason.addedByMistake

                # bought too much
                if large_diff:
                    return WasteReason.boughtTooMuch
                    
                time_since_creation = time - created_at
                time_to_expiry = time - expiration

                #a baseline to see if product is expired, so we dont have to keep checking
                is_expired = expiration < time

                #Stored Wrong
                if is_expired == False and stored_wrong:
                    return WasteReason.storedWrong

                #Bad Quality
                if is_expired == False and time_to_expiry <= timedelta(days=-2) and time_since_creation < timedelta(days=1):
                    return WasteReason.badQuality             
                
                #Forgot about product
                #if they have not marked it wasted for 3 days since expiry time, we suggest it may have been forgotten
                if is_expired and time_to_expiry >= timedelta(days=3):
                    return WasteReason.forgot
                
                #Spoiled Early
                #if there is still 2 days to expiry, and they are marking wasted, we should suggest spoiled early.
                if is_expired == False and time_to_expiry <= timedelta(days=-2):
                    return WasteReason.spoiledEarly
                
                #Expired
                #picks up if product is expired and no other cases above fit
                if is_expired:
                    return WasteReason.expired
                
                #Baseline return if it doesn't fit any cases.
                #if other is returned, I will make it not trigger the diagnostic in the UI
                return WasteReason.other
    

product_actions = ProductActions()
