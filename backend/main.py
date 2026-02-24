"""
main.py
-------
Punto de entrada de la API FastAPI.
Aquí se definen todas las rutas (endpoints) y se conecta todo:
    database → models → crud → schemas → rutas HTTP
"""

from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from datetime import date, timedelta
from typing import List, Optional

import models
import schemas
import crud
import notifications
import reports
from database import engine, get_db

# ─── Crea las tablas en SQLite al iniciar (si no existen) ─────────────────────
models.Base.metadata.create_all(bind=engine)

# ─── Instancia de la aplicación ───────────────────────────────────────────────
app = FastAPI(
    title="Veterinaria PetCare API",
    description="API REST para gestión de citas veterinarias",
    version="1.0.0",
)

# ─── CORS: permite que el frontend Astro (puerto 4321) llame a esta API ───────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4321", "http://127.0.0.1:4321"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ══════════════════════════════════════════════════════════════════════════════
# RAÍZ / SALUD
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/", tags=["Salud"])
def raiz():
    """Comprueba que la API está en línea."""
    return {"status": "ok", "mensaje": "Bienvenido a Veterinaria PetCare API 🐾"}


# ══════════════════════════════════════════════════════════════════════════════
# CLIENTES
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/clientes/", response_model=List[schemas.ClienteResponse], tags=["Clientes"])
def listar_clientes(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """Obtiene todos los clientes registrados."""
    return crud.get_clientes(db, skip=skip, limit=limit)


@app.get("/clientes/con-mascotas", response_model=List[schemas.ClienteConMascotasResponse], tags=["Clientes"])
def listar_clientes_con_mascotas(
    skip: int = 0,
    limit: int = 200,
    db: Session = Depends(get_db)
):
    """Obtiene todos los clientes con su lista de mascotas anidada."""
    return crud.get_clientes(db, skip=skip, limit=limit)


@app.post("/clientes/", response_model=schemas.ClienteResponse, tags=["Clientes"])
def registrar_cliente(cliente: schemas.ClienteCreate, db: Session = Depends(get_db)):
    """Registra un cliente nuevo o devuelve el existente si el email/teléfono ya está en uso."""
    db_cliente, creado = crud.upsert_cliente(db, cliente)
    return db_cliente


@app.get("/clientes/{cliente_id}", response_model=schemas.ClienteResponse, tags=["Clientes"])
def obtener_cliente(cliente_id: int, db: Session = Depends(get_db)):
    db_cliente = crud.get_cliente(db, cliente_id)
    if not db_cliente:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    return db_cliente


# ══════════════════════════════════════════════════════════════════════════════
# MASCOTAS
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/mascotas/", response_model=List[schemas.MascotaResponse], tags=["Mascotas"])
def listar_mascotas(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Obtiene todas las mascotas registradas."""
    return crud.get_mascotas(db, skip=skip, limit=limit)


@app.post("/mascotas/", response_model=schemas.MascotaResponse, status_code=201, tags=["Mascotas"])
def registrar_mascota(mascota: schemas.MascotaCreate, db: Session = Depends(get_db)):
    """Registra una nueva mascota vinculada a un cliente."""
    # Verifica que el cliente existe
    cliente = crud.get_cliente(db, mascota.cliente_id)
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    db_mascota, _ = crud.upsert_mascota(db, mascota)
    return db_mascota


# ══════════════════════════════════════════════════════════════════════════════
# CITAS — Disponibilidad
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/citas/disponibilidad", response_model=schemas.DisponibilidadResponse, tags=["Citas"])
def ver_disponibilidad(
    fecha: date = Query(..., description="Fecha en formato YYYY-MM-DD", examples=["2026-03-15"]),
    db: Session = Depends(get_db)
):
    """
    Devuelve los slots de tiempo libres y ocupados para una fecha específica.
    El DatePicker del frontend usa este endpoint para filtrar horas ya tomadas.
    """
    return crud.get_slots_disponibles(db, fecha)


# ══════════════════════════════════════════════════════════════════════════════
# CITAS — Agendar
# ══════════════════════════════════════════════════════════════════════════════

@app.post("/citas/agendar", response_model=schemas.CitaResponse, status_code=201, tags=["Citas"])
def agendar_cita(cita: schemas.CitaCreate, db: Session = Depends(get_db)):
    """
    Crea una nueva cita.
    - Verifica que el slot esté disponible antes de guardar.
    - La cita se crea con estado 'pendiente'.
    """
    # Verificar cliente y mascota existen
    cliente = crud.get_cliente(db, cita.cliente_id)
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")

    try:
        nueva_cita = crud.crear_cita(db, cita)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return nueva_cita


# ══════════════════════════════════════════════════════════════════════════════
# CITAS — Cancelar
# ══════════════════════════════════════════════════════════════════════════════

@app.put("/citas/{cita_id}/cancelar", response_model=schemas.CitaResponse, tags=["Citas"])
def cancelar_cita(
    cita_id: int,
    datos: schemas.CitaCancelar,
    db: Session = Depends(get_db)
):
    """
    Cancela una cita existente guardando el motivo.
    Registra automáticamente la notificación en el log.
    """
    cita = crud.cancelar_cita(db, cita_id, datos.motivo_cancelacion)
    if not cita:
        raise HTTPException(status_code=404, detail="Cita no encontrada")

    # ── Auto-registrar notificación de cancelación ──
    tel     = cita.cliente.telefono
    msg     = notifications.construir_mensaje_cancelacion(
        nombre_cliente=cita.cliente.nombre,
        nombre_mascota=cita.mascota.nombre,
        fecha=cita.fecha,
        hora=cita.hora,
        motivo=datos.motivo_cancelacion,
    )
    link_wa = notifications.generar_link_cancelacion(
        nombre_cliente=cita.cliente.nombre,
        nombre_mascota=cita.mascota.nombre,
        fecha=cita.fecha,
        hora=cita.hora,
        motivo=datos.motivo_cancelacion,
        telefono_cliente=tel,
    )
    crud.registrar_notificacion(db, cita.id, "cancelacion", msg, link_wa)

    return cita


# ══════════════════════════════════════════════════════════════════════════════
# CITAS — Reprogramar
# ══════════════════════════════════════════════════════════════════════════════

@app.put("/citas/{cita_id}/reprogramar", tags=["Citas"])
def reprogramar_cita(
    cita_id: int,
    datos: schemas.CitaReprogramar,
    db: Session = Depends(get_db)
):
    """
    Reprograma una cita a una nueva fecha y hora.
    Si el nuevo slot está ocupado, devuelve un error 400 con el siguiente disponible.
    """
    try:
        cita = crud.reprogramar_cita(db, cita_id, datos.nueva_fecha, datos.nueva_hora)
    except ValueError as e:
        # Sugerir el siguiente slot disponible
        siguiente = crud.get_siguiente_slot_disponible(db, datos.nueva_fecha)
        raise HTTPException(
            status_code=400,
            detail={
                "mensaje": str(e),
                "sugerencia": siguiente,
            }
        )

    if not cita:
        raise HTTPException(status_code=404, detail="Cita no encontrada")

    # Construir respuesta con enlace WhatsApp de reprogramación
    msg_repr = notifications.construir_mensaje_reprogramacion(
        nombre_cliente=cita.cliente.nombre,
        nombre_mascota=cita.mascota.nombre,
        nueva_fecha=cita.fecha,
        nueva_hora=cita.hora,
    )
    link_wa = notifications.generar_link_reprogramacion(
        nombre_cliente=cita.cliente.nombre,
        nombre_mascota=cita.mascota.nombre,
        nueva_fecha=cita.fecha,
        nueva_hora=cita.hora,
        telefono_cliente=cita.cliente.telefono,
    )
    crud.registrar_notificacion(db, cita.id, "reprogramacion", msg_repr, link_wa)

    return {
        "cita":           schemas.CitaResponse.model_validate(cita),
        "whatsapp_link":  link_wa,
    }


# ══════════════════════════════════════════════════════════════════════════════
# CITAS — Confirmar (para el administrativo)
# ══════════════════════════════════════════════════════════════════════════════

@app.put("/citas/{cita_id}/confirmar", tags=["Citas"])
def confirmar_cita(cita_id: int, db: Session = Depends(get_db)):
    """
    El administrativo confirma una cita pendiente.
    Registra automáticamente la notificación de confirmación en el log.
    """
    cita = crud.confirmar_cita(db, cita_id)
    if not cita:
        raise HTTPException(status_code=404, detail="Cita no encontrada")

    link_confirmacion = notifications.generar_link_confirmacion(
        nombre_cliente=cita.cliente.nombre,
        nombre_mascota=cita.mascota.nombre,
        fecha=cita.fecha,
        hora=cita.hora,
        telefono_cliente=cita.cliente.telefono,
        motivo=cita.motivo,
    )
    link_recordatorio = notifications.generar_link_recordatorio_48h(
        nombre_cliente=cita.cliente.nombre,
        nombre_mascota=cita.mascota.nombre,
        fecha=cita.fecha,
        hora=cita.hora,
        telefono_cliente=cita.cliente.telefono,
        motivo=cita.motivo,
    )

    # ── Auto-registrar notificación de confirmación ──
    msg_conf = notifications.construir_mensaje_confirmacion(
        nombre_cliente=cita.cliente.nombre,
        nombre_mascota=cita.mascota.nombre,
        fecha=cita.fecha,
        hora=cita.hora,
        motivo=cita.motivo,
    )
    crud.registrar_notificacion(db, cita.id, "confirmacion", msg_conf, link_confirmacion)

    # ── Auto-registrar recordatorio 48h ──
    msg_rec = notifications.construir_mensaje_recordatorio_48h(
        nombre_cliente=cita.cliente.nombre,
        nombre_mascota=cita.mascota.nombre,
        fecha=cita.fecha,
        hora=cita.hora,
        motivo=cita.motivo,
    )
    crud.registrar_notificacion(db, cita.id, "recordatorio", msg_rec, link_recordatorio)

    return {
        "cita":                      schemas.CitaResponse.model_validate(cita),
        "whatsapp_confirmacion":     link_confirmacion,
        "whatsapp_recordatorio_48h": link_recordatorio,
    }


# ══════════════════════════════════════════════════════════════════════════════
# CITAS — Listar (Dashboard admin)
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/citas/", response_model=List[schemas.CitaResponse], tags=["Citas"])
def listar_citas(
    estado: Optional[str] = Query(None, description="Filtrar por estado"),
    fecha:  Optional[date] = Query(None, description="Filtrar por fecha"),
    skip:   int  = 0,
    limit:  int  = 200,
    db: Session  = Depends(get_db)
):
    """
    Lista todas las citas (con filtros opcionales).
    Usado por el dashboard del administrativo.
    """
    return crud.get_citas(db, estado=estado, fecha=fecha, skip=skip, limit=limit)


@app.get("/mis-citas", response_model=List[schemas.CitaResponse], tags=["Citas"])
def buscar_citas_cliente(
    q: str = Query(..., description="Correo electronico o telefono del cliente"),
    db: Session = Depends(get_db),
):
    """
    Devuelve todas las citas de un cliente identificado por su correo o telefono.
    Usado por la pagina Mis Citas para que el cliente gestione sus propias citas.
    """
    q = q.strip()
    cliente = crud.get_cliente_by_email(db, q.lower())
    if not cliente:
        cliente = crud.get_cliente_by_telefono(db, q)
    if not cliente:
        raise HTTPException(
            status_code=404,
            detail="No encontramos ninguna cuenta con ese correo o numero de telefono."
        )
    citas = (
        db.query(models.Cita)
        .filter(models.Cita.cliente_id == cliente.id)
        .order_by(models.Cita.fecha.desc(), models.Cita.hora.desc())
        .all()
    )
    return citas


# ══════════════════════════════════════════════════════════════════════════════
# SIGUIENTE SLOT (helper para frontend de reprogramación)
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/citas/siguiente-disponible", tags=["Citas"])
def siguiente_slot_disponible(
    desde: date = Query(..., description="Buscar desde esta fecha (YYYY-MM-DD)"),
    db: Session = Depends(get_db)
):
    """
    Retorna el primer slot disponible a partir de una fecha.
    Útil para el flujo de reprogramación: "¿Quieres mover tu cita al próximo horario?"
    """
    resultado = crud.get_siguiente_slot_disponible(db, desde)
    if not resultado:
        raise HTTPException(
            status_code=404,
            detail="No hay disponibilidad en los próximos 30 días"
        )
    return resultado


@app.get("/citas/{cita_id}", response_model=schemas.CitaResponse, tags=["Citas"])
def obtener_cita(cita_id: int, db: Session = Depends(get_db)):
    """Obtiene el detalle de una cita por su ID."""
    cita = crud.get_cita(db, cita_id)
    if not cita:
        raise HTTPException(status_code=404, detail="Cita no encontrada")
    return cita


# ══════════════════════════════════════════════════════════════════════════════
# NOTIFICACIONES — Panel de log
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/notificaciones/", response_model=List[schemas.NotificacionResponse], tags=["Notificaciones"])
def listar_notificaciones(
    enviado: Optional[str] = Query(None, description="Filtrar: 'si' o 'no'"),
    skip:    int = 0,
    limit:   int = 200,
    db: Session = Depends(get_db)
):
    """Lista todas las notificaciones del log (para el panel de administración)."""
    return crud.get_notificaciones(db, enviado=enviado, skip=skip, limit=limit)


@app.put("/notificaciones/{notif_id}/marcar-enviada", response_model=schemas.NotificacionResponse, tags=["Notificaciones"])
def marcar_notificacion_enviada(notif_id: int, db: Session = Depends(get_db)):
    """
    Marca una notificación como enviada.
    El administrativo hace clic en el link de WhatsApp y luego marca esta notificación.
    """
    notif = crud.marcar_notificacion_enviada(db, notif_id)
    if not notif:
        raise HTTPException(status_code=404, detail="Notificación no encontrada")
    return notif


# ══════════════════════════════════════════════════════════════════════════════
# REPORTES — PDF y Excel
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/reportes/clientes/pdf", tags=["Reportes"])
def reporte_clientes_pdf(db: Session = Depends(get_db)):
    """Descarga un PDF con todos los clientes y sus mascotas."""
    clientes = crud.get_clientes(db, limit=10000)
    buf = reports.generar_pdf_clientes(clientes)
    headers_resp = {
        "Content-Disposition": "attachment; filename=reporte_clientes.pdf"
    }
    return StreamingResponse(buf, media_type="application/pdf", headers=headers_resp)


@app.get("/reportes/clientes/excel", tags=["Reportes"])
def reporte_clientes_excel(db: Session = Depends(get_db)):
    """Descarga un Excel (.xlsx) con todos los clientes y sus mascotas."""
    clientes = crud.get_clientes(db, limit=10000)
    buf = reports.generar_excel_clientes(clientes)
    headers_resp = {
        "Content-Disposition": "attachment; filename=reporte_clientes.xlsx"
    }
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=headers_resp,
    )


@app.get("/reportes/citas/pdf", tags=["Reportes"])
def reporte_citas_pdf(
    desde: str = Query(..., description="Fecha inicio YYYY-MM-DD"),
    hasta: str = Query(..., description="Fecha fin YYYY-MM-DD"),
    estado: Optional[str] = Query(None, description="pendiente | confirmada | cancelada"),
    db: Session = Depends(get_db),
):
    """Descarga un PDF con las citas en el rango de fechas dado."""
    try:
        desde_date = date.fromisoformat(desde)
        hasta_date = date.fromisoformat(hasta)
    except ValueError:
        raise HTTPException(status_code=400, detail="Fechas inválidas. Usa formato YYYY-MM-DD")

    citas = crud.get_citas_por_rango(db, desde_date, hasta_date, estado=estado)
    buf   = reports.generar_pdf_citas(citas, desde, hasta)
    headers_resp = {
        "Content-Disposition": f"attachment; filename=reporte_citas_{desde}_{hasta}.pdf"
    }
    return StreamingResponse(buf, media_type="application/pdf", headers=headers_resp)


@app.get("/reportes/citas/excel", tags=["Reportes"])
def reporte_citas_excel(
    desde: str = Query(..., description="Fecha inicio YYYY-MM-DD"),
    hasta: str = Query(..., description="Fecha fin YYYY-MM-DD"),
    estado: Optional[str] = Query(None, description="pendiente | confirmada | cancelada"),
    db: Session = Depends(get_db),
):
    """Descarga un Excel (.xlsx) con las citas en el rango de fechas dado."""
    try:
        desde_date = date.fromisoformat(desde)
        hasta_date = date.fromisoformat(hasta)
    except ValueError:
        raise HTTPException(status_code=400, detail="Fechas inválidas. Usa formato YYYY-MM-DD")

    citas = crud.get_citas_por_rango(db, desde_date, hasta_date, estado=estado)
    buf   = reports.generar_excel_citas(citas, desde, hasta)
    headers_resp = {
        "Content-Disposition": f"attachment; filename=reporte_citas_{desde}_{hasta}.xlsx"
    }
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=headers_resp,
    )
