from app.firebase import store


def test_create_family(client, uid):

    #family object
    new_family = {"title": "test"}
    #calling the endpoint
    response = client.post("/family", json=new_family)
    #making sure the call was successful
    assert response.status_code == 200

    user_doc = store.collection("users").document(uid).get().to_dict()

    fam_id = user_doc.get("familyId")
    #ensuring the user now has a family id
    assert fam_id is not None

    fam_doc = store.collection("family").document(fam_id)

    fam_ref = fam_doc.get()
    #ensuring the family exists
    assert fam_ref.exists

    fam_obj = fam_ref.to_dict()
    #ensuring the values in the family are as expected
    assert fam_obj["members"] == [uid]
    assert fam_obj["title"] == "test"
    assert fam_obj["ownerId"] == uid
    #cleanup
    fam_doc.delete()

def test_delete_family(client, uid):

    #set up test family
    fam_ref = store.collection("family").document()

    fam_ref.set({
        "members": [uid],
        "title": "test-delete",
        "ownerId": uid
    })
    store.collection("users").document(uid).update({"familyId": fam_ref.id})

    fam_check = fam_ref.get()

    #check it exists as expected prior
    assert fam_check.exists

    response = client.delete("/delete_family")
    #check successful call
    assert response.status_code == 200

    user_doc = store.collection("users").document(uid).get().to_dict()
    fam_id = user_doc.get("familyId")
    #ensure the user no longer has a family id
    assert fam_id is None

    fam_doc = store.collection("family").document(fam_ref.id).get().to_dict()
    #ensure family no longer exists
    assert fam_doc is None






    
    




    



#def test_join_family(client, uid):

#    family_join_code = 

