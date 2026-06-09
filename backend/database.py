import os
from sqlmodel import SQLModel, create_engine, Session

# We place the SQLite database file in the workspace directory
DB_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "interview_assistant.db"))
DATABASE_URL = f"sqlite:///{DB_FILE}"

# echo=True prints SQL statements to console (helpful for debugging)
engine = create_engine(DATABASE_URL, echo=False, connect_args={"check_same_thread": False})

def create_db_and_tables():
    # This automatically imports models and creates the tables
    from . import models
    SQLModel.metadata.create_all(engine)
    
    # Run dynamic schema migrations for PerformanceReport columns
    from sqlmodel import text
    with Session(engine) as session:
        # Check if multiple_voice_violations column exists
        try:
            session.exec(text("SELECT multiple_voice_violations FROM performancereport LIMIT 1"))
        except Exception:
            session.rollback()
            print("Migration: Adding security integrity columns to performancereport...")
            try:
                session.exec(text("ALTER TABLE performancereport ADD COLUMN multiple_voice_violations INTEGER DEFAULT 0"))
                session.exec(text("ALTER TABLE performancereport ADD COLUMN device_violations INTEGER DEFAULT 0"))
                session.exec(text("ALTER TABLE performancereport ADD COLUMN integrity_score FLOAT DEFAULT 100.0"))
                session.exec(text("ALTER TABLE performancereport ADD COLUMN integrity_assessment VARCHAR DEFAULT 'PASS'"))
                session.exec(text("ALTER TABLE performancereport ADD COLUMN violations_details_log VARCHAR DEFAULT '[]'"))
                session.commit()
                print("Migration successful: added security integrity columns.")
            except Exception as e:
                session.rollback()
                print(f"Migration error: {e}")

def get_session():
    with Session(engine) as session:
        yield session
