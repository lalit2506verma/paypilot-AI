from pathlib import Path
from sqlalchemy import create_engine, text


# Indentify the root of the project.
BASE_DIR = Path(__file__).resolve().parents[2]

#Define the datbase file location.
DB_PATH = BASE_DIR / "data" / "runtime" / "paypilot.db"

DB_PATH.parent.mkdir(parents=True, exist_ok=True)

DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)

def check_database_connection():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))

    return True    