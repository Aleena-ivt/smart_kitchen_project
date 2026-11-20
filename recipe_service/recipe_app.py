from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from recipe_service import recipe_models, recipe_schemas
from recipe_service.recipe_db import engine, get_recipe_db
from recipe_service.auth import get_current_user # <-- ИМПОРТ

recipe_models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Smart Kitchen - Recipe Service")

@app.post("/recipes/", response_model=recipe_schemas.RecipeResponse)
def create_recipe(
    recipe: recipe_schemas.RecipeCreate,
    db: Session = Depends(get_recipe_db),
    current_user: dict = Depends(get_current_user) # <-- ВОТ ЭТА СТРОКА ДОЛЖНА БЫТЬ
):
    db_recipe = recipe_models.Recipe(
        title=recipe.title,
        description=recipe.description,
        ingredients=recipe.ingredients,
        steps=recipe.steps,
        author_email=current_user["email"]
    )
    db.add(db_recipe)
    db.commit()
    db.refresh(db_recipe)
    return db_recipe

@app.get("/recipes/", response_model=List[recipe_schemas.RecipeResponse])
def get_recipes(db: Session = Depends(get_recipe_db)):
    return db.query(recipe_models.Recipe).all()
@app.get("/recipes/{recipe_id}", response_model=recipe_schemas.RecipeResponse)
def get_recipe(recipe_id: int, db: Session = Depends(get_recipe_db)):
    recipe = db.query(recipe_models.Recipe).filter(recipe_models.Recipe.id == recipe_id).first()
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found")
    return recipe