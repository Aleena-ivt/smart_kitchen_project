from fastapi import FastAPI, Depends, HTTPException, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List

from recipe_service import recipe_models, recipe_schemas
from recipe_service.recipe_db import engine, get_recipe_db
from recipe_service.auth import get_current_user

recipe_models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Smart Kitchen - Recipe Service")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

templates = Jinja2Templates(directory="recipe_service/templates")


# --- UI МАРШРУТЫ ---
@app.get("/ui", response_class=HTMLResponse)
def view_recipes_ui(request: Request, db: Session = Depends(get_recipe_db)):
    recipes = db.query(recipe_models.Recipe).all()
    return templates.TemplateResponse(request=request, name="index.html", context={"recipes": recipes})


@app.get("/ui/add", response_class=HTMLResponse)
def add_recipe_form_ui(request: Request):
    return templates.TemplateResponse(request=request, name="add_recipe.html")


@app.post("/ui/add")
def process_add_recipe_ui(
        title: str = Form(...), description: str = Form(""), ingredients: str = Form(...), steps: str = Form(...),
        db: Session = Depends(get_recipe_db)
):
    # Для UI мы оставим простой формат (через запятую), чтобы не усложнять HTML-шаблон
    ingredients_list = [{"name": i.strip(), "amount": 100, "unit": "г"} for i in ingredients.split(",")]
    steps_list = [s.strip() for s in steps.split(",")]
    new_recipe = recipe_models.Recipe(
        title=title, description=description, ingredients=ingredients_list, steps=steps_list,
        author_email="ui_user@example.com"
    )
    db.add(new_recipe)
    db.commit()
    return RedirectResponse(url="/ui", status_code=303)


# --- API МАРШРУТЫ ---
@app.post("/recipes/", response_model=recipe_schemas.RecipeResponse)
def create_recipe(recipe: recipe_schemas.RecipeCreate, db: Session = Depends(get_recipe_db),
                  current_user: dict = Depends(get_current_user)):
    db_recipe = recipe_models.Recipe(
        title=recipe.title,
        description=recipe.description,
        ingredients=[ing.model_dump() for ing in recipe.ingredients],  # <-- ВАЖНО: превращаем объекты в словари
        steps=recipe.steps,
        author_email=current_user["email"]
    )
    db.add(db_recipe)
    db.commit()
    db.refresh(db_recipe)
    return db_recipe


@app.put("/recipes/{recipe_id}", response_model=recipe_schemas.RecipeResponse)
def update_recipe(
        recipe_id: int, updated_data: recipe_schemas.RecipeBase, db: Session = Depends(get_recipe_db),
        current_user: dict = Depends(get_current_user)
):
    recipe = db.query(recipe_models.Recipe).filter(recipe_models.Recipe.id == recipe_id).first()
    if not recipe:
        raise HTTPException(status_code=404, detail="Рецепт не найден")
    if recipe.author_email != current_user["email"]:
        raise HTTPException(status_code=403, detail="Вы не можете редактировать чужой рецепт!")

    recipe.title = updated_data.title
    recipe.description = updated_data.description
    recipe.ingredients = [ing.model_dump() for ing in updated_data.ingredients]  # <-- ВАЖНО
    recipe.steps = updated_data.steps

    db.commit()
    db.refresh(recipe)
    return recipe


@app.get("/recipes/", response_model=List[recipe_schemas.RecipeResponse])
def get_recipes(db: Session = Depends(get_recipe_db)):
    return db.query(recipe_models.Recipe).all()


@app.get("/recipes/{recipe_id}", response_model=recipe_schemas.RecipeResponse)
def get_recipe(recipe_id: int, db: Session = Depends(get_recipe_db)):
    recipe = db.query(recipe_models.Recipe).filter(recipe_models.Recipe.id == recipe_id).first()
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found")
    return recipe


@app.delete("/recipes/{recipe_id}")
def delete_recipe(recipe_id: int, db: Session = Depends(get_recipe_db), current_user: dict = Depends(get_current_user)):
    recipe = db.query(recipe_models.Recipe).filter(recipe_models.Recipe.id == recipe_id).first()
    if not recipe:
        raise HTTPException(status_code=404, detail="Рецепт не найден")
    if recipe.author_email != current_user["email"]:
        raise HTTPException(status_code=403, detail="Вы не можете удалить чужой рецепт!")
    db.delete(recipe)
    db.commit()
    return {"message": "Рецепт успешно удален"}