from app.firebase import store

def test_get_current_user_info(client, uid):
    response = client.get("/get_user_info")
    assert response.status_code == 200
    #TODO - continue