from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware  # <-- 1. Добавлен импорт
from sqlalchemy.orm import Session
import httpx

from shopping_service import list_models, list_schemas
from shopping_service.list_db import engine, get_list_db

list_models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Smart Kitchen - Shopping List Service")

# <-- 2. Добавлен middleware для CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Для разработки разрешаем всё
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/lists/", response_model=list_schemas.ShoppingListResponse)
async def create_shopping_list(
        request: list_schemas.ShoppingListCreate,
        db: Session = Depends(get_list_db)
):
    all_ingredients = {}  # Словарь для суммирования: {"свекла": 500, "мясо": 300}
    total_cost = 0.0

    async with httpx.AsyncClient() as client:
        for recipe_id in request.recipe_ids:
            try:
                response = await client.get(f"http://recipe_service:8001/recipes/{recipe_id}")
                if response.status_code == 200:
                    recipe_data = response.json()
                    for ing in recipe_data["ingredients"]:
                        name = ing["name"].lower()
                        amount = ing["amount"]
                        all_ingredients[name] = all_ingredients.get(name, 0) + amount
            except httpx.RequestError:
                raise HTTPException(status_code=500, detail="Recipe Service is unavailable")

        unique_ingredients = list(all_ingredients.keys())

        try:
            store_response = await client.post(
                "http://store_service:8004/prices/",
                json={"ingredients": unique_ingredients}
            )
            if store_response.status_code == 200:
                prices = store_response.json()
                for name, total_amount in all_ingredients.items():
                    price_per_unit = prices.get(name, 0.0)
                    # Предполагаем, что в базе магазина цена указана за 1 единицу (например, 1 кг или 1 шт)
                    # Для простоты считаем, что цена за 100г, если это граммы.
                    # Если unit = "шт", то считаем штуки.
                    total_cost += (price_per_unit / 100) * total_amount  # Условно: 100г = цена
        except httpx.RequestError:
            print("Store Service is unavailable")

    result_items = [f"{name} ({amount}г)" for name, amount in all_ingredients.items()]

    new_list = list_models.ShoppingList(
        user_email="cook@example.com",
        recipe_ids=request.recipe_ids,
        aggregated_items=result_items,
        total_cost=round(total_cost, 2)
    )
    db.add(new_list)
    db.commit()
    db.refresh(new_list)

    return new_list