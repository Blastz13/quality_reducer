from pydantic import BaseModel


class ImagesSchema(BaseModel):
    id: int
    unique_code: str
    url: str | None
