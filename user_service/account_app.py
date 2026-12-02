from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy.orm import Session
from jose import jwt
from datetime import datetime, timedelta
import hashlib
import secrets

from user_service import account_models, account_schemas
from user_service.account_db import engine, get_account_db

account_models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Smart Kitchen - Account Service")
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Секретный ключ для кулинарной платформы
SECRET_KEY = "smart_kitchen_secret_key"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30


# --- Замена passlib на надежный hashlib ---
def get_password_hash(password: str) -> str:
    # Генерируем случайную "соль" (16 символов)
    salt = secrets.token_hex(16)
    # Хешируем пароль вместе с солью
    pwd_hash = hashlib.sha256((password + salt).encode()).hexdigest()
    # Возвращаем в формате "соль$хеш"
    return f"{salt}${pwd_hash}"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        salt, pwd_hash = hashed_password.split('$')
        # Считаем хеш от введенного пароля с той же солью
        expected_hash = hashlib.sha256((plain_password + salt).encode()).hexdigest()
        return expected_hash == pwd_hash
    except ValueError:
        return False


# ------------------------------------------

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


@app.post("/register", response_model=account_schemas.AccountResponse)
def register_account(account: account_schemas.AccountCreate, db: Session = Depends(get_account_db)):
    db_account = db.query(account_models.Account).filter(account_models.Account.email == account.email).first()
    if db_account:
        raise HTTPException(status_code=400, detail="Email already registered")

    hashed_password = get_password_hash(account.password)
    new_account = account_models.Account(email=account.email, password_hash=hashed_password)
    db.add(new_account)
    db.commit()
    db.refresh(new_account)
    return new_account


@app.post("/login", response_model=account_schemas.Token)
def login_account(account: account_schemas.AccountLogin, db: Session = Depends(get_account_db)):
    db_account = db.query(account_models.Account).filter(account_models.Account.email == account.email).first()

    if not db_account or not verify_password(account.password, db_account.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password"
        )

    # Вшиваем email гурмана в токен
    access_token = create_access_token(data={"sub": db_account.email, "user_id": db_account.id})
    return {"access_token": access_token, "token_type": "bearer"}