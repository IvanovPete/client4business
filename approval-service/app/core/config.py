from pydantic_settings import BaseSettings
from typing import Literal


class Settings(BaseSettings):
    app_name: str = "approval-service"
    debug: bool = False

    database_url: str = "sqlite+aiosqlite:///./approval.db"

    # Auth stub config — shared secret for simplicity
    auth_enabled: bool = False

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
