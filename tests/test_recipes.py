def test_create_valid_recipe(client):
    """Тест: создание нормального рецепта"""
    response = client.post(
        "/recipes/",
        json={
            "title": "Борщ",
            "description": "Вкусный",
            "ingredients": ["свекла", "мясо", "капуста"],
            "steps": ["Сварить"]
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["title"] == "Борщ"
    assert data["author_email"] == "test@example.com" # Проверяем, что взялся из "токена"

def test_create_unsafe_recipe(client):
    """Тест: проверка на съедобность (бензин)"""
    response = client.post(
        "/recipes/",
        json={
            "title": "Взрывной суп",
            "description": "Опасный",
            "ingredients": ["вода", "бензин"],
            "steps": ["Смешать"]
        }
    )
    assert response.status_code == 422 # Unprocessable Entity
    assert "не является съедобным" in str(response.json())

def test_get_recipes(client):
    """Тест: получение списка рецептов"""
    response = client.get("/recipes/")
    assert response.status_code == 200
    assert len(response.json()) >= 1 # Там должен быть Борщ из первого теста