"""
crud.py
-------
Funciones de acceso a la base de datos (Create, Read, Update, Delete).
Separar la lógica de DB de las rutas de la API hace el código más limpio y testeable.
"""

from sqlalchemy.orm import Session
from sqlalchemy import and_
from datetime import date, timedelta
from typing import List, Optional

import models
import schemas


# ─── Horarios disponibles de la veterinaria ─────────────────────────────────────────────────
TODOS_LOS_SLOTS = [
    "09:00", "10:00", "11:00", "12:00",
    "13:00", "15:00", "16:00", "17:00", "18:00",
]
MAX_POR_SLOT = 3   # máximo de citas simultanéas por horario


# ══════════════════════════════════════════════════════════════════════════════
# DISPONIBILIDAD
# ══════════════════════════════════════════════════════════════════════════════

def get_slots_disponibles(db: Session, fecha: date) -> schemas.DisponibilidadResponse:
    """
    Devuelve todos los slots con su capacidad usada para una fecha.
    Un slot se considera lleno cuando tiene MAX_POR_SLOT citas activas.
    """
    # Citas activas del día (pendiente o confirmada)
    citas_del_dia = db.query(models.Cita).filter(
        and_(
            models.Cita.fecha == fecha,
            models.Cita.estado.in_(["pendiente", "confirmada"])
        )
    ).all()

    # Contar cuántas citas hay por horario
    conteo: dict[str, int] = {hora: 0 for hora in TODOS_LOS_SLOTS}
    for cita in citas_del_dia:
        if cita.hora in conteo:
            conteo[cita.hora] += 1

    slots_info = [
        schemas.SlotInfo(
            hora=hora,
            ocupados=conteo[hora],
            disponibles=MAX_POR_SLOT - conteo[hora],
            lleno=conteo[hora] >= MAX_POR_SLOT,
        )
        for hora in TODOS_LOS_SLOTS
    ]

    return schemas.DisponibilidadResponse(
        fecha=fecha,
        max_por_slot=MAX_POR_SLOT,
        slots=slots_info,
    )


def get_siguiente_slot_disponible(db: Session, desde_fecha: date) -> Optional[dict]:
    """
    Busca el primer slot libre a partir de una fecha dada.
    Un slot está disponible si tiene menos de MAX_POR_SLOT citas.
    """
    fecha_busqueda = desde_fecha
    for _ in range(30):
        disp = get_slots_disponibles(db, fecha_busqueda)
        libres = [s for s in disp.slots if not s.lleno]
        if libres:
            return {"fecha": fecha_busqueda, "hora": libres[0].hora}
        fecha_busqueda += timedelta(days=1)
    return None


# ══════════════════════════════════════════════════════════════════════════════
# CLIENTES
# ══════════════════════════════════════════════════════════════════════════════

def get_clientes(db: Session, skip: int = 0, limit: int = 100) -> List[models.Cliente]:
    return db.query(models.Cliente).offset(skip).limit(limit).all()


def get_cliente(db: Session, cliente_id: int) -> Optional[models.Cliente]:
    return db.query(models.Cliente).filter(models.Cliente.id == cliente_id).first()


def crear_cliente(db: Session, cliente: schemas.ClienteCreate) -> models.Cliente:
    db_cliente = models.Cliente(**cliente.model_dump())
    db.add(db_cliente)
    db.commit()
    db.refresh(db_cliente)
    return db_cliente


def get_cliente_by_email(db: Session, email: str) -> Optional[models.Cliente]:
    """Busca un cliente por email (para detectar duplicados)."""
    return db.query(models.Cliente).filter(models.Cliente.email == email).first()


def get_cliente_by_telefono(db: Session, telefono: str) -> Optional[models.Cliente]:
    """Busca un cliente por teléfono (para detectar duplicados)."""
    return db.query(models.Cliente).filter(models.Cliente.telefono == telefono).first()


def upsert_cliente(db: Session, cliente: schemas.ClienteCreate) -> tuple[models.Cliente, bool]:
    """
    Busca un cliente existente por email o teléfono.
    - Si ya existe -> lo devuelve tal cual (sin modificar).
    - Si no existe -> crea uno nuevo.
    Retorna (cliente, created) donde created=True si fue nuevo.
    """
    existente = get_cliente_by_email(db, cliente.email)
    if not existente:
        existente = get_cliente_by_telefono(db, cliente.telefono)
    if existente:
        return existente, False
    return crear_cliente(db, cliente), True


# ══════════════════════════════════════════════════════════════════════════════
# MASCOTAS
# ══════════════════════════════════════════════════════════════════════════════

def get_mascotas(db: Session, skip: int = 0, limit: int = 100) -> List[models.Mascota]:
    return db.query(models.Mascota).offset(skip).limit(limit).all()


def crear_mascota(db: Session, mascota: schemas.MascotaCreate) -> models.Mascota:
    db_mascota = models.Mascota(**mascota.model_dump())
    db.add(db_mascota)
    db.commit()
    db.refresh(db_mascota)
    return db_mascota


def get_mascota_by_nombre_y_cliente(
    db: Session, nombre: str, especie: str, cliente_id: int
) -> Optional[models.Mascota]:
    """Busca una mascota por nombre, especie y cliente (para detectar duplicados)."""
    return db.query(models.Mascota).filter(
        and_(
            models.Mascota.nombre == nombre,
            models.Mascota.especie == especie,
            models.Mascota.cliente_id == cliente_id,
        )
    ).first()


def upsert_mascota(
    db: Session, mascota: schemas.MascotaCreate
) -> tuple[models.Mascota, bool]:
    """
    Busca mascota existente por nombre + especie + cliente_id.
    - Si ya existe → la devuelve sin modificar.
    - Si no existe → crea una nueva.
    Retorna (mascota, created) donde created=True si fue nueva.
    """
    existente = get_mascota_by_nombre_y_cliente(
        db, mascota.nombre, mascota.especie, mascota.cliente_id
    )
    if existente:
        return existente, False
    return crear_mascota(db, mascota), True


# ══════════════════════════════════════════════════════════════════════════════
# CITAS
# ══════════════════════════════════════════════════════════════════════════════

def get_citas(
    db: Session,
    estado: Optional[str] = None,
    fecha:  Optional[date] = None,
    skip:   int = 0,
    limit:  int = 200,
) -> List[models.Cita]:
    """Lista citas con filtros opcionales de estado y fecha (para el dashboard)."""
    q = db.query(models.Cita)
    if estado:
        q = q.filter(models.Cita.estado == estado)
    if fecha:
        q = q.filter(models.Cita.fecha == fecha)
    return q.order_by(models.Cita.fecha, models.Cita.hora).offset(skip).limit(limit).all()


def get_citas_por_rango(
    db: Session,
    desde: date,
    hasta: date,
    estado: Optional[str] = None,
) -> List[models.Cita]:
    """Lista citas entre dos fechas (inclusivo), con filtro opcional de estado. Para reportes."""
    q = db.query(models.Cita).filter(
        and_(models.Cita.fecha >= desde, models.Cita.fecha <= hasta)
    )
    if estado:
        q = q.filter(models.Cita.estado == estado)
    return q.order_by(models.Cita.fecha, models.Cita.hora).all()


def get_cita(db: Session, cita_id: int) -> Optional[models.Cita]:
    return db.query(models.Cita).filter(models.Cita.id == cita_id).first()


def crear_cita(db: Session, cita: schemas.CitaCreate) -> models.Cita:
    """
    Crea una cita nueva. Verifica que el slot tenga cupo (menos de MAX_POR_SLOT).
    Lanza ValueError si está lleno.
    """
    disp = get_slots_disponibles(db, cita.fecha)
    slot = next((s for s in disp.slots if s.hora == cita.hora), None)
    if not slot or slot.lleno:
        raise ValueError(
            f"El horario {cita.hora} del {cita.fecha} está completo ({MAX_POR_SLOT}/{MAX_POR_SLOT} citas)."
        )

    db_cita = models.Cita(
        **cita.model_dump(),
        estado=models.EstadoCita.pendiente,
    )
    db.add(db_cita)
    db.commit()
    db.refresh(db_cita)
    return db_cita


def cancelar_cita(
    db: Session, cita_id: int, motivo: str
) -> Optional[models.Cita]:
    """Cambia el estado de la cita a 'cancelada' y guarda el motivo."""
    cita = get_cita(db, cita_id)
    if not cita:
        return None
    cita.estado              = models.EstadoCita.cancelada
    cita.motivo_cancelacion  = motivo
    db.commit()
    db.refresh(cita)
    return cita


def confirmar_cita(db: Session, cita_id: int) -> Optional[models.Cita]:
    """Cambia el estado de la cita a 'confirmada'."""
    cita = get_cita(db, cita_id)
    if not cita:
        return None
    cita.estado = models.EstadoCita.confirmada
    db.commit()
    db.refresh(cita)
    return cita


def reprogramar_cita(
    db: Session, cita_id: int, nueva_fecha: date, nueva_hora: str
) -> Optional[models.Cita]:
    """
    Mueve la cita a una nueva fecha/hora (si tiene cupo disponible).
    """
    cita = get_cita(db, cita_id)
    if not cita:
        return None

    # Verifica capacidad del nuevo slot
    disp = get_slots_disponibles(db, nueva_fecha)
    slot = next((s for s in disp.slots if s.hora == nueva_hora), None)
    if not slot or slot.lleno:
        raise ValueError(
            f"El horario {nueva_hora} del {nueva_fecha} está completo ({MAX_POR_SLOT}/{MAX_POR_SLOT} citas)."
        )

    cita.fecha  = nueva_fecha
    cita.hora   = nueva_hora
    cita.estado = models.EstadoCita.pendiente   # vuelve a pendiente
    db.commit()
    db.refresh(cita)
    return cita


# ══════════════════════════════════════════════════════════════════════════════
# NOTIFICACIONES
# ══════════════════════════════════════════════════════════════════════════════

def registrar_notificacion(
    db: Session,
    cita_id: int,
    tipo: str,
    mensaje: str,
    whatsapp_link: str,
) -> models.Notificacion:
    """
    Guarda una notificación en el log.
    Se llama automáticamente al confirmar, cancelar o reprogramar una cita.
    """
    notif = models.Notificacion(
        cita_id=cita_id,
        tipo=tipo,
        mensaje=mensaje,
        whatsapp_link=whatsapp_link,
        enviado="no",
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)
    return notif


def get_notificaciones(
    db: Session,
    enviado: Optional[str] = None,
    skip: int = 0,
    limit: int = 200,
) -> List[models.Notificacion]:
    """Lista todas las notificaciones, con filtro opcional por estado de envío."""
    q = db.query(models.Notificacion).order_by(models.Notificacion.created_at.desc())
    if enviado:
        q = q.filter(models.Notificacion.enviado == enviado)
    return q.offset(skip).limit(limit).all()


def marcar_notificacion_enviada(db: Session, notif_id: int) -> Optional[models.Notificacion]:
    """Marca una notificación como enviada (simula el envío)."""
    notif = db.query(models.Notificacion).filter(models.Notificacion.id == notif_id).first()
    if not notif:
        return None
    notif.enviado = "si"
    db.commit()
    db.refresh(notif)
    return notif

