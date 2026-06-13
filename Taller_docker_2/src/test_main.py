import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from motor.motor_asyncio import AsyncIOMotorClient
from bson import ObjectId

from main import app
from config import settings
from database import connect_to_mongo, close_mongo_connection


@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"


@pytest_asyncio.fixture(scope="function")
async def test_client():
    await connect_to_mongo()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    await close_mongo_connection()


@pytest_asyncio.fixture(scope="function")
async def clean_db():
    client = AsyncIOMotorClient(settings.mongodb_url)
    db = client[settings.database_name]
    await db["items"].delete_many({})
    yield db
    await db["items"].delete_many({})
    client.close()


@pytest.mark.asyncio
async def test_create_item(test_client, clean_db):
    item_data = {
        "name": "Test Item",
        "description": "A test item",
        "price": 10.99,
        "quantity": 5
    }
    response = await test_client.post("/items/", json=item_data)
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == item_data["name"]
    assert data["description"] == item_data["description"]
    assert data["price"] == item_data["price"]
    assert data["quantity"] == item_data["quantity"]
    assert "_id" in data


@pytest.mark.asyncio
async def test_list_items(test_client, clean_db):
    items_data = [
        {"name": "Item 1", "description": "First item", "price": 10.0, "quantity": 1},
        {"name": "Item 2", "description": "Second item", "price": 20.0, "quantity": 2},
        {"name": "Item 3", "description": "Third item", "price": 30.0, "quantity": 3},
    ]
    for item in items_data:
        await test_client.post("/items/", json=item)
    
    response = await test_client.get("/items/")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 3


@pytest.mark.asyncio
async def test_get_item(test_client, clean_db):
    item_data = {"name": "Single Item", "description": "Only one", "price": 15.0, "quantity": 10}
    create_response = await test_client.post("/items/", json=item_data)
    created_id = create_response.json()["_id"]
    
    response = await test_client.get(f"/items/{created_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == item_data["name"]
    assert data["_id"] == created_id


@pytest.mark.asyncio
async def test_update_item(test_client, clean_db):
    item_data = {"name": "Original", "description": "Original desc", "price": 10.0, "quantity": 5}
    create_response = await test_client.post("/items/", json=item_data)
    created_id = create_response.json()["_id"]
    
    update_data = {"name": "Updated", "price": 25.0}
    response = await test_client.put(f"/items/{created_id}", json=update_data)
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Updated"
    assert data["price"] == 25.0
    assert data["description"] == "Original desc"


@pytest.mark.asyncio
async def test_delete_item(test_client, clean_db):
    item_data = {"name": "To Delete", "description": "Will be deleted", "price": 5.0, "quantity": 1}
    create_response = await test_client.post("/items/", json=item_data)
    created_id = create_response.json()["_id"]
    
    response = await test_client.delete(f"/items/{created_id}")
    assert response.status_code == 204
    
    get_response = await test_client.get(f"/items/{created_id}")
    assert get_response.status_code == 404


@pytest.mark.asyncio
async def test_get_nonexistent_item(test_client, clean_db):
    fake_id = str(ObjectId())
    response = await test_client.get(f"/items/{fake_id}")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_invalid_item_id(test_client, clean_db):
    response = await test_client.get("/items/invalid-id")
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_search_items_by_name(test_client, clean_db):
    items_data = [
        {"name": "Red Apple", "description": "Fruit", "price": 1.5, "quantity": 10},
        {"name": "Green Apple", "description": "Fruit", "price": 1.5, "quantity": 10},
        {"name": "Banana", "description": "Fruit", "price": 0.5, "quantity": 20},
        {"name": "Red Car", "description": "Vehicle", "price": 20000, "quantity": 1},
    ]
    for item in items_data:
        await test_client.post("/items/", json=item)
    
    response = await test_client.get("/items/search/apple")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    assert all("apple" in item["name"].lower() for item in data)
    
    response = await test_client.get("/items/search/red")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    assert all("red" in item["name"].lower() for item in data)
    
    response = await test_client.get("/items/search/xyz")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 0