from pydantic import BaseModel
from typing import List

class ShoppingListCreate(BaseModel):
    recipe_ids: List[int]

class ShoppingListResponse(BaseModel):
    id: int
    user_email: str
    recipe_ids: List[int]
    aggregated_items: List[str]
    total_cost: float # <-- Добавили в ответ

    class Config:
        from_attributes = True