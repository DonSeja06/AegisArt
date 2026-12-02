import io
import textwrap
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.pdfgen import canvas


def _dibujar_encabezado_y_pie(
    c: canvas.Canvas,
    ancho: float,
    alto: float,
    titulo_header: str,
    subtitulo_header: str,
    texto_pie: str,
) -> float:
    """Dibuja el encabezado institucional AegisArt y pie de página, devolviendo la coordenada Y inicial del cuerpo."""
    c.setFillColor(colors.HexColor("#2D1B4E"))
    c.rect(0, alto - 100, ancho, 100, fill=1, stroke=0)

    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 19)
    c.drawString(40, alto - 50, titulo_header)
    c.setFont("Helvetica", 11)
    c.drawString(40, alto - 75, subtitulo_header)

    c.setFont("Helvetica-Oblique", 9)
    c.setFillColor(colors.HexColor("#666666"))
    c.drawString(40, 45, texto_pie)

    c.setFillColor(colors.HexColor("#1F1635"))
    return alto - 135


def _dibujar_bloque_lineas(c: canvas.Canvas, y: float, titulo: str, lineas: list[str]) -> float:
    """Dibuja una sección titulada con ajuste automático de líneas largas y devuelve la nueva posición Y."""
    c.setFillColor(colors.HexColor("#1F1635"))
    c.setFont("Helvetica-Bold", 13)
    c.drawString(40, y, titulo)
    y -= 22

    c.setFont("Helvetica", 10.5)
    for linea in lineas:
        envueltas = textwrap.wrap(str(linea), width=82) or [""]
        for idx, sub in enumerate(envueltas):
            x = 50 if idx == 0 else 64
            c.drawString(x, y, sub)
            y -= 17
    return y - 10


def generar_pdf_reporte_evidencia(datos_reporte: dict) -> bytes:
    """
    Genera en memoria un archivo PDF pericial con los datos del Certificado y del
    Reporte de Evidencia (US-03 y US-11).
    """
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    ancho, alto = A4

    y = _dibujar_encabezado_y_pie(
        c, ancho, alto,
        "AegisArt · Reporte Pericial de Autoría y Evidencia",
        f"Código de Caso / Reporte: {datos_reporte.get('codigo_caso', 'AEG-2026-003')}",
        "Documento generado automáticamente por AegisArt (2026). Respaldo técnico auditable para reclamos de autoría.",
    )

    y = _dibujar_bloque_lineas(c, y, "1. Certificado de Autoría y Prueba de Génesis (Blockchain)", [
        f"Título de la Obra Original: {datos_reporte.get('titulo_obra', 'Ecos de otro mundo')}",
        f"Autor(a) Registrado(a): {datos_reporte.get('autor', 'Nayeli Castillo')}",
        f"ID del Certificado Digital: {datos_reporte.get('codigo_certificado', 'AEG-2026-0024')}",
        f"Fecha de Registro: {datos_reporte.get('fecha_registro', '18 junio 2026')}",
        f"Huella Criptográfica Original (SHA-256): {datos_reporte.get('hash_original', '')}",
        f"Transacción Blockchain (Hardhat EVM): {datos_reporte.get('tx_blockchain', '')}",
        f"Dirección del Smart Contract: {datos_reporte.get('direccion_contrato', '0x5FbDB2315678afecb367f032d93F642f64180aa3')}",
    ])

    marca_txt = "SÍ (Marca invisible identificada)" if datos_reporte.get("marca_identificada", True) else "No detectada"
    y = _dibujar_bloque_lineas(c, y, "2. Evidencia Técnica de Similitud y Esteganografía (DCT/DWT)", [
        f"Plataforma / Origen Detectado: {datos_reporte.get('plataforma', 'Instagram')}",
        f"URL Analizada: {datos_reporte.get('url_detectada', '')}",
        f"Nivel de Similitud Visual y Semántica (pHash + CLIP): {datos_reporte.get('porcentaje_similitud', 98.2)}%",
        f"Estado de Marca Invisible (DCT/DWT): {marca_txt}",
        f"Hash de la Copia Detectada: {datos_reporte.get('hash_copia', '')}",
        f"Diferencias Visuales Detectadas: {datos_reporte.get('diferencias', '')}",
    ])

    _dibujar_bloque_lineas(c, y, "3. La Historia de tu Obra (Trazabilidad Cronológica)", [
        "• Paso 1: Registro de autoría y blindaje preventivo en AegisArt.",
        "• Paso 2: Coincidencia detectada mediante monitoreo de URL.",
        f"• Paso 3: Similitud calculada del {datos_reporte.get('porcentaje_similitud', 98.2)}% verificada con imageHash y CLIP.",
        "• Paso 4: Evidencia técnica generada para reclamo DMCA / Take-Down o disputa legal.",
    ])

    c.showPage()
    c.save()
    buffer.seek(0)
    return buffer.read()


def generar_pdf_autoria_obra(datos_obra: dict) -> bytes:
    """
    Genera en memoria el Certificado y Reporte de Autoría en PDF para una obra registrada,
    incluyendo blindaje anti-IA, firma DCT/DWT y respaldo criptográfico Blockchain.
    """
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    ancho, alto = A4

    codigo_obra = datos_obra.get("codigo_obra", "OBRA-001")
    codigo_cert = datos_obra.get("codigo_certificado", "Pendiente")
    y = _dibujar_encabezado_y_pie(
        c, ancho, alto,
        "AegisArt · Certificado Digital y Reporte de Autoría",
        f"Obra: {codigo_obra} · Certificado: {codigo_cert}",
        "Constancia técnica de autoría preventiva emitida por AegisArt (2026) con respaldo SHA-256 y Blockchain.",
    )

    lineas_id = [
        f"Título de la Obra: {datos_obra.get('titulo', '')}",
        f"Código de Registro: {codigo_obra}",
        f"Autor(a) Registrado(a): {datos_obra.get('autor', '')}",
        f"Fecha y Hora de Registro: {datos_obra.get('fecha_registro', '')}",
        f"Estado en Plataforma: {datos_obra.get('estado', 'Protegida')}",
    ]
    if datos_obra.get("obra_inspirada_titulo"):
        lineas_id.append(f"Inspiración / Derivación Declarada: {datos_obra['obra_inspirada_titulo']}")
    if datos_obra.get("descripcion"):
        lineas_id.append(f"Descripción: {datos_obra['descripcion']}")
    y = _dibujar_bloque_lineas(c, y, "1. Identificación de la Obra y Autoría", lineas_id)

    prot_ia = (
        f"Activada ({datos_obra.get('nivel_proteccion', 'Equilibrada')} · Perturbación adversarial anti-IA)"
        if datos_obra.get("proteccion_ia_activa")
        else f"Ligera ({datos_obra.get('nivel_proteccion', 'Ligera')})"
    )
    marca_dct = (
        f"Integrada (Firma: {datos_obra.get('firma_dct_dwt', 'N/D')})"
        if datos_obra.get("marca_invisible_activa")
        else "No integrada"
    )
    y = _dibujar_bloque_lineas(c, y, "2. Blindaje Preventivo y Marca Invisible", [
        f"Defensa Adversarial Anti-IA: {prot_ia}",
        f"Esteganografía Frecuencial (DCT/DWT): {marca_dct}",
        f"Formato del Archivo Blindado: {datos_obra.get('formato', 'PNG')} ({datos_obra.get('tamano_mb', 0)} MB)",
    ])

    y = _dibujar_bloque_lineas(c, y, "3. Prueba de Génesis y Certificación Blockchain", [
        f"ID del Certificado Digital: {codigo_cert}",
        f"Red Blockchain: {datos_obra.get('red_blockchain', 'Hardhat Local EVM')} (Bloque #{datos_obra.get('numero_bloque', 1)})",
        f"Dirección del Smart Contract: {datos_obra.get('direccion_contrato', '')}",
        f"Huella Criptográfica Original (SHA-256): {datos_obra.get('hash_sha256', '')}",
        f"Hash de Transacción Blockchain: {datos_obra.get('tx_blockchain', '')}",
    ])

    coincidencias = datos_obra.get("coincidencias", [])
    if coincidencias:
        lineas_vig = [f"Total de coincidencias detectadas asociadas a esta obra: {len(coincidencias)}"]
        for item in coincidencias[:4]:
            lineas_vig.append(
                f"• {item['codigo_caso']} | {item['plataforma']} | {item['porcentaje_similitud']}% similitud | Estado: {item['estado_artista']}"
            )
    else:
        lineas_vig = ["Sin coincidencias de plagio registradas hasta la fecha de emisión de este reporte."]
    _dibujar_bloque_lineas(c, y, "4. Resumen de Vigilancia del Catálogo", lineas_vig)

    c.showPage()
    c.save()
    buffer.seek(0)
    return buffer.read()