from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "riverintel"
    db_user: str = "river"
    db_password: str = "riverpass"

settings = Settings()
