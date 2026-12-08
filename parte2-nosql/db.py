import os

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

DB_NAME = "universidade"


def get_client() -> MongoClient:
    mongo_uri = os.getenv("MONGO_URI")
    if not mongo_uri:
        raise ValueError("MONGO_URI não definida no arquivo .env")
    return MongoClient(mongo_uri)


def get_db():
    client = get_client()
    return client, client[DB_NAME]
