from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials # <-- Изменили импорт
from jose import JWTError, jwt
from pydantic import BaseModel

SECRET_KEY = "smart_kitchen_secret_key"
ALGORITHM = "HS256"

# Теперь Swagger будет просто просить вставить токен
security = HTTPBearer()

class TokenData(BaseModel):
    email: str | None = None
    user_id: int | None = None

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> dict:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        # Достаем токен из заголовка
        token = credentials.credentials
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        user_id: int = payload.get("user_id")
        if email is None:
            raise credentials_exception
        return {"email": email, "user_id": user_id}
    except JWTError:
        raise credentials_exception