from contextlib import asynccontextmanager
from typing import List
from fastapi import FastAPI, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId

from config import settings
from database import connect_to_mongo, close_mongo_connection, get_database
from models import Item, ItemCreate, ItemUpdate


@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_to_mongo()
    yield
    await close_mongo_connection()


app = FastAPI(title="Taller Docker API", version="1.0.0", lifespan=lifespan)


def get_collection(database: AsyncIOMotorDatabase):
    return database["items"]


@app.get("/")
async def root():
    return {"message": "Taller Docker API - FastAPI + MongoDB"}


@app.post("/items/", response_model=Item, status_code=status.HTTP_201_CREATED)
async def create_item(item: ItemCreate):
    database = get_database()
    collection = get_collection(database)
    item_dict = item.model_dump()
    result = await collection.insert_one(item_dict)
    created_item = await collection.find_one({"_id": result.inserted_id})
    return created_item


@app.get("/items/", response_model=List[Item])
async def list_items(skip: int = 0, limit: int = 100):
    database = get_database()
    collection = get_collection(database)
    items = await collection.find().skip(skip).limit(limit).to_list(length=limit)
    return items


@app.get("/items/{item_id}", response_model=Item)
async def get_item(item_id: str):
    database = get_database()
    collection = get_collection(database)
    if not ObjectId.is_valid(item_id):
        raise HTTPException(status_code=400, detail="Invalid item ID")
    item = await collection.find_one({"_id": ObjectId(item_id)})
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    return item


@app.put("/items/{item_id}", response_model=Item)
async def update_item(item_id: str, item_update: ItemUpdate):
    database = get_database()
    collection = get_collection(database)
    if not ObjectId.is_valid(item_id):
        raise HTTPException(status_code=400, detail="Invalid item ID")
    
    update_data = {k: v for k, v in item_update.model_dump().items() if v is not None}
    if not update_data:
        raise HTTPException(status_code=400, detail="No data to update")
    
    result = await collection.find_one_and_update(
        {"_id": ObjectId(item_id)},
        {"$set": update_data},
        return_document=True
    )
    if not result:
        raise HTTPException(status_code=404, detail="Item not found")
    return result


@app.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_item(item_id: str):
    database = get_database()
    collection = get_collection(database)
    if not ObjectId.is_valid(item_id):
        raise HTTPException(status_code=400, detail="Invalid item ID")
    result = await collection.delete_one({"_id": ObjectId(item_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Item not found")
    return None


@app.get("/items/search/{name}", response_model=List[Item])
async def search_items_by_name(name: str, skip: int = 0, limit: int = 100):
    database = get_database()
    collection = get_collection(database)
    items = await collection.find(
        {"name": {"$regex": name, "$options": "i"}}
    ).skip(skip).limit(limit).to_list(length=limit)
    return items