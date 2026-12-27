from pydantic import BaseModel, Field


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., min_length=20, max_length=200)


class TokenData(BaseModel):
    user_id: str | None = None
