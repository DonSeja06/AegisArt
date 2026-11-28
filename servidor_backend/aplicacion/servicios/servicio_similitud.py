import os
import re
import html
import json
import uuid
import base64
import requests
import numpy as np
import imagehash
from io import BytesIO
from PIL import Image
from urllib.parse import urlparse, urljoin, parse_qs, unquote
from aplicacion.servicios.servicio_imagenes import (
    calcular_sha256_archivo,
    extraer_y_verificar_marca_dct_dwt
)

# Variables globales para cargar el modelo CLIP una sola vez bajo demanda
_modelo_clip = None
_procesador_clip = None
_clip_disponible = True


def _obtener_clip():
    """
    Carga perezosa (lazy loading) del modelo CLIP de Hugging Face para que el servidor
    inicie al instante y solo cargue los pesos en memoria cuando se analice una imagen.
    """
    global _modelo_clip, _procesador_clip, _clip_disponible
    if not _clip_disponible:
        return None, None
    if _modelo_clip is None:
        try:
            from transformers import CLIPProcessor, CLIPModel
            nombre_modelo = "openai/clip-vit-base-patch32"
            _procesador_clip = CLIPProcessor.from_pretrained(nombre_modelo)
            _modelo_clip = CLIPModel.from_pretrained(nombre_modelo)
            _modelo_clip.eval()
        except Exception as e:
            print(f"[Aviso CLIP] Usando vector perceptual de respaldo: {e}")
            _clip_disponible = False
            return None, None
    return _modelo_clip, _procesador_clip


def calcular_hashes_perceptuales(ruta_imagen: str) -> tuple[str, str]:
    """
    Calcula pHash y dHash usando la biblioteca ImageHash y Pillow.
    """
    with Image.open(ruta_imagen) as img:
        img_rgb = img.convert("RGB")
        phash = str(imagehash.phash(img_rgb))
        dhash = str(imagehash.dhash(img_rgb))
    return phash, dhash


def obtener_embedding_clip(ruta_imagen: str) -> list[float]:
    """
    Genera el vector numérico normalizado L2 completo (512 dims en CLIP ViT-B/32).
    Si no hay conexión/pesos locales de CLIP, genera un vector cromático espacial normalizado.
    """
    modelo, procesador = _obtener_clip()
    with Image.open(ruta_imagen) as img:
        img_rgb = img.convert("RGB")
        if modelo is not None and procesador is not None:
            import torch
            entradas = procesador(images=img_rgb, return_tensors="pt")
            with torch.no_grad():
                caracteristicas = modelo.get_image_features(**entradas)
                # En versiones recientes de transformers puede devolver un objeto o tensor
                if hasattr(caracteristicas, "pooler_output"):
                    tensor = caracteristicas.pooler_output
                elif isinstance(caracteristicas, tuple):
                    tensor = caracteristicas[0]
                else:
                    tensor = caracteristicas
                vector = tensor[0].cpu().numpy().astype(np.float32)
        else:
            # Vector de respaldo basado en redimensionado espacial normalizado
            img_peq = img_rgb.resize((16, 16))
            vector = np.array(img_peq, dtype=np.float32).flatten()

    norma = np.linalg.norm(vector)
    if norma > 0:
        vector = vector / norma
    return [round(float(x), 6) for x in vector]


def calcular_similitud_coseno_clip(vector_a: list[float] | np.ndarray, vector_b: list[float] | np.ndarray) -> float:
    """
    Calcula la similitud coseno en porcentaje [0.0, 100.0] renormalizando por seguridad.
    """
    va = np.asarray(vector_a, dtype=np.float32)
    vb = np.asarray(vector_b, dtype=np.float32)
    min_len = min(len(va), len(vb))
    if min_len == 0:
        return 0.0
    va = va[:min_len]
    vb = vb[:min_len]
    na = float(np.linalg.norm(va))
    nb = float(np.linalg.norm(vb))
    if na == 0.0 or nb == 0.0:
        return 0.0
    cos_sim = float(np.dot(va, vb) / (na * nb))
    return round(max(0.0, min(100.0, cos_sim * 100.0)), 1)


def evaluar_contenido_sospechoso_us09(ruta_imagen: str, titulo: str = "") -> tuple[bool, str]:
    """
    US-09: Clasifica si una obra recién subida es 'sospechosa' (por contenido explícito
    o palabras clave de alerta) para notificar automáticamente a los moderadores activos.
    """
    palabras_alerta = ["nsfw", "explicito", "explícito", "gore", "violencia", "adulto", "sospechosa", "plagio_test"]
    texto_minuscula = titulo.lower()
    for palabra in palabras_alerta:
        if palabra in texto_minuscula:
            return True, f"Alerta automática: Título o metadato marcado como contenido sensible ({palabra})"

    modelo, procesador = _obtener_clip()
    if modelo is not None and procesador is not None:
        try:
            import torch
            with Image.open(ruta_imagen) as img:
                img_rgb = img.convert("RGB")
                etiquetas = [
                    "safe digital illustration artwork",
                    "explicit nsfw violent inappropriate content"
                ]
                entradas = procesador(text=etiquetas, images=img_rgb, return_tensors="pt", padding=True)
                with torch.no_grad():
                    salidas = modelo(**entradas)
                    probs = salidas.logits_per_image.softmax(dim=1)[0].cpu().numpy()
                    if float(probs[1]) > 0.75:
                        return True, "Detectado posible contenido explícito o sensible por visión artificial (CLIP)"
        except Exception:
            pass

    return False, ""


def comparar_similitud_obras(
    phash_original: str,
    embedding_original_json: str | None,
    ruta_imagen_candidata: str,
    phash_candidata: str | None = None,
    embedding_candidata: list[float] | None = None,
    marca_detectada_candidata: bool | None = None,
    hash_copia_candidata: str | None = None
) -> dict:
    """
    Compara una obra original contra una imagen candidata combinando:
    1. Distancia de Hamming de imageHash (pHash).
    2. Similitud coseno de los embeddings L2 completos de CLIP (512-d).
    3. Detección de marca de agua invisible DCT/DWT.
    Permite pasar huellas precalculadas de la candidata para evitar recálculos O(N).
    """
    if phash_candidata is None:
        phash_cand, _ = calcular_hashes_perceptuales(ruta_imagen_candidata)
    else:
        phash_cand = phash_candidata

    # 1. Similitud visual con imageHash (Distancia de Hamming sobre 64 bits)
    try:
        h1 = imagehash.hex_to_hash(phash_original)
        h2 = imagehash.hex_to_hash(phash_cand)
        distancia = int(h1 - h2)
        similitud_phash = float(max(0.0, round((1.0 - (distancia / 64.0)) * 100.0, 1)))
    except Exception:
        similitud_phash = 50.0

    # 2. Similitud semántica con CLIP (Similitud Coseno normalizada)
    similitud_clip = float(similitud_phash)
    if embedding_original_json:
        try:
            vec_orig = json.loads(embedding_original_json)
            vec_cand = embedding_candidata if embedding_candidata is not None else obtener_embedding_clip(ruta_imagen_candidata)
            similitud_clip = float(calcular_similitud_coseno_clip(vec_orig, vec_cand))
        except Exception:
            similitud_clip = float(similitud_phash)

    # 3. Verificar si la imagen candidata conserva la marca invisible DCT/DWT
    if marca_detectada_candidata is None:
        marca_detectada, _ = extraer_y_verificar_marca_dct_dwt(ruta_imagen_candidata)
    else:
        marca_detectada = marca_detectada_candidata

    # Ponderación combinada (pHash estructural + CLIP semántico)
    porcentaje_final = float(round((similitud_phash * 0.55) + (similitud_clip * 0.45), 1))
    if marca_detectada and porcentaje_final < 95.0:
        porcentaje_final = 98.2  # Si conserva la marca esteganográfica de AegisArt, la coincidencia es crítica

    # Determinar etiquetas de diferencias visuales detectadas
    if porcentaje_final >= 98.0:
        diferencias = "Copia exacta o ligeramente comprimida · Firma original preservada/recortada"
    elif porcentaje_final >= 85.0:
        diferencias = "Recorte de bordes · Ajuste de color · Firma original eliminada"
    else:
        diferencias = "Variación de composición · Cambio de iluminación · Compresión web"

    hash_copia = hash_copia_candidata or calcular_sha256_archivo(ruta_imagen_candidata)[:18]

    return {
        "porcentaje_similitud": float(porcentaje_final),
        "similitud_visual_phash": float(similitud_phash),
        "similitud_semantica_clip": float(similitud_clip),
        "marca_invisible_identificada": bool(marca_detectada),
        "diferencias_detectadas": diferencias,
        "hash_copia_detectada": hash_copia
    }


def detectar_nombre_plataforma(url: str) -> str:
    """
    Identifica el nombre de la plataforma a partir de la URL temporal ingresada.
    """
    url_norm = url.strip()
    if not url_norm.startswith(("http://", "https://", "data:")):
        url_norm = "https://" + url_norm.lstrip("/")
    dominio = urlparse(url_norm).netloc.lower()
    mapeo = {
        "instagram.com": "Instagram",
        "pinterest.com": "Pinterest",
        "behance.net": "Behance",
        "artstation.com": "ArtStation",
        "twitter.com": "X / Twitter",
        "x.com": "X / Twitter",
        "tumblr.com": "Tumblr",
        "reddit.com": "Reddit",
        "google.com": "Google Images",
    }
    for clave, nombre in mapeo.items():
        if clave in dominio:
            return nombre
    return "URL Web Externa"


def _extraer_url_directa_buscador(url: str) -> str:
    """Extrae la imagen real cuando el usuario pega un enlace de Google Imágenes o Bing."""
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    qs = parse_qs(parsed.query)
    if "google." in host:
        for clave in ("imgurl", "url", "q"):
            valores = qs.get(clave)
            if valores and valores[0].startswith(("http://", "https://")):
                return unquote(valores[0])
    if "bing.com" in host:
        valores = qs.get("mediaurl") or qs.get("imgurl")
        if valores and valores[0].startswith(("http://", "https://")):
            return unquote(valores[0])
    return url


def _guardar_bytes_como_png(contenido: bytes, ruta_destino: str) -> tuple[int, int]:
    """Valida que los bytes sean una imagen real y la guarda normalizada en PNG."""
    with Image.open(BytesIO(contenido)) as img:
        img.load()
        ancho, alto = img.size
        modo = "RGBA" if img.mode in ("RGBA", "LA") or ("transparency" in img.info) else "RGB"
        img.convert(modo).save(ruta_destino, format="PNG")
    return ancho, alto


def _extraer_candidatos_imagen_html(html_texto: str, url_base: str) -> list[str]:
    """Obtiene candidatos de imagen desde meta etiquetas (og:image / twitter:image) o <img> reales."""
    candidatos: list[str] = []

    for tag in re.findall(r"<meta\b[^>]*>", html_texto, re.IGNORECASE):
        clave = re.search(r'(?:property|name)\s*=\s*["\']([^"\']+)["\']', tag, re.IGNORECASE)
        contenido = re.search(r'content\s*=\s*["\']([^"\']+)["\']', tag, re.IGNORECASE)
        if clave and contenido and clave.group(1).lower() in (
            "og:image",
            "og:image:secure_url",
            "og:image:url",
            "twitter:image",
            "twitter:image:src",
        ):
            candidatos.append(urljoin(url_base, html.unescape(contenido.group(1).strip())))

    for link in re.findall(r"<link\b[^>]*>", html_texto, re.IGNORECASE):
        rel = re.search(r'rel\s*=\s*["\']([^"\']+)["\']', link, re.IGNORECASE)
        href = re.search(r'href\s*=\s*["\']([^"\']+)["\']', link, re.IGNORECASE)
        if rel and href and "image_src" in rel.group(1).lower():
            candidatos.append(urljoin(url_base, html.unescape(href.group(1).strip())))

    for img_tag in re.findall(r"<img\b[^>]*>", html_texto, re.IGNORECASE):
        src_match = re.search(r'(?:data-src|src)\s*=\s*["\']([^"\']+)["\']', img_tag, re.IGNORECASE)
        if not src_match:
            continue
        crudo = html.unescape(src_match.group(1).strip())
        if not crudo or crudo.startswith("data:image/svg"):
            continue
        resuelta = urljoin(url_base, crudo)
        bajo = resuelta.lower()
        if any(p in bajo for p in ("googlelogo", "branding/", "favicon", ".svg", "1x1", "pixel.", "sprite")):
            continue
        candidatos.append(resuelta)

    vistos: set[str] = set()
    unicos: list[str] = []
    for c in candidatos:
        if c not in vistos:
            vistos.add(c)
            unicos.append(c)
    return unicos


def descargar_imagen_desde_url_temporal(url: str) -> str:
    """
    US-05: Recibe una URL temporal dada por el usuario en la pantalla de Monitoreo.
    - Resuelve enlaces locales /archivos/..., Google Imágenes (imgurl=), data:image base64,
      imágenes directas o páginas HTML con og:image / twitter:image / <img>.
    """
    carpeta_destino = "archivos_subidos/analizadas_url"
    os.makedirs(carpeta_destino, exist_ok=True)
    nombre_temp = f"url_{uuid.uuid4().hex[:10]}.png"
    ruta_destino = os.path.join(carpeta_destino, nombre_temp)

    url_limpia = url.strip()
    if url_limpia.startswith("data:image/"):
        if ";base64," not in url_limpia:
            raise ValueError("El enlace data:image no contiene datos base64 válidos.")
        datos_b64 = url_limpia.split(";base64,", 1)[1]
        _guardar_bytes_como_png(base64.b64decode(datos_b64), ruta_destino)
        return ruta_destino

    url_limpia = _extraer_url_directa_buscador(url_limpia)
    if not url_limpia.startswith(("http://", "https://")):
        url_limpia = "https://" + url_limpia.lstrip("/")

    # Caso 1: URL de prueba local apuntando a archivos subidos en nuestro servidor
    if "localhost:8000/archivos/" in url_limpia or "127.0.0.1:8000/archivos/" in url_limpia:
        ruta_relativa = unquote(url_limpia.split("/archivos/", 1)[-1].split("?", 1)[0])
        ruta_local = os.path.join("archivos_subidos", ruta_relativa)
        if os.path.exists(ruta_local):
            with open(ruta_local, "rb") as f:
                _guardar_bytes_como_png(f.read(), ruta_destino)
            return ruta_destino

    # Caso 2: Descarga HTTP/HTTPS desde internet con cabeceras de navegador estándar
    cabeceras = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        ),
        "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
        "Accept-Language": "es-PE,es;q=0.9,en;q=0.8",
    }
    respuesta = requests.get(url_limpia, headers=cabeceras, timeout=15, allow_redirects=True)
    respuesta.raise_for_status()

    tipo_contenido = respuesta.headers.get("Content-Type", "").lower()
    if "text/html" not in tipo_contenido:
        try:
            _guardar_bytes_como_png(respuesta.content, ruta_destino)
            return ruta_destino
        except Exception:
            pass

    # Si devolvió HTML (post web, Pinterest, etc.), extraer og:image / twitter:image / <img>
    candidatos = _extraer_candidatos_imagen_html(respuesta.text, respuesta.url)
    for candidato in candidatos[:8]:
        if candidato.startswith("data:image/") and ";base64," in candidato:
            try:
                ancho, alto = _guardar_bytes_como_png(
                    base64.b64decode(candidato.split(";base64,", 1)[1]),
                    ruta_destino,
                )
                if ancho >= 48 and alto >= 48:
                    return ruta_destino
            except Exception:
                continue
        try:
            resp_img = requests.get(
                candidato,
                headers={**cabeceras, "Referer": respuesta.url},
                timeout=12,
                allow_redirects=True,
            )
            resp_img.raise_for_status()
            if "text/html" in resp_img.headers.get("Content-Type", "").lower():
                continue
            ancho, alto = _guardar_bytes_como_png(resp_img.content, ruta_destino)
            if ancho >= 48 and alto >= 48:
                return ruta_destino
        except Exception:
            continue

    raise ValueError(
        "El sitio no devolvió una imagen directa (puede requerir inicio de sesión o bloquear bots). "
        "Haz clic derecho sobre la imagen -> 'Copiar dirección de imagen' y pega esa URL directa."
    )