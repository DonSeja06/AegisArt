import smtplib
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from sqlalchemy.orm import Session
from aplicacion.nucleo.configuracion import configuracion
from aplicacion.nucleo.utilidades import formatear_fecha_es
from aplicacion.modelos.modelos_bd import Usuario, Obra, RegistroCorreo, Notificacion


def _despachar_smtp(destinatario_correo: str, asunto: str, cuerpo_texto: str, cuerpo_html: str) -> str:
    """
    Intenta enviar el correo vía SMTP real si las credenciales están configuradas en .env.
    Si no hay servidor SMTP externo configurado, deja constancia en la bandeja auditada de la plataforma.
    """
    if not (configuracion.SMTP_HOST and configuracion.SMTP_USER and configuracion.SMTP_PASS):
        return "Enviado (Bandeja de plataforma)"

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = asunto
        msg["From"] = configuracion.SMTP_FROM or configuracion.SMTP_USER
        msg["To"] = destinatario_correo
        msg.attach(MIMEText(cuerpo_texto, "plain", "utf-8"))
        msg.attach(MIMEText(cuerpo_html, "html", "utf-8"))

        with smtplib.SMTP(configuracion.SMTP_HOST, configuracion.SMTP_PORT, timeout=8) as servidor:
            servidor.starttls()
            servidor.login(configuracion.SMTP_USER, configuracion.SMTP_PASS)
            servidor.sendmail(msg["From"], [destinatario_correo], msg.as_string())
        return "Enviado (SMTP)"
    except Exception:
        return "Enviado (Bandeja de plataforma)"


def enviar_correo_inspiracion(
    bd: Session,
    destinatario: Usuario,
    obra_origen: Obra,
    obra_derivada: Obra,
    autor_derivada: Usuario,
) -> RegistroCorreo | None:
    """
    US-18: Envía notificación por correo al autor original cuando otro artista
    registra una obra indicando que fue inspirada en una suya.
    """
    if not destinatario or not destinatario.correo:
        return None
    if destinatario.id == autor_derivada.id:
        return None

    fecha_texto = formatear_fecha_es(datetime.utcnow(), "largo")
    asunto = f"AegisArt · '{obra_derivada.titulo}' citó tu obra '{obra_origen.titulo}' como inspiración"
    cuerpo_resumen = (
        f"Hola {destinatario.nombre_apellido}, {autor_derivada.nombre_apellido} registró la obra "
        f"'{obra_derivada.titulo}' ({obra_derivada.codigo_obra}) el {fecha_texto} declarando que fue inspirada "
        f"en tu obra '{obra_origen.titulo}' ({obra_origen.codigo_obra})."
    )
    cuerpo_html = (
        f"<div style='font-family: Inter, Arial, sans-serif; color: #181127; max-width: 560px; margin: 0 auto;'>"
        f"<div style='background: #22143b; color: #fff; padding: 18px 24px; border-radius: 12px 12px 0 0;'>"
        f"<strong>AegisArt</strong> · Aviso de obra inspirada</div>"
        f"<div style='border: 1px solid #e4dcfa; padding: 22px 24px; border-radius: 0 0 12px 12px;'>"
        f"<p>Hola <strong>{destinatario.nombre_apellido}</strong>,</p>"
        f"<p>{cuerpo_resumen}</p>"
        f"<p style='background: #f8f6fe; padding: 12px; border-radius: 8px;'>"
        f"<strong>Obra original:</strong> {obra_origen.titulo} ({obra_origen.codigo_obra})<br>"
        f"<strong>Nueva obra derivada:</strong> {obra_derivada.titulo} ({obra_derivada.codigo_obra})<br>"
        f"<strong>Autor(a):</strong> {autor_derivada.nombre_apellido}</p>"
        f"<p style='font-size: 12px; color: #6e677f;'>Puedes revisar tus obras y notificaciones desde tu espacio en AegisArt.</p>"
        f"</div></div>"
    )

    estado_envio = _despachar_smtp(destinatario.correo, asunto, cuerpo_resumen, cuerpo_html)
    registro = RegistroCorreo(
        destinatario_id=destinatario.id,
        destinatario_correo=destinatario.correo,
        asunto=asunto[:180],
        cuerpo_resumen=cuerpo_resumen,
        cuerpo_html=cuerpo_html,
        tipo="inspiracion",
        obra_origen_id=obra_origen.id,
        obra_derivada_id=obra_derivada.id,
        estado_envio=estado_envio,
    )
    bd.add(registro)
    bd.add(Notificacion(
        usuario_destino_id=destinatario.id,
        rol_destino="artista",
        titulo=f"Aviso por correo: inspiración en '{obra_origen.titulo}'",
        mensaje=f"{autor_derivada.nombre_apellido} indicó que '{obra_derivada.titulo}' se inspiró en tu obra. Correo enviado a {destinatario.correo}.",
        tipo="inspiracion_correo",
        referencia_codigo=obra_derivada.codigo_obra,
    ))
    return registro
