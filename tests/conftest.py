import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Импортируем наши приложения и базы
from recipe_service.recipe_app import app as recipe_app
from recipe_service.recipe_db import Base as RecipeBase, get_recipe_db
from recipe_service.auth import get_current_user

# Создаем тестовую базу в памяти (она стирается после тестов)
SQLALCHEMY_DATABASE_URL = "sqlite://"
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Подменяем реальную базу на тестовую
def override_get_recipe_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

# Подменяем проверку токена (чтобы не логиниться каждый раз)
def override_get_current_user():
    return {"email": "test@example.com", "user_id": 1}

# Применяем подмены к приложению
recipe_app.dependency_overrides[get_recipe_db] = override_get_recipe_db
recipe_app.dependency_overrides[get_current_user] = override_get_current_user

RecipeBase.metadata.create_all(bind=engine)

@pytest.fixture(scope="module")
def client():
    with TestClient(recipe_app) as c:
        yield c