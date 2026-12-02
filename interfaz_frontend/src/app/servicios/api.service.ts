import { Injectable } from '@angular/core';
import { HttpClient, HttpHeaders } from '@angular/common/http';
import { Observable } from 'rxjs';

@Injectable({
  providedIn: 'root'
})
export class ApiService {
  private urlBase = 'http://localhost:8000/api';

  constructor(private http: HttpClient) {
    this.aplicarTema(this.obtenerTemaLocal());
  }

  private obtenerCabeceras(): HttpHeaders {
    const token = localStorage.getItem('token_aegisart') || '';
    let headers = new HttpHeaders();
    if (token) {
      headers = headers.set('Authorization', `Bearer ${token}`);
    }
    return headers;
  }

  aplicarTema(tema: string): 'claro' | 'oscuro' {
    const t = tema === 'oscuro' ? 'oscuro' : 'claro';
    localStorage.setItem('tema_aegisart', t);
    if (typeof document !== 'undefined') {
      document.documentElement.setAttribute('data-theme', t === 'oscuro' ? 'dark' : 'light');
    }
    return t;
  }

  obtenerTemaLocal(): 'claro' | 'oscuro' {
    const guardado = localStorage.getItem('tema_aegisart');
    if (guardado === 'oscuro' || guardado === 'claro') {
      return guardado;
    }
    const usr = this.obtenerUsuarioLocal();
    return usr?.tema_preferido === 'oscuro' ? 'oscuro' : 'claro';
  }

  guardarSesion(token: string, usuario: any): void {
    localStorage.setItem('token_aegisart', token);
    localStorage.setItem('usuario_aegisart', JSON.stringify(usuario));
    if (usuario?.tema_preferido) {
      this.aplicarTema(usuario.tema_preferido);
    }
  }

  obtenerUsuarioLocal(): any {
    const raw = localStorage.getItem('usuario_aegisart');
    if (raw) {
      try { return JSON.parse(raw); } catch { return null; }
    }
    return null;
  }

  cerrarSesion(): void {
    localStorage.removeItem('token_aegisart');
    localStorage.removeItem('usuario_aegisart');
  }

  // ================= AUTENTICACIÓN, PERFIL Y PREFERENCIAS =================
  registrarUsuario(datos: any): Observable<any> {
    return this.http.post(`${this.urlBase}/autenticacion/registro`, datos);
  }

  iniciarSesion(datos: any): Observable<any> {
    return this.http.post(`${this.urlBase}/autenticacion/iniciar-sesion`, datos);
  }

  solicitarRecuperacion(correo: string): Observable<any> {
    return this.http.post(`${this.urlBase}/autenticacion/recuperar-cuenta`, { correo });
  }

  restablecerContrasena(datos: any): Observable<any> {
    return this.http.post(`${this.urlBase}/autenticacion/restablecer-contrasena`, datos);
  }

  obtenerPerfil(): Observable<any> {
    return this.http.get(`${this.urlBase}/autenticacion/perfil`, { headers: this.obtenerCabeceras() });
  }

  actualizarPerfil(datos: any): Observable<any> {
    return this.http.put(`${this.urlBase}/autenticacion/perfil`, datos, { headers: this.obtenerCabeceras() });
  }

  actualizarPreferenciaTema(tema: 'claro' | 'oscuro'): Observable<any> {
    return this.http.put(
      `${this.urlBase}/autenticacion/preferencias-tema`,
      { tema },
      { headers: this.obtenerCabeceras() }
    );
  }

  actualizarMetodoPago(datos: any): Observable<any> {
    return this.http.put(
      `${this.urlBase}/autenticacion/metodo-pago`,
      datos,
      { headers: this.obtenerCabeceras() }
    );
  }

  listarCorreosRecibidos(): Observable<any[]> {
    return this.http.get<any[]>(`${this.urlBase}/autenticacion/correos-recibidos`, {
      headers: this.obtenerCabeceras()
    });
  }

  marcarNotificacionLeida(notifId: number): Observable<any> {
    return this.http.put(
      `${this.urlBase}/autenticacion/notificaciones/${notifId}/leer`,
      {},
      { headers: this.obtenerCabeceras() }
    );
  }

  marcarTodasNotificacionesLeidas(): Observable<any> {
    return this.http.put(
      `${this.urlBase}/autenticacion/notificaciones/leer-todas`,
      {},
      { headers: this.obtenerCabeceras() }
    );
  }

  // ================= OBRAS, EXPLORACIÓN Y REPORTES DE AUTORÍA =================
  obtenerResumenInicio(): Observable<any> {
    return this.http.get(`${this.urlBase}/obras/resumen-inicio`, { headers: this.obtenerCabeceras() });
  }

  listarObras(buscar: string = '', filtroEstado: string = 'Todas'): Observable<any[]> {
    const params = `?buscar=${encodeURIComponent(buscar)}&filtro_estado=${encodeURIComponent(filtroEstado)}`;
    return this.http.get<any[]>(`${this.urlBase}/obras${params}`, { headers: this.obtenerCabeceras() });
  }

  listarCatalogoInspiracion(): Observable<any[]> {
    return this.http.get<any[]>(`${this.urlBase}/obras/catalogo-inspiracion`, {
      headers: this.obtenerCabeceras()
    });
  }

  explorarCatalogoPublico(buscar: string = ''): Observable<any[]> {
    const params = `?buscar=${encodeURIComponent(buscar)}`;
    return this.http.get<any[]>(`${this.urlBase}/obras/explorar-catalogo${params}`, {
      headers: this.obtenerCabeceras()
    });
  }

  buscarSimilaresEnCatalogo(formData: FormData): Observable<any> {
    return this.http.post(`${this.urlBase}/obras/buscar-similares-catalogo`, formData, {
      headers: this.obtenerCabeceras()
    });
  }

  reportarPlagioObra(obraId: number, formData: FormData): Observable<any> {
    return this.http.post(`${this.urlBase}/obras/${obraId}/reportar-plagio`, formData, {
      headers: this.obtenerCabeceras()
    });
  }

  listarMisReportesPlagio(): Observable<any[]> {
    return this.http.get<any[]>(`${this.urlBase}/obras/mis-reportes-plagio`, {
      headers: this.obtenerCabeceras()
    });
  }

  protegerYRegistrarObra(formData: FormData): Observable<any> {
    return this.http.post(`${this.urlBase}/obras/proteger-y-registrar`, formData, {
      headers: this.obtenerCabeceras()
    });
  }

  private urlConToken(rutaRelativa: string): string {
    const token = localStorage.getItem('token_aegisart') || '';
    const qs = token ? `?token=${encodeURIComponent(token)}` : '';
    return `${this.urlBase}${rutaRelativa}${qs}`;
  }

  obtenerDetalleObra(obraId: number): Observable<any> {
    return this.http.get(`${this.urlBase}/obras/${obraId}`, { headers: this.obtenerCabeceras() });
  }

  obtenerUrlDescargaProtegida(obraId: number): string {
    return this.urlConToken(`/obras/${obraId}/descargar-protegida`);
  }

  obtenerUrlDescargaPdfObra(obraId: number): string {
    return this.urlConToken(`/obras/${obraId}/descargar-reporte-autoria-pdf`);
  }

  // ================= MONITOREO, COINCIDENCIAS Y REPORTES PDF =================
  obtenerEstadoMonitoreo(): Observable<any> {
    return this.http.get(`${this.urlBase}/monitoreo/estado`, { headers: this.obtenerCabeceras() });
  }

  escanearUrlTemporal(urlTemporal: string, obraId?: number | null): Observable<any> {
    const payload: any = { url_temporal: urlTemporal };
    if (obraId) payload.obra_id = Number(obraId);
    return this.http.post(`${this.urlBase}/monitoreo/escanear-url`, payload, {
      headers: this.obtenerCabeceras()
    });
  }

  escanearArchivoSospechoso(formData: FormData): Observable<any> {
    return this.http.post(`${this.urlBase}/monitoreo/escanear-archivo`, formData, {
      headers: this.obtenerCabeceras()
    });
  }

  listarCoincidencias(
    filtro: string = 'Todas',
    obraId?: number | null,
    orden: string = 'similitud_desc'
  ): Observable<any[]> {
    let url = `${this.urlBase}/monitoreo/coincidencias?filtro=${encodeURIComponent(filtro)}&orden=${encodeURIComponent(orden)}`;
    if (obraId) {
      url += `&obra_id=${Number(obraId)}`;
    }
    return this.http.get<any[]>(url, { headers: this.obtenerCabeceras() });
  }

  obtenerDetalleCoincidencia(coincidenciaId: number): Observable<any> {
    return this.http.get(`${this.urlBase}/monitoreo/coincidencias/${coincidenciaId}`, {
      headers: this.obtenerCabeceras()
    });
  }

  actualizarEstadoCoincidencia(coincidenciaId: number, estadoArtista: string): Observable<any> {
    return this.http.put(
      `${this.urlBase}/monitoreo/coincidencias/${coincidenciaId}/estado`,
      { estado_artista: estadoArtista },
      { headers: this.obtenerCabeceras() }
    );
  }

  obtenerUrlDescargaPdf(coincidenciaId: number): string {
    return this.urlConToken(`/monitoreo/coincidencias/${coincidenciaId}/descargar-reporte-pdf`);
  }

  // ================= PLANES DE SUSCRIPCIÓN Y PAGOS =================
  listarPlanes(buscar: string = '', estado: string = 'Todos los estados', periodicidad: string = 'Todas las periodicidades'): Observable<any[]> {
    const q = `?buscar=${encodeURIComponent(buscar)}&estado=${encodeURIComponent(estado)}&periodicidad=${encodeURIComponent(periodicidad)}`;
    return this.http.get<any[]>(`${this.urlBase}/planes${q}`);
  }

  crearPlan(datos: any): Observable<any> {
    return this.http.post(`${this.urlBase}/planes`, datos, { headers: this.obtenerCabeceras() });
  }

  actualizarPlan(planId: number, datos: any): Observable<any> {
    return this.http.put(`${this.urlBase}/planes/${planId}`, datos, { headers: this.obtenerCabeceras() });
  }

  cambiarMiSuscripcion(planId: number): Observable<any> {
    return this.http.put(
      `${this.urlBase}/planes/mi-suscripcion`,
      { plan_id: planId },
      { headers: this.obtenerCabeceras() }
    );
  }

  listarMisPagos(): Observable<any[]> {
    return this.http.get<any[]>(`${this.urlBase}/planes/mis-pagos`, { headers: this.obtenerCabeceras() });
  }

  // ================= MODERACIÓN, EQUIPO Y PANEL DE ADMINISTRACIÓN =================
  obtenerCasosModeracion(): Observable<any> {
    return this.http.get(`${this.urlBase}/moderacion-admin/casos`, { headers: this.obtenerCabeceras() });
  }

  resolverCasoModerador(casoId: number, decision: string, comentarios: string): Observable<any> {
    return this.http.put(`${this.urlBase}/moderacion-admin/casos/${casoId}/resolver`, {
      decision,
      comentarios
    }, { headers: this.obtenerCabeceras() });
  }

  revisarObraSospechosa(obraId: number, decision: string, comentarios: string): Observable<any> {
    return this.http.put(`${this.urlBase}/moderacion-admin/obras-sospechosas/${obraId}/revisar`, {
      decision,
      comentarios
    }, { headers: this.obtenerCabeceras() });
  }

  resolverReportePlagio(
    reporteId: number,
    decision: 'Aprobado' | 'Rechazado',
    clasificacionCaso: string,
    comentarios: string
  ): Observable<any> {
    return this.http.put(`${this.urlBase}/moderacion-admin/reportes-plagio/${reporteId}/resolver`, {
      decision,
      clasificacion_caso: clasificacionCaso,
      comentarios
    }, { headers: this.obtenerCabeceras() });
  }

  listarModeradores(): Observable<any[]> {
    return this.http.get<any[]>(`${this.urlBase}/moderacion-admin/moderadores`, {
      headers: this.obtenerCabeceras()
    });
  }

  crearModerador(datos: any): Observable<any> {
    return this.http.post(`${this.urlBase}/moderacion-admin/moderadores`, datos, {
      headers: this.obtenerCabeceras()
    });
  }

  actualizarPermisosModerador(modId: number, activo: boolean, permisos: Record<string, boolean>): Observable<any> {
    return this.http.put(`${this.urlBase}/moderacion-admin/moderadores/${modId}/permisos`, {
      activo,
      permisos
    }, { headers: this.obtenerCabeceras() });
  }

  obtenerMetricasDueno(): Observable<any> {
    return this.http.get(`${this.urlBase}/moderacion-admin/metricas-dueno`, {
      headers: this.obtenerCabeceras()
    });
  }

  obtenerMetricasIa(): Observable<any> {
    return this.http.get(`${this.urlBase}/moderacion-admin/metricas-ia-apf3`, {
      headers: this.obtenerCabeceras()
    });
  }

  // ================= CENTRO DE AYUDA =================
  listarArticulosAyuda(q: string = '', categoria: string = 'Todas'): Observable<any> {
    const params = `?q=${encodeURIComponent(q)}&categoria=${encodeURIComponent(categoria)}`;
    return this.http.get(`${this.urlBase}/ayuda/articulos${params}`);
  }

  enviarConsultaAyuda(asunto: string, mensaje: string): Observable<any> {
    return this.http.post(
      `${this.urlBase}/ayuda/consultas`,
      { asunto, mensaje },
      { headers: this.obtenerCabeceras() }
    );
  }
}
