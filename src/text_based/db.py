from sqlalchemy import create_engine

from text_based.config import settings

engine = create_engine(settings.database_url, connect_args={"connect_timeout": 10})
