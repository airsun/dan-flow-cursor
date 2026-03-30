from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://danflow:danflow@localhost:5432/danflow"
    DANFLOW_CLAUDE_API_KEY: str = ""
    STATIC_HTML_PATH: str = "/app/static/index.html"

    @property
    def DATABASE_URL_SYNC(self) -> str:
        return self.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")

    model_config = {"env_prefix": "", "case_sensitive": True}


settings = Settings()
