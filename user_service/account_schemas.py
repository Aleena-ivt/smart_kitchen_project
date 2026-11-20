from pydantic import BaseModel, EmailStr

class AccountCreate(BaseModel):
    email: EmailStr
    password: str

class AccountLogin(BaseModel):
    email: EmailStr
    password: str

class AccountResponse(BaseModel):
    id: int
    email: EmailStr

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str