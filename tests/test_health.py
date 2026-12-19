def test_health_is_up(client):
    response = client.get("/rag-service/health")

    assert response.status_code == 200
    assert response.json() == {"status": "UP"}


def test_openapi_is_under_the_prefix(client):
    assert client.get("/rag-service/openapi.json").status_code == 200
