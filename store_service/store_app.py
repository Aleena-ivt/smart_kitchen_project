from fastapi import FastAPI
from pydantic import BaseModel
from typing import List, Dict

app = FastAPI(title="Smart Kitchen - Store Service (Mock)")

# Наша "база данных" магазина с ценами
PRICE_LIST = {
    "свекла": 50.0,
    "капуста": 40.0,
    "мясо": 450.0,
    "заварка": 150.0,
    "вода": 0.0,
    "мята": 30.0,
    "соль": 20.0,
    "сахар": 60.0
}


class IngredientsRequest(BaseModel):
    ingredients: List[str]


@app.post("/prices/")
def get_prices(request: IngredientsRequest) -> Dict[str, float]:
    result = {}
    for item in request.ingredients:
        # Если продукт есть в магазине, берем цену. Если нет — ставим 0.
        price = PRICE_LIST.get(item.lower(), 0.0)
        result[item] = price

    return result