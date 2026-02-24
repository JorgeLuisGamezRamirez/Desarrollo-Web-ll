# -*- coding: utf-8 -*-
"""
notifications.py
----------------
Sistema de notificaciones vía WhatsApp.

Estrategia: genera enlaces wa.me con mensajes pre-redactados.
El link abre WhatsApp Web/App con el mensaje ya escrito — solo hace falta enviarlo.

En producción, esto se reemplazaría por la API de WhatsApp Business o Twilio.
"""

from urllib.parse import quote
from datetime import date

# Emojis como constantes Unicode (compatibilidad Windows)
EMOJI_MANO    = "\U0001F44B"   # 👋
EMOJI_PATA    = "\U0001F43E"   # 🐾
EMOJI_FECHA   = "\U0001F4C5"   # 📅
EMOJI_NOTA    = "\U0001F4CB"   # 📋
EMOJI_IDEA    = "\U0001F4A1"   # 💡
EMOJI_SONRISA = "\U0001F60A"   # 😊
EMOJI_CAMPA   = "\U0001F514"   # 🔔
EMOJI_AVISO   = "\u26A0\uFE0F" # ⚠️
EMOJI_PERRO   = "\U0001F415"   # 🐕
EMOJI_GATO    = "\U0001F408"   # 🐈
EMOJI_TRISTE  = "\U0001F614"   # 😔
EMOJI_MEMO    = "\U0001F4DD"   # 📝
EMOJI_RELOJ   = "\U0001F550"   # 🕐
EMOJI_CAL_REP = "\U0001F4C5"   # 📅 (reutilizado)


# Horario de atención de la veterinaria (para el mensaje de recordatorio)
NOMBRE_CLINICA  = "Veterinaria PetCare"
TELEFONO_ADMIN  = "5512345678"   # Número de la clínica (10 dígitos, sin +52)


def _limpiar_telefono(telefono: str) -> str:
    """Quita espacios y guiones; añade código de país México (+52) si falta."""
    limpio = telefono.replace(" ", "").replace("-", "").replace("+", "")
    if not limpio.startswith("52"):
        limpio = "52" + limpio
    return limpio


def construir_mensaje_confirmacion(
    nombre_cliente: str,
    nombre_mascota: str,
    fecha: date,
    hora: str,
    motivo: str = "",
) -> str:
    """Construye el texto del mensaje de confirmación de cita."""
    fecha_str    = fecha.strftime("%d/%m/%Y")
    linea_motivo = f"{EMOJI_NOTA} Motivo: *{motivo}*\n" if motivo else ""
    return (
        f"Hola {nombre_cliente} {EMOJI_MANO}, \u00a1tu cita ha sido confirmada! {EMOJI_PATA}\n\n"
        f"{EMOJI_PATA} Mascota: *{nombre_mascota}*\n"
        f"{EMOJI_FECHA} Fecha: *{fecha_str}* a las *{hora}*\n"
        f"{linea_motivo}"
        f"\n{EMOJI_IDEA} *Recuerda traer:*\n"
        f"\u2022 Cartilla de vacunaci\u00f3n\n"
        f"\u2022 Tu mascota con correa/transportadora\n\n"
        f"\u00bfNecesitas cancelar o cambiar? Responde este mensaje "
        f"o ll\u00e1manos al {TELEFONO_ADMIN} {EMOJI_SONRISA}"
    )


def generar_link_confirmacion(
    nombre_cliente: str,
    nombre_mascota: str,
    fecha: date,
    hora: str,
    telefono_cliente: str,
    motivo: str = "",
) -> str:
    """Genera un enlace wa.me para confirmar la cita al cliente."""
    mensaje  = construir_mensaje_confirmacion(nombre_cliente, nombre_mascota, fecha, hora, motivo)
    telefono = _limpiar_telefono(telefono_cliente)
    return f"https://wa.me/{telefono}?text={quote(mensaje)}"


def construir_mensaje_recordatorio_48h(
    nombre_cliente: str,
    nombre_mascota: str,
    fecha: date,
    hora: str,
    motivo: str = "",
) -> str:
    """Construye el texto del recordatorio 48 h antes de la cita."""
    fecha_str    = fecha.strftime("%d/%m/%Y")
    linea_motivo = f"{EMOJI_NOTA} Motivo: *{motivo}*\n" if motivo else ""
    return (
        f"{EMOJI_CAMPA} *Recordatorio de cita* \u2014 {NOMBRE_CLINICA}\n\n"
        f"Hola {nombre_cliente}, te recordamos que *pasado ma\u00f1ana* "
        f"tienes cita para *{nombre_mascota}*.\n\n"
        f"{EMOJI_FECHA} *{fecha_str}* a las *{hora}*\n"
        f"{linea_motivo}"
        f"\n{EMOJI_AVISO} Si necesitas cancelar, av\u00edsanos con al menos 24 h de anticipaci\u00f3n "
        f"al {TELEFONO_ADMIN}.\n\n"
        f"\u00a1Nos vemos pronto! {EMOJI_PERRO}{EMOJI_GATO}"
    )


def generar_link_recordatorio_48h(
    nombre_cliente: str,
    nombre_mascota: str,
    fecha: date,
    hora: str,
    telefono_cliente: str,
    motivo: str = "",
) -> str:
    """
    Genera un enlace wa.me de recordatorio para enviar 48 horas antes de la cita.
    En producción se dispararía con un scheduler (APScheduler o Celery).
    """
    mensaje  = construir_mensaje_recordatorio_48h(nombre_cliente, nombre_mascota, fecha, hora, motivo)
    telefono = _limpiar_telefono(telefono_cliente)
    return f"https://wa.me/{telefono}?text={quote(mensaje)}"


def construir_mensaje_cancelacion(
    nombre_cliente: str,
    nombre_mascota: str,
    fecha: date,
    hora: str,
    motivo: str,
) -> str:
    """Construye el texto del mensaje de cancelación de cita."""
    fecha_str = fecha.strftime("%d/%m/%Y")
    return (
        f"Hola {nombre_cliente} {EMOJI_TRISTE}, tu cita para *{nombre_mascota}* "
        f"del *{fecha_str}* a las *{hora}* ha sido cancelada.\n\n"
        f"{EMOJI_MEMO} Motivo: {motivo}\n\n"
        f"\u00bfQuieres agendar una nueva cita? Ll\u00e1manos al {TELEFONO_ADMIN} "
        f"o visita nuestra p\u00e1gina.\n\n"
        f"\u00a1Que {nombre_mascota} est\u00e9 muy bien! {EMOJI_PATA}"
    )


def generar_link_cancelacion(
    nombre_cliente: str,
    nombre_mascota: str,
    fecha: date,
    hora: str,
    telefono_cliente: str,
    motivo: str,
) -> str:
    """Genera un enlace wa.me notificando la cancelación de la cita."""
    mensaje  = construir_mensaje_cancelacion(nombre_cliente, nombre_mascota, fecha, hora, motivo)
    telefono = _limpiar_telefono(telefono_cliente)
    return f"https://wa.me/{telefono}?text={quote(mensaje)}"


# ─── Reprogramación ───────────────────────────────────────────────────────────

def construir_mensaje_reprogramacion(
    nombre_cliente: str,
    nombre_mascota: str,
    nueva_fecha: date,
    nueva_hora: str,
) -> str:
    """Construye el texto del mensaje de reprogramación de cita."""
    fecha_str = nueva_fecha.strftime("%d/%m/%Y")
    return (
        f"{EMOJI_CAL_REP} *Cita reprogramada* \u2014 {NOMBRE_CLINICA}\n\n"
        f"Hola {nombre_cliente} {EMOJI_MANO}, tu cita para *{nombre_mascota}* "
        f"ha sido reprogramada.\n\n"
        f"{EMOJI_FECHA} Nueva fecha: *{fecha_str}*\n"
        f"{EMOJI_RELOJ} Nueva hora: *{nueva_hora}*\n\n"
        f"\u00bfTienes alguna duda? Responde este mensaje "
        f"o ll\u00e1manos al {TELEFONO_ADMIN}. \u00a1Te esperamos! {EMOJI_PATA}"
    )


def generar_link_reprogramacion(
    nombre_cliente: str,
    nombre_mascota: str,
    nueva_fecha: date,
    nueva_hora: str,
    telefono_cliente: str,
) -> str:
    """Genera un enlace wa.me notificando la reprogramación de la cita."""
    mensaje  = construir_mensaje_reprogramacion(nombre_cliente, nombre_mascota, nueva_fecha, nueva_hora)
    telefono = _limpiar_telefono(telefono_cliente)
    return f"https://wa.me/{telefono}?text={quote(mensaje)}"
