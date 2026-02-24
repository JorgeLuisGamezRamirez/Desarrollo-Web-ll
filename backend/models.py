"""
models.py
---------
Define las tablas de la base de datos como clases Python (ORM).
SQLAlchemy convierte estas clases en tablas SQLite automáticamente.

Tablas:
    - clientes       → personas dueñas de mascotas
    - mascotas       → animales registrados
    - citas          → citas veterinarias (pendiente | confirmada | cancelada)
    - notificaciones → log de mensajes WhatsApp generados (simulados o enviados)
"""

from sqlalchemy import Column, Integer, String, Date, Time, ForeignKey, DateTime, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum

from database import Base


# ─── Enumeración de estados de una cita ───────────────────────────────────────
class EstadoCita(str, enum.Enum):
    pendiente   = "pendiente"
    confirmada  = "confirmada"
    cancelada   = "cancelada"


# ─── Modelo: Cliente ──────────────────────────────────────────────────────────
class Cliente(Base):
    __tablename__ = "clientes"

    id         = Column(Integer, primary_key=True, index=True)
    nombre     = Column(String(100), nullable=False)
    telefono   = Column(String(20),  nullable=False)          # formato: 5512345678
    email      = Column(String(120), unique=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relación: un cliente tiene muchas mascotas
    mascotas = relationship("Mascota", back_populates="cliente")
    citas    = relationship("Cita",    back_populates="cliente")


# ─── Modelo: Mascota ──────────────────────────────────────────────────────────
class Mascota(Base):
    __tablename__ = "mascotas"

    id          = Column(Integer, primary_key=True, index=True)
    nombre      = Column(String(60),  nullable=False)
    especie     = Column(String(40),  nullable=False)   # Perro, Gato, Ave, etc.
    raza        = Column(String(60),  nullable=True)
    edad        = Column(Integer,     nullable=True)    # en años
    edad_meses  = Column(Integer,     nullable=True)    # en meses (para mascotas < 1 año)
    cliente_id  = Column(Integer, ForeignKey("clientes.id"), nullable=False)

    # Relaciones
    cliente = relationship("Cliente",  back_populates="mascotas")
    citas   = relationship("Cita",     back_populates="mascota")


# ─── Modelo: Cita ─────────────────────────────────────────────────────────────
class Cita(Base):
    __tablename__ = "citas"

    id                 = Column(Integer, primary_key=True, index=True)
    mascota_id         = Column(Integer, ForeignKey("mascotas.id"),  nullable=False)
    cliente_id         = Column(Integer, ForeignKey("clientes.id"),  nullable=False)
    fecha              = Column(Date,    nullable=False)    # YYYY-MM-DD
    hora               = Column(String(5), nullable=False)  # HH:MM  (e.g. "09:00")
    motivo             = Column(String(255), nullable=False)
    estado             = Column(
                            String(20),
                            default=EstadoCita.pendiente,
                            nullable=False
                         )
    motivo_cancelacion = Column(String(255), nullable=True)  # solo si cancela
    created_at         = Column(DateTime(timezone=True), server_default=func.now())

    # Relaciones
    mascota = relationship("Mascota", back_populates="citas")
    cliente = relationship("Cliente", back_populates="citas")


# ─── Modelo: Notificacion ─────────────────────────────────────────────────────
class Notificacion(Base):
    """
    Registro de cada notificación generada para una cita.
    Funciona como un log: guarda el mensaje y el link de WhatsApp.
    El campo 'enviado' simula si el administrativo ya lo mandó o no.
    """
    __tablename__ = "notificaciones"

    id              = Column(Integer, primary_key=True, index=True)
    cita_id         = Column(Integer, ForeignKey("citas.id"), nullable=False)
    tipo            = Column(String(30),  nullable=False)   # confirmacion | recordatorio | cancelacion
    mensaje         = Column(String(500), nullable=False)   # texto del WhatsApp
    whatsapp_link   = Column(String(500), nullable=False)   # url wa.me completa
    enviado         = Column(String(5),   default="no")     # "si" | "no"
    created_at      = Column(DateTime(timezone=True), server_default=func.now())

    cita = relationship("Cita")

