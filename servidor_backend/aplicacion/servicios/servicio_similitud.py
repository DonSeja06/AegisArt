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
from PIL import Image, ImageOps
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
            try:
                _procesador_clip = CLIPProcessor.from_pretrained(nombre_modelo, local_files_only=True)
                _modelo_clip = CLIPModel.from_pretrained(nombre_modelo, local_files_only=True)
            except Exception:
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


def calcular_hashes_multivista(ruta_imagen: str) -> dict:
    """
    Calcula pHash en la vista original, espejo horizontal y recorte central (12%)
    para detectar plagios que intenten evadir la detección mediante volteo o recorte de bordes.
    """
    with Image.open(ruta_imagen) as img:
        img_rgb = img.convert("RGB")
        w, h = img_rgb.size
        phash_orig = str(imagehash.phash(img_rgb))
        dhash_orig = str(imagehash.dhash(img_rgb))
        phash_flip = str(imagehash.phash(ImageOps.mirror(img_rgb)))
        if w >= 32 and h >= 32:
            recorte = img_rgb.crop((int(w * 0.12), int(h * 0.12), int(w * 0.88), int(h * 0.88)))
            phash_crop = str(imagehash.phash(recorte))
        else:
            phash_crop = phash_orig
    return {
        "orig": phash_orig,
        "flip": phash_flip,
        "crop": phash_crop,
        "dhash": dhash_orig,
        "ancho": w,
        "alto": h,
    }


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
                if hasattr(caracteristicas, "pooler_output"):
                    tensor = caracteristicas.pooler_output
                elif isinstance(caracteristicas, tuple):
                    tensor = caracteristicas[0]
                else:
                    tensor = caracteristicas
                vector = tensor[0].cpu().numpy().astype(np.float32)
        else:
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
    Evalúa señales de contenido sensible mediante palabras clave o CLIP zero-shot.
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


def _marca_coincide_con_obra(
    marca_detectada: bool,
    firma_extraida: str | None,
    codigo_obra_original: str | None
) -> bool:
    """
    Verifica que la marca DCT/DWT encontrada corresponda efectivamente a la obra original
    comparada y no a otra obra distinta del catálogo.
    """
    if not marca_detectada:
        return False
    if not codigo_obra_original or not firma_extraida:
        return True
    codigo_norm = codigo_obra_original.strip().upper()
    firma_norm = firma_extraida.strip().upper()
    if codigo_norm in firma_norm:
        return True
    # Si la firma extraída contiene explícitamente otro código de obra distinto, NO corresponde
    match_otro = re.search(r"OBRA-\d+", firma_norm)
    if match_otro and match_otro.group(0) != codigo_norm:
        return False
    return "AEGIS" in firma_norm or "DCT" in firma_norm


def comparar_similitud_obras(
    phash_original: str,
    embedding_original_json: str | None,
    ruta_imagen_candidata: str,
    phash_candidata: str | None = None,
    embedding_candidata: list[float] | None = None,
    marca_detectada_candidata: bool | None = None,
    hash_copia_candidata: str | None = None,
    firma_detectada_candidata: str | None = None,
    codigo_obra_original: str | None = None,
    phash_candidata_multivista: dict | None = None,
) -> dict:
    """
    Compara una obra original contra una imagen candidata combinando:
    1. Distancia de Hamming de imageHash (pHash, incluyendo espejo horizontal y recorte central).
    2. Similitud coseno de los embeddings L2 completos de CLIP (512-d).
    3. Detección específica de marca de agua invisible DCT/DWT perteneciente a la obra.
    """
    if phash_candidata is None and phash_candidata_multivista is None:
        phash_cand, _ = calcular_hashes_perceptuales(ruta_imagen_candidata)
    else:
        phash_cand = phash_candidata or (phash_candidata_multivista or {}).get("orig", "")

    # 1. Similitud visual con imageHash (Distancia de Hamming sobre 64 bits)
    vista_detectada = "orig"
    try:
        h1 = imagehash.hex_to_hash(phash_original)
        vistas = [("orig", phash_cand)]
        if phash_candidata_multivista:
            if phash_candidata_multivista.get("flip"):
                vistas.append(("flip", phash_candidata_multivista["flip"]))
            if phash_candidata_multivista.get("crop"):
                vistas.append(("crop", phash_candidata_multivista["crop"]))

        mejor_ph = -1.0
        for nombre_vista, hash_hex in vistas:
            if not hash_hex:
                continue
            h2 = imagehash.hex_to_hash(hash_hex)
            distancia = int(h1 - h2)
            sim = float(max(0.0, round((1.0 - (distancia / 64.0)) * 100.0, 1)))
            if sim > mejor_ph:
                mejor_ph = sim
                vista_detectada = nombre_vista
        similitud_phash = mejor_ph if mejor_ph >= 0.0 else 50.0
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

    # 3. Verificar si la imagen candidata conserva la marca invisible DCT/DWT de ESTA obra
    if marca_detectada_candidata is None:
        marca_detectada, firma_extraida = extraer_y_verificar_marca_dct_dwt(ruta_imagen_candidata)
    else:
        marca_detectada = marca_detectada_candidata
        firma_extraida = firma_detectada_candidata

    marca_corresponde = _marca_coincide_con_obra(
        marca_detectada=bool(marca_detectada),
        firma_extraida=firma_extraida,
        codigo_obra_original=codigo_obra_original,
    )

    # Ponderación combinada (pHash estructural + CLIP semántico)
    porcentaje_final = float(round((similitud_phash * 0.55) + (similitud_clip * 0.45), 1))
    if marca_corresponde and porcentaje_final < 95.0:
        porcentaje_final = 98.2

    # Etiquetas dinámicas de diferencias detectadas
    detalles_dif: list[str] = []
    if vista_detectada == "flip":
        detalles_dif.append("Espejo horizontal detectado")
    elif vista_detectada == "crop":
        detalles_dif.append("Recorte de bordes detectado")

    if marca_corresponde:
        detalles_dif.append("Marca invisible DCT/DWT preservada")
    elif porcentaje_final >= 85.0:
        detalles_dif.append("Ajuste de color o compresión · Firma visible removida")
    else:
        detalles_dif.append("Variación de composición · Cambio de iluminación")

    if porcentaje_final >= 98.0 and vista_detectada == "orig":
        detalles_dif.insert(0, "Copia directa o compresión leve")

    diferencias = " · ".join(detalles_dif)
    hash_copia = hash_copia_candidata or calcular_sha256_archivo(ruta_imagen_candidata)[:18]

    return {
        "porcentaje_similitud": float(porcentaje_final),
        "similitud_visual_phash": float(similitud_phash),
        "similitud_semantica_clip": float(similitud_clip),
        "marca_invisible_identificada": bool(marca_corresponde),
        "diferencias_detectadas": diferencias,
        "hash_copia_detectada": hash_copia,
        "vista_coincidencia": vista_detectada,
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


def descargar_imagenes_desde_url_temporal(url: str, max_imagenes: int = 4) -> list[str]:
    """
    Descarga una o varias imágenes válidas desde una URL (imagen directa o galería HTML).
    """
    carpeta_destino = "archivos_subidos/analizadas_url"
    os.makedirs(carpeta_destino, exist_ok=True)

    url_limpia = url.strip()
    if url_limpia.startswith("data:image/"):
        if ";base64," not in url_limpia:
            raise ValueError("El enlace data:image no contiene datos base64 válidos.")
        ruta_destino = os.path.join(carpeta_destino, f"url_{uuid.uuid4().hex[:10]}.png")
        datos_b64 = url_limpia.split(";base64,", 1)[1]
        _guardar_bytes_como_png(base64.b64decode(datos_b64), ruta_destino)
        return [ruta_destino]

    url_limpia = _extraer_url_directa_buscador(url_limpia)
    if not url_limpia.startswith(("http://", "https://")):
        url_limpia = "https://" + url_limpia.lstrip("/")

    if "localhost:8000/archivos/" in url_limpia or "127.0.0.1:8000/archivos/" in url_limpia:
        ruta_relativa = unquote(url_limpia.split("/archivos/", 1)[-1].split("?", 1)[0])
        ruta_local = os.path.join("archivos_subidos", ruta_relativa)
        if os.path.exists(ruta_local):
            ruta_destino = os.path.join(carpeta_destino, f"url_{uuid.uuid4().hex[:10]}.png")
            with open(ruta_local, "rb") as f:
                _guardar_bytes_como_png(f.read(), ruta_destino)
            return [ruta_destino]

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
            ruta_destino = os.path.join(carpeta_destino, f"url_{uuid.uuid4().hex[:10]}.png")
            _guardar_bytes_como_png(respuesta.content, ruta_destino)
            return [ruta_destino]
        except Exception:
            pass

    candidatos = _extraer_candidatos_imagen_html(respuesta.text, respuesta.url)
    rutas_descargadas: list[str] = []
    for candidato in candidatos[:8]:
        if len(rutas_descargadas) >= max_imagenes:
            break
        ruta_destino = os.path.join(carpeta_destino, f"url_{uuid.uuid4().hex[:10]}.png")
        if candidato.startswith("data:image/") and ";base64," in candidato:
            try:
                ancho, alto = _guardar_bytes_como_png(
                    base64.b64decode(candidato.split(";base64,", 1)[1]),
                    ruta_destino,
                )
                if ancho >= 48 and alto >= 48:
                    rutas_descargadas.append(ruta_destino)
            except Exception:
                continue
        else:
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
                    rutas_descargadas.append(ruta_destino)
            except Exception:
                continue

    if rutas_descargadas:
        return rutas_descargadas

    raise ValueError(
        "El sitio no devolvió una imagen directa (puede requerir inicio de sesión o bloquear bots). "
        "Haz clic derecho sobre la imagen -> 'Copiar dirección de imagen' y pega esa URL directa."
    )


def descargar_imagen_desde_url_temporal(url: str) -> str:
    """Compatibilidad con llamadas de imagen única."""
    return descargar_imagenes_desde_url_temporal(url, max_imagenes=1)[0]
