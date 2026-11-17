from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str
    redis_url: str
    model: str = "gpt-4o-mini"
    debug: bool = False
    openai_api_key: SecretStr
    api_key: SecretStr
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
