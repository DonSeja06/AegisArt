import functools
import http.server
import io
import json
import os
import tempfile
import threading
import unittest
from datetime import datetime, timedelta
from PIL import Image, ImageEnhance, ImageOps

os.environ.setdefault("AEGISART_TESTING", "1")
_TMP_TEST_DB = tempfile.NamedTemporaryFile(prefix="aegisart_boot_", suffix=".db", delete=False)
_TMP_TEST_DB.close()
os.environ.setdefault("URL_BASE_DATOS", f"sqlite:///{_TMP_TEST_DB.name}")

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from aplicacion.principal import app
from aplicacion.nucleo.base_datos import Base, obtener_bd
from aplicacion.nucleo.seguridad import encriptar_contrasena, PERMISOS_MODERADOR_DEFAULT
from aplicacion.modelos.modelos_bd import (
    Usuario, PlanSuscripcion, Coincidencia, HuellaObra, Notificacion, ReportePlagio
)
from aplicacion.servicios.servicio_imagenes import (
    extraer_y_verificar_marca_dct_dwt,
    insertar_marca_invisible_dct_dwt,
)
from aplicacion.servicios.servicio_similitud import (
    calcular_hashes_perceptuales,
    obtener_embedding_clip,
    comparar_similitud_obras,
)
from ia_experimentos.entrenar_y_comparar_apf3 import generar_obra_artistica_base


def _snapshot_archivos_subidos() -> set[str]:
    presentes = set()
    if not os.path.exists("archivos_subidos"):
        return presentes
    for raiz, _, archivos in os.walk("archivos_subidos"):
        for nom in archivos:
            presentes.add(os.path.abspath(os.path.join(raiz, nom)))
    return presentes


def _img_a_bytes(img: Image.Image, fmt: str = "PNG") -> bytes:
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


class PruebasIntegralesAegisArtFinal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._archivos_previos = _snapshot_archivos_subidos()
        cls._tmp_dir = tempfile.TemporaryDirectory()
        cls._db_path = os.path.join(cls._tmp_dir.name, "test_aegisart.db")

        cls.engine = create_engine(
            f"sqlite:///{cls._db_path}",
            connect_args={"check_same_thread": False},
        )
        cls.TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=cls.engine)
        Base.metadata.create_all(bind=cls.engine)

        def _override_bd():
            db = cls.TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[obtener_bd] = _override_bd
        cls.client = TestClient(app)

        db = cls.TestingSessionLocal()
        try:
            plan_creador = PlanSuscripcion(
                nombre="Creador",
                descripcion="Plan base de prueba",
                precio=39.90,
                moneda="PEN",
                periodicidad="Mensual",
                obras_protegidas=50,
                obras_monitoreo=25,
                frecuencia_monitoreo="Diaria",
                estado="Activo",
            )
            plan_pro = PlanSuscripcion(
                nombre="Profesional",
                descripcion="Cobertura avanzada para portafolio",
                precio=79.90,
                moneda="PEN",
                periodicidad="Mensual",
                obras_protegidas=300,
                obras_monitoreo=300,
                frecuencia_monitoreo="Diaria",
                estado="Activo",
            )
            db.add_all([plan_creador, plan_pro])
            db.flush()
            cls.plan_pro_id = plan_pro.id

            clave = encriptar_contrasena("aegisart123")
            cls.artista = Usuario(
                nombre_apellido="Nayeli Test",
                dni="74829360",
                correo="artista.test@aegisart.pe",
                celular="+51 987 654 320",
                contrasena_hash=clave,
                especialidad="Ilustración",
                rol="artista",
                activo=True,
                tema_preferido="claro",
                plan_id=plan_creador.id,
            )
            cls.artista2 = Usuario(
                nombre_apellido="Valentina Test",
                dni="71234560",
                correo="valentina.test@aegisart.pe",
                celular="+51 912 345 670",
                contrasena_hash=clave,
                especialidad="Ilustración",
                rol="artista",
                activo=True,
                tema_preferido="claro",
                plan_id=plan_creador.id,
            )
            cls.moderador = Usuario(
                nombre_apellido="Iris Moderadora",
                dni="75554440",
                correo="mod.test@aegisart.pe",
                celular="+51 966 555 440",
                contrasena_hash=clave,
                especialidad="Moderación",
                rol="moderador",
                activo=True,
                permisos_moderador_json=json.dumps(PERMISOS_MODERADOR_DEFAULT),
                tema_preferido="claro",
                plan_id=plan_creador.id,
            )
            cls.dueno = Usuario(
                nombre_apellido="Noemi Dueña",
                dni="70987650",
                correo="dueno.test@aegisart.pe",
                celular="+51 999 888 770",
                contrasena_hash=clave,
                especialidad="Administración",
                rol="dueno",
                activo=True,
                permisos_moderador_json=json.dumps(PERMISOS_MODERADOR_DEFAULT),
                tema_preferido="claro",
                plan_id=plan_creador.id,
            )
            db.add_all([cls.artista, cls.artista2, cls.moderador, cls.dueno])
            db.commit()
        finally:
            db.close()

        cls.token_artista = cls._login("artista.test@aegisart.pe")
        cls.token_artista2 = cls._login("valentina.test@aegisart.pe")
        cls.token_moderador = cls._login("mod.test@aegisart.pe")
        cls.token_dueno = cls._login("dueno.test@aegisart.pe")

        cls.headers_artista = {"Authorization": f"Bearer {cls.token_artista}"}
        cls.headers_artista2 = {"Authorization": f"Bearer {cls.token_artista2}"}
        cls.headers_moderador = {"Authorization": f"Bearer {cls.token_moderador}"}
        cls.headers_dueno = {"Authorization": f"Bearer {cls.token_dueno}"}

    @classmethod
    def _login(cls, correo: str, clave: str = "aegisart123") -> str:
        resp = cls.client.post(
            "/api/autenticacion/iniciar-sesion",
            json={"correo": correo, "contrasena": clave},
        )
        return resp.json()["token_acceso"]

    @classmethod
    def tearDownClass(cls):
        app.dependency_overrides.clear()
        cls.engine.dispose()
        cls._tmp_dir.cleanup()
        try:
            os.remove(_TMP_TEST_DB.name)
        except OSError:
            pass

        despues = _snapshot_archivos_subidos()
        for ruta in despues - cls._archivos_previos:
            try:
                os.remove(ruta)
            except OSError:
                pass

    def test_01_salud_autenticacion_y_metricas_ia(self):
        r_root = self.client.get("/")
        self.assertEqual(r_root.status_code, 200)
        self.assertEqual(r_root.json()["estado"], "Operativo")

        # Acceso sin token -> 401 obligatorio
        r_unauth = self.client.get("/api/autenticacion/perfil")
        self.assertEqual(r_unauth.status_code, 401)

        # Un artista no puede consultar métricas internas de moderación -> 403
        r_ml_art = self.client.get("/api/moderacion-admin/metricas-ia-apf3", headers=self.headers_artista)
        self.assertEqual(r_ml_art.status_code, 403)

        # Moderador autorizado sí accede al benchmark ML actualizado (360 muestras, 8 modelos)
        r_ml = self.client.get("/api/moderacion-admin/metricas-ia-apf3", headers=self.headers_moderador)
        self.assertEqual(r_ml.status_code, 200)
        datos = r_ml.json()
        self.assertIn("Gradient Boosting", datos["algoritmo"])
        self.assertEqual(datos["total_registros_dataset"], 360)
        self.assertEqual(len(datos["comparativa_algoritmos"]), 8)
        self.assertGreaterEqual(datos["accuracy_porcentaje"], 90.0)
        self.assertGreaterEqual(datos["f1_score_porcentaje"], 90.0)

    def test_02_registro_login_recuperacion_y_perfil_us01_us02_us07(self):
        r_bad_dni = self.client.post(
            "/api/autenticacion/registro",
            json={
                "nombre_apellido": "Juan Perez",
                "dni": "123",
                "correo": "juan@example.com",
                "celular": "+51 987 654 321",
                "contrasena": "claveSegura123",
            },
        )
        self.assertEqual(r_bad_dni.status_code, 422)

        r_reg = self.client.post(
            "/api/autenticacion/registro",
            json={
                "nombre_apellido": "Juan Perez",
                "dni": "70112233",
                "correo": "juan.apf3@example.com",
                "celular": "+51 987 654 329",
                "contrasena": "claveSegura123",
            },
        )
        self.assertEqual(r_reg.status_code, 200)
        token_juan = r_reg.json()["token_acceso"]
        hdr_juan = {"Authorization": f"Bearer {token_juan}"}

        # Restablecer sin token -> 400
        r_no_tok = self.client.post(
            "/api/autenticacion/restablecer-contrasena",
            json={"correo": "juan.apf3@example.com", "nueva_contrasena": "nuevaClave999"},
        )
        self.assertEqual(r_no_tok.status_code, 400)

        # Flujo válido de recuperación
        r_sol = self.client.post(
            "/api/autenticacion/recuperar-cuenta",
            json={"correo": "juan.apf3@example.com"},
        )
        self.assertEqual(r_sol.status_code, 200)
        token_rec = r_sol.json()["token_demo_prototipo"]
        self.assertTrue(token_rec.startswith("REC-"))

        r_ok = self.client.post(
            "/api/autenticacion/restablecer-contrasena",
            json={
                "correo": "juan.apf3@example.com",
                "nueva_contrasena": "nuevaClave999",
                "token_recuperacion": token_rec,
            },
        )
        self.assertEqual(r_ok.status_code, 200)

        # Contraseña antigua falla (401) y nueva funciona (200)
        r_old = self.client.post(
            "/api/autenticacion/iniciar-sesion",
            json={"correo": "juan.apf3@example.com", "contrasena": "claveSegura123"},
        )
        self.assertEqual(r_old.status_code, 401)
        r_login_new = self.client.post(
            "/api/autenticacion/iniciar-sesion",
            json={"correo": "juan.apf3@example.com", "contrasena": "nuevaClave999"},
        )
        self.assertEqual(r_login_new.status_code, 200)

        # Actualización perfil con clave corta (<8) -> 400
        r_short_pw = self.client.put(
            "/api/autenticacion/perfil",
            headers=hdr_juan,
            json={
                "nombre_apellido": "Juan Perez",
                "correo": "juan.apf3@example.com",
                "especialidad": "Arte vectorial",
                "nueva_contrasena": "123",
            },
        )
        self.assertEqual(r_short_pw.status_code, 400)

        r_perf = self.client.get("/api/autenticacion/perfil", headers=hdr_juan)
        self.assertEqual(r_perf.status_code, 200)
        self.assertEqual(r_perf.json()["rol"], "artista")

    def test_03_validaciones_subida_obra_marca_y_clip_512d_us03_us04(self):
        r_psd = self.client.post(
            "/api/obras/proteger-y-registrar",
            headers=self.headers_artista,
            data={"titulo": "Archivo PSD", "descripcion": "Test", "nivel_proteccion": "Equilibrada"},
            files={"archivo": ("boceto.psd", b"8BPS_invalid", "application/octet-stream")},
        )
        self.assertEqual(r_psd.status_code, 400)

        r_corrupt = self.client.post(
            "/api/obras/proteger-y-registrar",
            headers=self.headers_artista,
            data={"titulo": "Imagen corrupta", "descripcion": "Test", "nivel_proteccion": "Equilibrada"},
            files={"archivo": ("roto.png", b"no_es_png_valido", "image/png")},
        )
        self.assertEqual(r_corrupt.status_code, 400)

        img_base = generar_obra_artistica_base(seed=701, tema="constelacion_nocturna", ancho=400, alto=300)
        bytes_orig = _img_a_bytes(img_base, "PNG")
        r_ok = self.client.post(
            "/api/obras/proteger-y-registrar",
            headers=self.headers_artista,
            data={"titulo": "Constelacion Original", "descripcion": "Obra legitima", "nivel_proteccion": "Equilibrada"},
            files={"archivo": ("constelacion.png", bytes_orig, "image/png")},
        )
        self.assertEqual(r_ok.status_code, 200)
        body = r_ok.json()
        self.assertFalse(body["evaluacion_ia"]["es_sospechosa"])
        self.assertEqual(body["obra"]["estado"], "Protegida")
        self.__class__.obra1_id = body["obra"]["id"]
        self.__class__.img_obra1 = img_base

        # Segunda obra completamente distinta del mismo artista (para pruebas multi-coincidencia US-05)
        img_obra2 = generar_obra_artistica_base(seed=802, tema="geometrico_bauhaus", ancho=400, alto=300)
        r_ok2 = self.client.post(
            "/api/obras/proteger-y-registrar",
            headers=self.headers_artista,
            data={"titulo": "Geometria Bauhaus", "descripcion": "Segunda obra", "nivel_proteccion": "Maxima"},
            files={"archivo": ("bauhaus.png", _img_a_bytes(img_obra2, "PNG"), "image/png")},
        )
        self.assertEqual(r_ok2.status_code, 200)
        self.__class__.obra2_id = r_ok2.json()["obra"]["id"]
        self.__class__.img_obra2 = img_obra2

        db = self.TestingSessionLocal()
        try:
            huella = db.query(HuellaObra).filter(HuellaObra.obra_id == self.obra1_id).first()
            vec = json.loads(huella.embedding_clip_json)
            self.assertEqual(len(vec), 512)
            detectada, firma = extraer_y_verificar_marca_dct_dwt(huella.obra.ruta_protegida)
            self.assertTrue(detectada)
            self.assertIn("AEGIS", firma)

            comp = comparar_similitud_obras(
                huella.hash_phash,
                huella.embedding_clip_json,
                huella.obra.ruta_original,
                phash_candidata=huella.hash_phash,
                embedding_candidata=vec,
                marca_detectada_candidata=False,
            )
            self.assertEqual(comp["porcentaje_similitud"], 100.0)
        finally:
            db.close()

        # SHA-256 duplicado -> 400
        r_dup = self.client.post(
            "/api/obras/proteger-y-registrar",
            headers=self.headers_artista,
            data={"titulo": "Duplicado Exacto", "descripcion": "Debe fallar", "nivel_proteccion": "Equilibrada"},
            files={"archivo": ("dup.png", bytes_orig, "image/png")},
        )
        self.assertEqual(r_dup.status_code, 400)

        # Descarga de imagen blindada y reporte PDF de autoría desde la obra
        self.assertEqual(self.client.get(f"/api/obras/{self.obra1_id}/descargar-protegida").status_code, 401)
        self.assertEqual(
            self.client.get(f"/api/obras/{self.obra1_id}/descargar-protegida", headers=self.headers_artista2).status_code,
            403,
        )
        r_img_dl = self.client.get(
            f"/api/obras/{self.obra1_id}/descargar-protegida?token={self.token_artista}"
        )
        self.assertEqual(r_img_dl.status_code, 200)
        self.assertIn("attachment;", r_img_dl.headers.get("content-disposition", ""))
        self.assertGreater(len(r_img_dl.content), 100)

        self.assertEqual(self.client.get(f"/api/obras/{self.obra1_id}/descargar-reporte-autoria-pdf").status_code, 401)
        self.assertEqual(
            self.client.get(f"/api/obras/{self.obra1_id}/descargar-reporte-autoria-pdf", headers=self.headers_artista2).status_code,
            403,
        )
        r_pdf_obra = self.client.get(
            f"/api/obras/{self.obra1_id}/descargar-reporte-autoria-pdf?token={self.token_artista}"
        )
        self.assertEqual(r_pdf_obra.status_code, 200)
        self.assertEqual(r_pdf_obra.headers["content-type"], "application/pdf")
        self.assertTrue(r_pdf_obra.content.startswith(b"%PDF-"))

        # Imagen muy pequeña (10x10 px) y código largo OBRA-1234
        import cv2
        import numpy as np
        img_mini = np.zeros((10, 10, 3), dtype=np.uint8)
        _, txt_mini = insertar_marca_invisible_dct_dwt(img_mini, "OBRA-001")
        self.assertEqual(txt_mini, "AEGIS-DCT-OBRA-001")

        img_larga = np.random.randint(60, 180, (256, 256, 3), dtype=np.uint8)
        marcada, _ = insertar_marca_invisible_dct_dwt(img_larga, "OBRA-1234")
        tmp_larga = os.path.join(self._tmp_dir.name, "larga.png")
        cv2.imwrite(tmp_larga, marcada)
        ok_larga, firma_larga = extraer_y_verificar_marca_dct_dwt(tmp_larga)
        self.assertTrue(ok_larga)
        self.assertIn("OBRA-1234", firma_larga)

    def test_04_clasificacion_ml_plagio_inspiracion_y_correo_us08_us09_us18(self):
        # 1. Copia recortada 4% sin declarar -> ML la marca sospechosa y US-17 genera alerta interna
        w, h = self.img_obra1.size
        copia_plagio = ImageEnhance.Brightness(
            self.img_obra1.crop((int(w * 0.04), int(h * 0.04), int(w * 0.96), int(h * 0.96))).resize((w, h))
        ).enhance(1.06)

        r_plagio = self.client.post(
            "/api/obras/proteger-y-registrar",
            headers=self.headers_artista2,
            data={"titulo": "Variante sin declarar", "descripcion": "Copia oculta", "nivel_proteccion": "Equilibrada"},
            files={"archivo": ("copia_oculta.png", _img_a_bytes(copia_plagio, "PNG"), "image/png")},
        )
        self.assertEqual(r_plagio.status_code, 200)
        plag_json = r_plagio.json()
        self.assertTrue(plag_json["evaluacion_ia"]["es_sospechosa"])
        self.assertEqual(plag_json["obra"]["estado"], "En revisión")
        self.__class__.obra_sosp_id = plag_json["obra"]["id"]

        # Verificar US-17: alerta automática de similitud interna registrada para artista1
        self.assertGreaterEqual(plag_json["alertas_similitud_interna_generadas"], 1)
        r_coinc_art1 = self.client.get("/api/monitoreo/coincidencias", headers=self.headers_artista)
        self.assertTrue(any(c["plataforma"] == "AegisArt (Catálogo interno)" for c in r_coinc_art1.json()))

        # 2. Derivada declarando inspiración sobre obra de artista1 -> aprobada + US-18 correo al autor original
        derivada = ImageEnhance.Color(
            self.img_obra1.crop((int(w * 0.08), int(h * 0.08), int(w * 0.92), int(h * 0.92))).resize((w, h))
        ).enhance(1.25)
        r_deriv = self.client.post(
            "/api/obras/proteger-y-registrar",
            headers=self.headers_artista2,
            data={
                "titulo": "Homenaje nocturno",
                "descripcion": "Derivada declarada",
                "nivel_proteccion": "Equilibrada",
                "obra_inspirada_id": str(self.obra1_id),
            },
            files={"archivo": ("homenaje_us08.png", _img_a_bytes(derivada, "PNG"), "image/png")},
        )
        self.assertEqual(r_deriv.status_code, 200)
        self.assertFalse(r_deriv.json()["evaluacion_ia"]["es_sospechosa"])
        self.assertEqual(r_deriv.json()["obra"]["obra_inspirada_en"], "Constelacion Original")
        self.assertTrue(r_deriv.json()["correo_inspiracion_enviado"])

        r_correos = self.client.get("/api/autenticacion/correos-recibidos", headers=self.headers_artista)
        self.assertEqual(r_correos.status_code, 200)
        self.assertTrue(any("Homenaje nocturno" in c["asunto"] for c in r_correos.json()))

        # 3. Referencia inexistente -> 404
        r_ref_404 = self.client.post(
            "/api/obras/proteger-y-registrar",
            headers=self.headers_artista2,
            data={"titulo": "Ref fantasma", "obra_inspirada_id": "999999"},
            files={"archivo": ("fantasma.png", _img_a_bytes(generar_obra_artistica_base(seed=911, tema="retrato_calido", ancho=320, alto=240)), "image/png")},
        )
        self.assertEqual(r_ref_404.status_code, 404)

    def test_05_monitoreo_multicoincidencia_archivo_orden_y_pdf_us05_us11(self):
        # HTML local con DOS imágenes distintas copiadas (para validar 2+ coincidencias en un mismo escaneo)
        carpeta_srv = os.path.join(self._tmp_dir.name, "srv")
        os.makedirs(carpeta_srv, exist_ok=True)
        ImageEnhance.Brightness(self.img_obra1).enhance(1.03).save(os.path.join(carpeta_srv, "repost1.png"), format="PNG")
        ImageOps.mirror(self.img_obra2).save(os.path.join(carpeta_srv, "repost2.png"), format="PNG")
        html_path = os.path.join(carpeta_srv, "galeria.html")
        with open(html_path, "w", encoding="utf-8") as f:
            f.write('<html><body><img src="repost1.png"/><img src="repost2.png"/></body></html>')

        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=carpeta_srv)
        httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        puerto = httpd.server_address[1]
        hilo = threading.Thread(target=httpd.serve_forever, daemon=True)
        hilo.start()

        try:
            r_scan = self.client.post(
                "/api/monitoreo/escanear-url",
                headers=self.headers_artista,
                json={"url_temporal": f"http://127.0.0.1:{puerto}/galeria.html"},
            )
            self.assertEqual(r_scan.status_code, 200)
            scan_data = r_scan.json()
            self.assertTrue(scan_data["coincidencia_detectada"])
            self.assertGreaterEqual(scan_data["total_coincidencias_detectadas"], 2)
            coinc_id = scan_data["coincidencia_id"]
        finally:
            httpd.shutdown()
            httpd.server_close()

        # Subida directa de archivo sospechoso (espejo horizontal de obra 2)
        r_scan_file = self.client.post(
            "/api/monitoreo/escanear-archivo",
            headers=self.headers_artista,
            data={"plataforma": "Pinterest"},
            files={"archivo": ("mirror_obra2.png", _img_a_bytes(ImageOps.mirror(self.img_obra2), "PNG"), "image/png")},
        )
        self.assertEqual(r_scan_file.status_code, 200)
        self.assertTrue(r_scan_file.json()["coincidencia_detectada"])

        # Archivo corrupto en escanear-archivo -> 400
        r_scan_bad = self.client.post(
            "/api/monitoreo/escanear-archivo",
            headers=self.headers_artista,
            data={"plataforma": "Instagram"},
            files={"archivo": ("roto.png", b"not-an-image", "image/png")},
        )
        self.assertEqual(r_scan_bad.status_code, 400)

        # Verificar filtro 'Últimas 24 horas', filtro por obra_id y orden descendente
        db = self.TestingSessionLocal()
        try:
            antigua = Coincidencia(
                codigo_caso="AEG-2026-999",
                obra_original_id=self.obra1_id,
                plataforma="Pinterest",
                url_detectada="https://pinterest.com/pin/antiguo",
                ruta_imagen_copia="",
                porcentaje_similitud=88.0,
                similitud_visual_phash=88.0,
                similitud_semantica_clip=88.0,
                diferencias_detectadas="Prueba antigüedad",
                marca_invisible_identificada=False,
                hash_copia_detectada="0x1111222233334444",
                estado_artista="Pendiente",
                enviado_a_moderacion=False,
                fecha_deteccion=datetime.utcnow() - timedelta(hours=72),
            )
            db.add(antigua)
            db.commit()
        finally:
            db.close()

        r_24h = self.client.get(
            f"/api/monitoreo/coincidencias?filtro=%C3%9Altimas%2024%20horas&obra_id={self.obra1_id}&orden=similitud_desc",
            headers=self.headers_artista,
        )
        self.assertEqual(r_24h.status_code, 200)
        lista_24h = r_24h.json()
        codigos_24h = {c["codigo_caso"] for c in lista_24h}
        self.assertNotIn("AEG-2026-999", codigos_24h)
        self.assertTrue(all(c["obra_id"] == self.obra1_id for c in lista_24h))

        # Otro artista NO puede reclamar ni descargar PDF ajeno (403)
        r_ajeno = self.client.put(
            f"/api/monitoreo/coincidencias/{coinc_id}/estado",
            headers=self.headers_artista2,
            json={"estado_artista": "Reclamo"},
        )
        self.assertEqual(r_ajeno.status_code, 403)

        r_rec = self.client.put(
            f"/api/monitoreo/coincidencias/{coinc_id}/estado",
            headers=self.headers_artista,
            json={"estado_artista": "Reclamo"},
        )
        self.assertEqual(r_rec.status_code, 200)

        r_pdf = self.client.get(
            f"/api/monitoreo/coincidencias/{coinc_id}/descargar-reporte-pdf",
            headers=self.headers_artista,
        )
        self.assertEqual(r_pdf.status_code, 200)
        self.assertEqual(r_pdf.headers["content-type"], "application/pdf")
        self.assertTrue(r_pdf.content.startswith(b"%PDF-"))

    def test_06_moderacion_planes_pagos_y_metricas_dueno_us06_us10_us12(self):
        # Artista no puede entrar a moderación ni crear planes ni ver panel dueño -> 403
        self.assertEqual(self.client.get("/api/moderacion-admin/casos", headers=self.headers_artista).status_code, 403)
        self.assertEqual(self.client.get("/api/moderacion-admin/metricas-dueno", headers=self.headers_artista).status_code, 403)
        self.assertEqual(
            self.client.post(
                "/api/planes",
                headers=self.headers_artista,
                json={
                    "nombre": "No Autorizado", "descripcion": "Test", "precio": 10.0,
                    "moneda": "PEN", "periodicidad": "Mensual", "obras_protegidas": 10,
                    "obras_monitoreo": 5, "frecuencia_monitoreo": "Semanal", "estado": "Activo",
                },
            ).status_code,
            403,
        )

        # Moderador revisa obra sospechosa e inspecciona referencia
        r_casos = self.client.get("/api/moderacion-admin/casos", headers=self.headers_moderador)
        self.assertEqual(r_casos.status_code, 200)
        ids_sosp = [o["id"] for o in r_casos.json()["obras_sospechosas"]]
        self.assertIn(self.obra_sosp_id, ids_sosp)

        r_rev = self.client.put(
            f"/api/moderacion-admin/obras-sospechosas/{self.obra_sosp_id}/revisar",
            headers=self.headers_moderador,
            json={"decision": "Rechazada", "comentarios": "Plagio verificado en test"},
        )
        self.assertEqual(r_rev.status_code, 200)

        # Dueña valida límites de plan
        r_plan_bad = self.client.post(
            "/api/planes",
            headers=self.headers_dueno,
            json={
                "nombre": "Plan Inválido", "descripcion": "Debe fallar", "precio": 50.0,
                "moneda": "PEN", "periodicidad": "Mensual", "obras_protegidas": 10,
                "obras_monitoreo": 20, "frecuencia_monitoreo": "Diaria", "estado": "Activo",
            },
        )
        self.assertEqual(r_plan_bad.status_code, 422)

        r_plan_ok = self.client.post(
            "/api/planes",
            headers=self.headers_dueno,
            json={
                "nombre": "Estudio Pro Test", "descripcion": "Cobertura ampliada", "precio": 99.90,
                "moneda": "PEN", "periodicidad": "Mensual", "obras_protegidas": 200,
                "obras_monitoreo": 150, "frecuencia_monitoreo": "Diaria", "estado": "Activo",
            },
        )
        self.assertEqual(r_plan_ok.status_code, 200)

        # Artista actualiza tarjeta y cambia suscripción
        self.assertEqual(
            self.client.put(
                "/api/autenticacion/metodo-pago",
                headers=self.headers_artista,
                json={"titular": "Nayeli Test", "ultimos_4": "9911", "vencimiento": "99/28"},
            ).status_code,
            422,
        )
        self.assertEqual(
            self.client.put(
                "/api/autenticacion/metodo-pago",
                headers=self.headers_artista,
                json={"titular": "Nayeli Test", "ultimos_4": "9911", "vencimiento": "10/29"},
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.put(
                "/api/planes/mi-suscripcion",
                headers=self.headers_artista,
                json={"plan_id": self.plan_pro_id},
            ).status_code,
            200,
        )
        r_pagos = self.client.get("/api/planes/mis-pagos", headers=self.headers_artista)
        self.assertEqual(r_pagos.status_code, 200)
        self.assertGreaterEqual(len(r_pagos.json()), 1)

        # Métricas globales y datasets de gráficos para el Dueño (US-12)
        r_dueno = self.client.get("/api/moderacion-admin/metricas-dueno", headers=self.headers_dueno)
        self.assertEqual(r_dueno.status_code, 200)
        m = r_dueno.json()
        self.assertGreaterEqual(m["total_artistas_registrados"], 2)
        self.assertGreaterEqual(m["total_obras_registradas"], 3)
        self.assertGreaterEqual(m["total_certificados_blockchain"], 3)
        self.assertTrue(len(m["crecimiento_mensual"]) >= 1)
        self.assertTrue(len(m["distribucion_estados_obras"]) >= 1)
        self.assertTrue(len(m["distribucion_planes"]) >= 2)
        self.assertTrue(len(m["actividad_seguridad"]) == 4)

    def test_07_gestion_moderadores_y_permisos_us13(self):
        # Activo con 0 permisos -> 400
        r_cero = self.client.post(
            "/api/moderacion-admin/moderadores",
            headers=self.headers_dueno,
            json={
                "nombre_apellido": "Mod Sin Permisos",
                "dni": "76661111",
                "correo": "sinpermisos@aegisart.pe",
                "celular": "+51 988 111 222",
                "contrasena": "claveMod123",
                "activo": True,
                "permisos": {
                    "puede_revisar_sospechosas": False,
                    "puede_resolver_apelaciones": False,
                    "puede_ver_metricas_ia": False,
                    "puede_gestionar_reportes": False,
                },
            },
        )
        self.assertEqual(r_cero.status_code, 400)

        # Crear moderador con permisos selectivos (sin metricas IA)
        r_nuevo = self.client.post(
            "/api/moderacion-admin/moderadores",
            headers=self.headers_dueno,
            json={
                "nombre_apellido": "Diego Moderador",
                "dni": "76662222",
                "correo": "diego.mod@aegisart.pe",
                "celular": "+51 988 222 333",
                "contrasena": "claveMod123",
                "activo": True,
                "permisos": {
                    "puede_revisar_sospechosas": True,
                    "puede_resolver_apelaciones": True,
                    "puede_ver_metricas_ia": False,
                    "puede_gestionar_reportes": False,
                },
            },
        )
        self.assertEqual(r_nuevo.status_code, 200)
        mod_id = r_nuevo.json()["moderador"]["id"]

        tok_diego = self._login("diego.mod@aegisart.pe", "claveMod123")
        hdr_diego = {"Authorization": f"Bearer {tok_diego}"}
        # Sin permiso de métricas IA -> 403
        self.assertEqual(self.client.get("/api/moderacion-admin/metricas-ia-apf3", headers=hdr_diego).status_code, 403)
        # Con permiso de sospechosas -> 200 en listar casos
        self.assertEqual(self.client.get("/api/moderacion-admin/casos", headers=hdr_diego).status_code, 200)

        # Desactivar cuenta -> login rechazado (403)
        r_off = self.client.put(
            f"/api/moderacion-admin/moderadores/{mod_id}/permisos",
            headers=self.headers_dueno,
            json={"activo": False, "permisos": {"puede_revisar_sospechosas": False}},
        )
        self.assertEqual(r_off.status_code, 200)
        r_login_off = self.client.post(
            "/api/autenticacion/iniciar-sesion",
            json={"correo": "diego.mod@aegisart.pe", "contrasena": "claveMod123"},
        )
        self.assertEqual(r_login_off.status_code, 403)

    def test_08_explorar_reportar_plagio_y_resolver_us14_us15(self):
        # Artista2 explora el catálogo ajeno y busca similitudes
        r_cat = self.client.get("/api/obras/explorar-catalogo", headers=self.headers_artista2)
        self.assertEqual(r_cat.status_code, 200)
        self.assertTrue(any(o["id"] == self.obra1_id for o in r_cat.json()))

        r_sim = self.client.post(
            "/api/obras/buscar-similares-catalogo",
            headers=self.headers_artista2,
            files={"archivo": ("busqueda.png", _img_a_bytes(self.img_obra1, "PNG"), "image/png")},
        )
        self.assertEqual(r_sim.status_code, 200)
        self.assertGreaterEqual(r_sim.json()["total_encontradas"], 1)

        # Reportar obra propia -> 400
        r_propia = self.client.post(
            f"/api/obras/{self.obra1_id}/reportar-plagio",
            headers=self.headers_artista,
            data={"motivo": "Plagio", "descripcion_evidencia": "Intento inválido sobre obra propia."},
        )
        self.assertEqual(r_propia.status_code, 400)

        # Artista2 reporta obra1 con imagen de prueba y descripción válida
        r_rep = self.client.post(
            f"/api/obras/{self.obra1_id}/reportar-plagio",
            headers=self.headers_artista2,
            data={
                "motivo": "Uso no autorizado de obra previa",
                "descripcion_evidencia": "Adjunto archivo fuente exportado con fecha anterior a la publicación reportada.",
                "url_evidencia_externa": "https://portfolio.example.com/archivo-fuente",
            },
            files={"archivo_prueba": ("evidencia.png", _img_a_bytes(self.img_obra1, "PNG"), "image/png")},
        )
        self.assertEqual(r_rep.status_code, 200)
        reporte_id = r_rep.json()["reporte"]["id"]
        self.assertIsNotNone(r_rep.json()["reporte"]["similitud_prueba_porcentaje"])

        # Reporte duplicado pendiente -> 400
        r_dup_rep = self.client.post(
            f"/api/obras/{self.obra1_id}/reportar-plagio",
            headers=self.headers_artista2,
            data={"motivo": "Duplicado", "descripcion_evidencia": "Segundo reporte mientras el primero sigue pendiente."},
        )
        self.assertEqual(r_dup_rep.status_code, 400)

        # Moderador intenta resolver con comentario muy corto (<10) -> 422
        r_res_bad = self.client.put(
            f"/api/moderacion-admin/reportes-plagio/{reporte_id}/resolver",
            headers=self.headers_moderador,
            json={"decision": "Rechazado", "clasificacion_caso": "Sin pruebas suficientes", "comentarios": "Corto"},
        )
        self.assertEqual(r_res_bad.status_code, 422)

        # Moderador resuelve correctamente (US-15)
        r_res_ok = self.client.put(
            f"/api/moderacion-admin/reportes-plagio/{reporte_id}/resolver",
            headers=self.headers_moderador,
            json={
                "decision": "Rechazado",
                "clasificacion_caso": "Autoría original verificada en Blockchain",
                "comentarios": "La obra reportada posee registro Blockchain previo e íntegro en el sistema.",
            },
        )
        self.assertEqual(r_res_ok.status_code, 200)

        r_mis_reps = self.client.get("/api/obras/mis-reportes-plagio", headers=self.headers_artista2)
        self.assertEqual(r_mis_reps.status_code, 200)
        self.assertEqual(r_mis_reps.json()[0]["estado"], "Rechazado")

    def test_09_ayuda_y_preferencia_tema_us16_us19(self):
        # Búsqueda sin tildes encuentra artículo 'autoría' y búsqueda vacía devuelve []
        r_ayuda = self.client.get("/api/ayuda/articulos?q=autoria")
        self.assertEqual(r_ayuda.status_code, 200)
        self.assertGreaterEqual(r_ayuda.json()["total"], 1)

        r_vacio = self.client.get("/api/ayuda/articulos?q=termino_inexistente_xyz_99")
        self.assertEqual(r_vacio.status_code, 200)
        self.assertEqual(r_vacio.json()["total"], 0)

        r_cons_bad = self.client.post(
            "/api/ayuda/consultas",
            headers=self.headers_artista,
            json={"asunto": "OK", "mensaje": "Corto"},
        )
        self.assertEqual(r_cons_bad.status_code, 422)

        r_cons_ok = self.client.post(
            "/api/ayuda/consultas",
            headers=self.headers_artista,
            json={"asunto": "Consulta sobre marcas DCT", "mensaje": "¿Puedo verificar la marca invisible luego de subir la ilustración?"},
        )
        self.assertEqual(r_cons_ok.status_code, 200)

        # US-19: Tema oscuro válido vs tema inválido
        r_tema_bad = self.client.put(
            "/api/autenticacion/preferencias-tema",
            headers=self.headers_artista,
            json={"tema": "neon"},
        )
        self.assertEqual(r_tema_bad.status_code, 422)

        r_tema_ok = self.client.put(
            "/api/autenticacion/preferencias-tema",
            headers=self.headers_artista,
            json={"tema": "oscuro"},
        )
        self.assertEqual(r_tema_ok.status_code, 200)
        self.assertEqual(r_tema_ok.json()["tema_preferido"], "oscuro")
        r_perfil = self.client.get("/api/autenticacion/perfil", headers=self.headers_artista)
        self.assertEqual(r_perfil.json()["tema_preferido"], "oscuro")


if __name__ == "__main__":
    unittest.main()
