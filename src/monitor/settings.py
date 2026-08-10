from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """App configuration. GEE credentials are optional on purpose:
    the API must boot and serve precomputed data without them."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    gee_service_account: str = ""
    gee_key_path: str = ""
    gee_project: str = ""
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:3000"]

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_csv(cls, v: object) -> object:
        if isinstance(v, str):
            return [item.strip() for item in v.split(",") if item.strip()]
        return v


settings = Settings()
