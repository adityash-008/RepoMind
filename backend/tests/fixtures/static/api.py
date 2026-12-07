from fastapi import APIRouter as Router
from .helpers import fetch_user

api = Router()
__all__ = ["lookup"]

class Reader:
    def fetch(self, key):
        return fetch_user(key)

@api.get("/users/{key}")
async def lookup(key):
    return Reader().fetch(key)
