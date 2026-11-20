from sqlalchemy import Column, Integer, String, Text, JSON
from recipe_service.recipe_db import Base

class Recipe(Base):
    __tablename__ = "recipes"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)
    description = Column(Text, nullable=True)
    ingredients = Column(JSON)
    steps = Column(JSON)
    author_email = Column(String, index=True) # <-- Теперь тут email, а не ID