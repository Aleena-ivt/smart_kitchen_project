from sqlalchemy import Column, Integer, String, JSON, Float  # <-- Добавили Float
from shopping_service.list_db import Base

class ShoppingList(Base):
    __tablename__ = "shopping_lists"

    id = Column(Integer, primary_key=True, index=True)
    user_email = Column(String, index=True)
    recipe_ids = Column(JSON)
    aggregated_items = Column(JSON)
    total_cost = Column(Float, default=0.0) # <-- Новая колонка(JSON)