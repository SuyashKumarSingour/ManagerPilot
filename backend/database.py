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

use_ssl = os.getenv("MYSQL_SSL", "false").strip().lower() in {
    "1",
    "true",
    "yes",
    "on",
}

connect_args = {}
if use_ssl:
    connect_args = {
        "ssl_verify_cert": True,
        "ssl_verify_identity": True,
        "ssl_ca": os.getenv(
            "MYSQL_SSL_CA",
            "/etc/ssl/certs/ca-certificates.crt",
        ),
    }

engine = create_engine(
    database_url,
    pool_pre_ping=True,
    pool_recycle=300,
    connect_args=connect_args,
)


if __name__ == "__main__":
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
        print("MySQL connection successful!")