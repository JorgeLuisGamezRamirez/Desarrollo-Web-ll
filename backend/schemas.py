"""
schemas.py
----------
Schemas de Pydantic: definen la "forma" de los datos que entran y salen de la API.
Pydantic valida automáticamente que los datos sean del tipo correcto.

Convención de nombres:
    - XxxBase     → campos comunes
    - XxxCreate   → lo que el cliente ENVÍA (sin id ni timestamps)
    - XxxResponse → lo que la API DEVUELVE (incluye id y relaciones)
"""

from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import date


# ══════════════════════════════════════════════════════════════════════════════
# CLIENTE
# ══════════════════════════════════════════════════════════════════════════════

class ClienteBase(BaseModel):
    nombre:   str = Field(..., min_length=2, max_length=100, examples=["María López"])
    telefono: str = Field(..., pattern=r"^\d{10}$",          examples=["5512345678"])
    email:    str = Field(...,                               examples=["maria@email.com"])


class ClienteCreate(ClienteBase):
    """Schema para registrar un nuevo cliente."""
    pass


class ClienteResponse(ClienteBase):
    """Schema de respuesta con ID."""
    id: int

    class Config:
        from_attributes = True   # permite leer desde modelos ORM


class ClienteConMascotasResponse(ClienteBase):
    """Schema de respuesta de un cliente con su lista de mascotas anidada."""
    id:         int
    mascotas:   List["MascotaResponse"] = []

    class Config:
        from_attributes = True


# ══════════════════════════════════════════════════════════════════════════════
# MASCOTA
# ══════════════════════════════════════════════════════════════════════════════

class MascotaBase(BaseModel):
    nombre:      str            = Field(..., min_length=1, max_length=60, examples=["Fido"])
    especie:     str            = Field(..., examples=["Perro"])
    raza:        Optional[str]  = Field(None, examples=["Labrador"])
    edad:        Optional[int]  = Field(None, ge=0, le=50, examples=[3])
    edad_meses:  Optional[int]  = Field(None, ge=0, le=11, examples=[6])
    cliente_id: int


class MascotaCreate(MascotaBase):
    """Schema para registrar una nueva mascota."""
    pass


class MascotaResponse(MascotaBase):
    """Schema de respuesta con ID."""
    id: int

    class Config:
        from_attributes = True


# ══════════════════════════════════════════════════════════════════════════════
# CITA
# ══════════════════════════════════════════════════════════════════════════════

class CitaCreate(BaseModel):
    """Datos necesarios para agendar una cita."""
    mascota_id: int
    cliente_id: int
    fecha:      date = Field(..., examples=["2026-03-15"])
    hora:       str  = Field(..., pattern=r"^\d{2}:\d{2}$", examples=["09:00"])
    motivo:     str  = Field(..., min_length=5, max_length=255,
                             examples=["Vacunación anual"])


class CitaCancelar(BaseModel):
    """Datos para cancelar una cita."""
    motivo_cancelacion: str = Field(..., min_length=5, max_length=255,
                                    examples=["El dueño no puede asistir"])


class CitaReprogramar(BaseModel):
    """Datos para reprogramar una cita a una nueva fecha/hora."""
    nueva_fecha: date = Field(..., examples=["2026-03-18"])
    nueva_hora:  str  = Field(..., pattern=r"^\d{2}:\d{2}$", examples=["11:00"])


class CitaResponse(BaseModel):
    """Schema completo de respuesta de una cita."""
    id:                 int
    mascota_id:         int
    cliente_id:         int
    fecha:              date
    hora:               str
    motivo:             str
    estado:             str
    motivo_cancelacion: Optional[str] = None
    # Datos anidados para mostrar nombres en el frontend
    mascota:            Optional[MascotaResponse] = None
    cliente:            Optional[ClienteResponse] = None

    class Config:
        from_attributes = True


# ══════════════════════════════════════════════════════════════════════════════
# DISPONIBILIDAD
# ══════════════════════════════════════════════════════════════════════════════

class SlotInfo(BaseModel):
    """Información de capacidad de un horario específico."""
    hora:          str
    ocupados:      int   # cuántas citas ya hay (0, 1, 2 o 3)
    disponibles:   int   # cupos restantes
    lleno:         bool  # True si ocupados >= MAX_POR_SLOT


class DisponibilidadResponse(BaseModel):
    """Respuesta del endpoint de slots disponibles."""
    fecha:   date
    max_por_slot: int              # capácidad máxima por horario
    slots:   List[SlotInfo]        # todos los slots con su estado


# ══════════════════════════════════════════════════════════════════════════════
# NOTIFICACIONES
# ══════════════════════════════════════════════════════════════════════════════

class NotificacionResponse(BaseModel):
    """Schema de respuesta de una notificación registrada."""
    id:             int
    cita_id:        int
    tipo:           str             # confirmacion | recordatorio | cancelacion
    mensaje:        str
    whatsapp_link:  str
    enviado:        str             # "si" | "no"
    created_at:     Optional[str] = None
    cita:           Optional[CitaResponse] = None   # datos anidados: cliente + mascota

    class Config:
        from_attributes = True

