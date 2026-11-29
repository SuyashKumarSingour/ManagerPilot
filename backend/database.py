import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

env_file = Path(__file__).resolve().parent / ".env"
load_dotenv(env_file)

database_url = URL.create(
    drivername="mysql+pymysql",
    username=os.getenv("MYSQL_USER"),
    password=os.getenv("MYSQL_PASSWORD"),
    host=os.getenv("MYSQL_HOST", "127.0.0.1"),
    port=int(os.getenv("MYSQL_PORT", "3306")),
    database=os.getenv("MYSQL_DATABASE", "managerpilot"),
)

engine = create_engine(database_url, pool_pre_ping=True)


if __name__ == "__main__":
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
        print("MySQL connection successful!")