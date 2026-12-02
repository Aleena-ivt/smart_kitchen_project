from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
import httpx

from shopping_service import list_models, list_schemas
from shopping_service.list_db import engine, get_list_db

list_models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Smart Kitchen - Shopping List Service")
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/lists/", response_model=list_schemas.ShoppingListResponse)
async def create_shopping_list(
        request: list_schemas.ShoppingListCreate,
        db: Session = Depends(get_list_db)
):
    all_ingredients = []
    total_cost = 0.0

    async with httpx.AsyncClient() as client:
        # --- СЕТЕВОЕ ВЗАИМОДЕЙСТВИЕ 1: Идем в Сервис Рецептов ---
        # Обратите внимание: вместо 127.0.0.1 мы используем имя контейнера recipe_service
        for recipe_id in request.recipe_ids:
            try:
                response = await client.get(f"http://recipe_service:8001/recipes/{recipe_id}")
                if response.status_code == 200:
                    recipe_data = response.json()
                    all_ingredients.extend(recipe_data["ingredients"])
            except httpx.RequestError:
                raise HTTPException(status_code=500, detail="Recipe Service is unavailable")

        # Убираем дубликаты
        unique_ingredients = list(set(all_ingredients))

        # --- СЕТЕВОЕ ВЗАИМОДЕЙСТВИЕ 2: Идем в Сервис Магазина за ценами ---
        # Здесь также используем имя контейнера store_service
        try:
            store_response = await client.post(
                "http://store_service:8004/prices/",
                json={"ingredients": unique_ingredients}
            )
            if store_response.status_code == 200:
                prices = store_response.json()
                # Суммируем все цены
                total_cost = sum(prices.values())
        except httpx.RequestError:
            print("Store Service is unavailable, total cost set to 0")

    # Сохраняем в нашу базу
    new_list = list_models.ShoppingList(
        user_email="cook@example.com",
        recipe_ids=request.recipe_ids,
        aggregated_items=unique_ingredients,
        total_cost=total_cost
    )
    db.add(new_list)
    db.commit()
    db.refresh(new_list)

    return new_list