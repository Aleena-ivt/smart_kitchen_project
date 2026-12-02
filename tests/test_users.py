import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from user_service.account_app import app as user_app
from user_service.account_db import Base as UserBase, get_account_db

SQLALCHEMY_DATABASE_URL = "sqlite://"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def override_get_account_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

user_app.dependency_overrides[get_account_db] = override_get_account_db
UserBase.metadata.create_all(bind=engine)

@pytest.fixture(scope="module")
def user_client():
    with TestClient(user_app) as c:
        yield c

def test_register_user(user_client):
    """Тест: регистрация пользователя"""
    response = user_client.post(
        "/register",
        json={"email": "newuser@example.com", "password": "password123"}
    )
    assert response.status_code == 200
    assert response.json()["email"] == "newuser@example.com"

def test_duplicate_registration(user_client):
    """Тест: попытка зарегистрировать того же пользователя"""
    response = user_client.post(
        "/register",
        json={"email": "newuser@example.com", "password": "password123"}
    )
    assert response.status_code == 400
    assert "already registered" in response.json()["detail"]

def test_login_user(user_client):
    """Тест: вход в систему и получение токена"""
    response = user_client.post(
        "/login",
        json={"email": "newuser@example.com", "password": "password123"}
    )
    assert response.status_code == 200
    assert "access_token" in response.json()