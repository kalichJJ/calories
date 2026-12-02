from pydantic import BaseModel, Field


class Credentials(BaseModel):
    phone: str = Field(min_length=7, max_length=32)
    password: str = Field(min_length=8, max_length=128)
