from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "River Intelligence API"
    app_version: str = "0.1.0"

    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "riverintel"
    db_user: str = "river"
    db_password: str = "riverpass"

    api_rate_limit_enabled: bool = True
    api_rate_limit_rpm: int = Field(default=120, ge=1)


settings = Settings()
