"""Central configuration loaded from environment variables."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Börsdata API
    borsdata_api_key: str
    borsdata_base_url: str = "https://apiservice.borsdata.se/v1"

    # PostgreSQL
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "stock_agent"
    db_user: str = "stock_agent"
    db_password: str

    # Logging
    log_level: str = "INFO"

    @property
    def db_url(self) -> str:
        return (
            f"postgresql+psycopg2://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )


# Singleton – importeras överallt i projektet
settings = Settings()
