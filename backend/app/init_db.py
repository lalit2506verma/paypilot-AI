from sqlalchemy import inspect

from backend.app.database import Base, engine

# Register all models
import backend.app.models


def initialize_database():
    Base.metadata.create_all(bind=engine)

    inspector = inspect(engine)

    print("Database initialized successfully.")

    print("\nAvailable tables:")

    for table in inspector.get_table_names():
        print(f" - {table}")


if __name__ == "__main__":
    initialize_database()   