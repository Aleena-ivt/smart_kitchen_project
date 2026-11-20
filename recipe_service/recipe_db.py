from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Назовем файл базы данных recipe_db.sqlite (для наглядности)
SQLALCHEMY_DATABASE_URL = "sqlite:///./recipe_db.sqlite"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_recipe_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()