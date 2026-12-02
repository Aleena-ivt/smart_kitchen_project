from fastapi import FastAPI, Depends, HTTPException, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from typing import List

from recipe_service import recipe_models, recipe_schemas
from recipe_service.recipe_db import engine, get_recipe_db
from recipe_service.auth import get_current_user

recipe_models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Smart Kitchen - Recipe Service")
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Подключаем шаблонизатор
templates = Jinja2Templates(directory="recipe_service/templates")

# --- UI МАРШРУТЫ (Для браузера) ---

@app.get("/ui", response_class=HTMLResponse)
def view_recipes_ui(request: Request, db: Session = Depends(get_recipe_db)):
    recipes = db.query(recipe_models.Recipe).all()
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"recipes": recipes}
    )

@app.get("/ui/add", response_class=HTMLResponse)
def add_recipe_form_ui(request: Request):
    return templates.TemplateResponse(request=request, name="add_recipe.html")

@app.post("/ui/add")
def process_add_recipe_ui(
    title: str = Form(...),
    description: str = Form(""),
    ingredients: str = Form(...),
    steps: str = Form(...),
    db: Session = Depends(get_recipe_db)
):
    ingredients_list = [i.strip() for i in ingredients.split(",")]
    steps_list = [s.strip() for s in steps.split(",")]

    new_recipe = recipe_models.Recipe(
        title=title,
        description=description,
        ingredients=ingredients_list,
        steps=steps_list,
        author_email="ui_user@example.com"
    )
    db.add(new_recipe)
    db.commit()
    return RedirectResponse(url="/ui", status_code=303)

# --- API МАРШРУТЫ (Для Swagger) ---

@app.post("/recipes/", response_model=recipe_schemas.RecipeResponse)
def create_recipe(
    recipe: recipe_schemas.RecipeCreate,
    db: Session = Depends(get_recipe_db),
    current_user: dict = Depends(get_current_user)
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


@app.delete("/recipes/{recipe_id}")
def delete_recipe(
        recipe_id: int,
        db: Session = Depends(get_recipe_db),
        current_user: dict = Depends(get_current_user)
):
    # Ищем рецепт в базе
    recipe = db.query(recipe_models.Recipe).filter(recipe_models.Recipe.id == recipe_id).first()

    if not recipe:
        raise HTTPException(status_code=404, detail="Рецепт не найден")

    # ПРОВЕРКА ПРАВ: Сравниваем email автора рецепта с email из токена
    if recipe.author_email != current_user["email"]:
        raise HTTPException(
            status_code=403,
            detail="Вы не можете удалить чужой рецепт!"
        )

    db.delete(recipe)
    db.commit()


    return {"message": "Рецепт успешно удален"}


@app.put("/recipes/{recipe_id}", response_model=recipe_schemas.RecipeResponse)
def update_recipe(
        recipe_id: int,
        updated_data: recipe_schemas.RecipeBase,  # Используем базовую схему (без id и автора)
        db: Session = Depends(get_recipe_db),
        current_user: dict = Depends(get_current_user)
):
    # 1. Ищем рецепт
    recipe = db.query(recipe_models.Recipe).filter(recipe_models.Recipe.id == recipe_id).first()
    if not recipe:
        raise HTTPException(status_code=404, detail="Рецепт не найден")

    # 2. ПРОВЕРКА ПРАВ: Только автор может редактировать
    if recipe.author_email != current_user["email"]:
        raise HTTPException(
            status_code=403,
            detail="Вы не можете редактировать чужой рецепт!"
        )

    # 3. Обновляем поля
    recipe.title = updated_data.title
    recipe.description = updated_data.description
    recipe.ingredients = updated_data.ingredients
    recipe.steps = updated_data.steps

    # 4. Сохраняем в базу
    db.commit()
    db.refresh(recipe)

    return recipe