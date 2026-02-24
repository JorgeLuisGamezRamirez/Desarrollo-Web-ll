"""
database.py
-----------
Configura la conexión a SQLite usando SQLAlchemy.
- engine: el "motor" que habla con el archivo veterinaria.db
- SessionLocal: fábrica de sesiones (una por petición HTTP)
- Base: clase padre de todos los modelos ORM
"""

from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

# Ruta del archivo de base de datos SQLite
DATABASE_URL = "sqlite:///./veterinaria.db"

# Crear el motor. check_same_thread=False es necesario para SQLite + FastAPI
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)

# Fábrica de sesiones: cada petición abre y cierra la suya
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Clase base de la que heredarán todos los modelos
Base = declarative_base()


def get_db():
    """
    Generador que proporciona una sesión de BD por petición.
    FastAPI lo usa como Dependency Injection (con Depends).
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
