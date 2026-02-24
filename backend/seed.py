# -*- coding: utf-8 -*-
"""
seed.py
-------
Pobla la base de datos con datos de prueba realistas.

Uso:
    python seed.py

Si ya existen datos, pregunta si deseas borrar todo y reemplazar.
"""

import sys
from datetime import date, timedelta

from sqlalchemy.orm import Session
from database import SessionLocal, engine
import models
import notifications as notifs

# Crear tablas si no existen
models.Base.metadata.create_all(bind=engine)

HOY = date.today()

# ─── Clientes ──────────────────────────────────────────────────────────────────
CLIENTES_DATA = [
    {"nombre": "Carlos Mendoza",    "telefono": "5512345678", "email": "carlos.mendoza@gmail.com"},
    {"nombre": "María García",      "telefono": "5523456789", "email": "maria.garcia@gmail.com"},
    {"nombre": "Roberto Hernández", "telefono": "5534567890", "email": "roberto.hernandez@gmail.com"},
    {"nombre": "Ana Flores",        "telefono": "5545678901", "email": "ana.flores@hotmail.com"},
    {"nombre": "Luis Torres",       "telefono": "5556789012", "email": "luis.torres@outlook.com"},
    {"nombre": "Sofía Ramírez",     "telefono": "5567890123", "email": "sofia.ramirez@gmail.com"},
    {"nombre": "Jorge Vázquez",     "telefono": "5578901234", "email": "jorge.vazquez@gmail.com"},
    {"nombre": "Gabriela Morales",  "telefono": "5589012345", "email": "gabriela.morales@yahoo.com"},
]

# ─── Mascotas: (nombre, especie, raza, edad_años, edad_meses) ─────────────────
MASCOTAS_DATA = [
    ("Max",   "Perro", "Labrador Retriever",  4, None),   # → Carlos
    ("Luna",  "Gato",  "Siamés",              2, None),   # → María
    ("Rocky", "Perro", "Bulldog Francés",     5, None),   # → Roberto
    ("Mia",   "Gato",  "Persa",               3, None),   # → Ana
    ("Toby",  "Perro", "Golden Retriever",    1, None),   # → Luis
    ("Coco",  "Perro", "Chihuahua",           6, None),   # → Sofía
    ("Bella", "Gato",  "Angora",           None,  8),     # → Jorge  (8 meses)
    ("Thor",  "Perro", "Pastor Alemán",       3, None),   # → Gabriela
    ("Nala",  "Gato",  "Bengalí",             2, None),   # → Carlos (2da mascota)
    ("Simba", "Perro", "Poodle Toy",          7, None),   # → María  (2da mascota)
    ("Kira",  "Perro", "Husky Siberiano",     4, None),   # → Roberto(2da mascota)
    ("Mochi", "Gato",  "Maine Coon",       None,  5),     # → Ana    (5 meses)
]

# Asignar mascota[i] → cliente[i % 8], con las extras a los primeros 4
MASCOTA_CLIENTE_MAP = [0, 1, 2, 3, 4, 5, 6, 7, 0, 1, 2, 3]

# ─── Configuración de citas ───────────────────────────────────────────────────
# (días_desde_hoy, hora, índice_mascota, motivo, estado)
CITAS_CONFIG = [
    # — Pasadas confirmadas (ya atendidas) —
    (-14, "09:00",  0, "Vacunación anual",                         "confirmada"),
    (-14, "11:00",  1, "Revisión general de rutina",               "confirmada"),
    (-10, "10:00",  2, "Limpieza dental profesional",              "confirmada"),
    (-10, "15:00",  3, "Control de parásitos internos y externos", "confirmada"),
    ( -7, "09:00",  4, "Primera consulta de cachorro",             "confirmada"),
    ( -7, "16:00",  5, "Revisión de piel y pelaje",                "confirmada"),
    ( -5, "10:00",  6, "Control de peso y nutrición",              "confirmada"),
    ( -5, "11:00",  7, "Aplicación de antiparasitarios",           "confirmada"),

    # — Pasadas canceladas —
    ( -8, "13:00",  8, "Revisión oftalmológica",                   "cancelada"),
    ( -3, "17:00",  9, "Consulta por vómitos frecuentes",          "cancelada"),

    # — Hoy —
    (  0, "09:00", 10, "Revisión general de rutina",               "pendiente"),
    (  0, "15:00", 11, "Vacunación anual",                         "confirmada"),

    # — Próximas (pendientes de confirmación) —
    (  1, "10:00",  0, "Seguimiento post-operatorio",              "pendiente"),
    (  1, "11:00",  1, "Consulta por cojera en pata delantera",    "pendiente"),
    (  2, "09:00",  2, "Vacunación anual",                         "pendiente"),
    (  3, "16:00",  3, "Control de peso y nutrición",              "pendiente"),
    (  5, "10:00",  4, "Revisión general de rutina",               "pendiente"),
    (  5, "11:00",  5, "Limpieza dental profesional",              "pendiente"),
    (  7, "09:00",  6, "Revisión de piel y pelaje",                "pendiente"),
    (  7, "15:00",  7, "Aplicación de antiparasitarios",           "pendiente"),
    ( 10, "10:00",  8, "Revisión oftalmológica",                   "pendiente"),
    ( 14, "16:00",  9, "Primera consulta de cachorro",             "pendiente"),
]


def poblar(db: Session):
    # ── Crear clientes ───────────────────────────────────────────────────────
    clientes = []
    for data in CLIENTES_DATA:
        c = models.Cliente(**data)
        db.add(c)
        clientes.append(c)
    db.flush()

    # ── Crear mascotas ───────────────────────────────────────────────────────
    mascotas = []
    for i, (nombre, especie, raza, edad, edad_m) in enumerate(MASCOTAS_DATA):
        cliente_obj = clientes[MASCOTA_CLIENTE_MAP[i]]
        m = models.Mascota(
            nombre=nombre,
            especie=especie,
            raza=raza,
            edad=edad,
            edad_meses=edad_m,
            cliente_id=cliente_obj.id,
        )
        db.add(m)
        mascotas.append((m, cliente_obj))
    db.flush()

    # ── Crear citas + notificaciones ─────────────────────────────────────────
    citas_info = []  # (cita, mascota_obj, cliente_obj)
    for dias, hora, idx_m, motivo, estado in CITAS_CONFIG:
        mascota_obj, cliente_obj = mascotas[idx_m]
        fecha = HOY + timedelta(days=dias)
        cita = models.Cita(
            mascota_id=mascota_obj.id,
            cliente_id=cliente_obj.id,
            fecha=fecha,
            hora=hora,
            motivo=motivo,
            estado=estado,
            motivo_cancelacion="El cliente no pudo asistir" if estado == "cancelada" else None,
        )
        db.add(cita)
        citas_info.append((cita, mascota_obj, cliente_obj))
    db.flush()

    # ── Generar notificaciones según estado ──────────────────────────────────
    for cita, mascota_obj, cliente_obj in citas_info:
        fecha = cita.fecha
        hora  = cita.hora
        nom_c = cliente_obj.nombre
        nom_m = mascota_obj.nombre
        tel   = cliente_obj.telefono

        if cita.estado == "confirmada":
            # Notificacion de confirmacion (ya enviada)
            link_conf = notifs.generar_link_confirmacion(nom_c, nom_m, fecha, hora, tel, cita.motivo)
            db.add(models.Notificacion(
                cita_id=cita.id, tipo="confirmacion",
                mensaje=notifs.construir_mensaje_confirmacion(nom_c, nom_m, fecha, hora, cita.motivo),
                whatsapp_link=link_conf,
                enviado="si",
            ))
            # Recordatorio: enviado si la cita ya paso, pendiente si es futura
            link_rec    = notifs.generar_link_recordatorio_48h(nom_c, nom_m, fecha, hora, tel, cita.motivo)
            enviado_rec = "si" if (fecha - HOY).days < 0 else "no"
            db.add(models.Notificacion(
                cita_id=cita.id, tipo="recordatorio",
                mensaje=notifs.construir_mensaje_recordatorio_48h(nom_c, nom_m, fecha, hora, cita.motivo),
                whatsapp_link=link_rec,
                enviado=enviado_rec,
            ))

        elif cita.estado == "cancelada":
            motivo_can = "El cliente no pudo asistir"
            link_can = notifs.generar_link_cancelacion(
                nom_c, nom_m, fecha, hora, tel, motivo_can
            )
            db.add(models.Notificacion(
                cita_id=cita.id, tipo="cancelacion",
                mensaje=notifs.construir_mensaje_cancelacion(nom_c, nom_m, fecha, hora, motivo_can),
                whatsapp_link=link_can,
                enviado="si",
            ))

    db.commit()

    pend  = sum(1 for c, _, _ in citas_info if c.estado == "pendiente")
    conf  = sum(1 for c, _, _ in citas_info if c.estado == "confirmada")
    canc  = sum(1 for c, _, _ in citas_info if c.estado == "cancelada")
    print("Datos de prueba creados exitosamente.")
    print(f"   * {len(CLIENTES_DATA)} clientes")
    print(f"   * {len(MASCOTAS_DATA)} mascotas")
    print(f"   * {len(CITAS_CONFIG)} citas  ->  {pend} pendientes, {conf} confirmadas, {canc} canceladas")


if __name__ == "__main__":
    db = SessionLocal()
    try:
        total = db.query(models.Cliente).count()
        if total > 0:
            resp = input(
                f"\nYa existen {total} cliente(s) en la BD.\n"
                f"   \u00bfBorrar todo y reemplazar con datos de prueba? (s/N): "
            )
            if resp.strip().lower() != "s":
                print("Operacion cancelada.")
                sys.exit(0)
            # Limpiar en orden (respetar FK)
            db.query(models.Notificacion).delete()
            db.query(models.Cita).delete()
            db.query(models.Mascota).delete()
            db.query(models.Cliente).delete()
            db.commit()
            print("Datos anteriores eliminados.\n")
        poblar(db)
    finally:
        db.close()
