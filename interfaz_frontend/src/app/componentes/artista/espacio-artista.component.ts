import { Component, OnDestroy, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { ApiService } from '../../servicios/api.service';

type VistaEspacio =
  | 'inicio'
  | 'subir_obra'
  | 'procesando'
  | 'subida_exito'
  | 'mis_obras'
  | 'detalle_obra'
  | 'certificados'
  | 'monitoreo'
  | 'coincidencias'
  | 'comparar'
  | 'explorar_reclamar'
  | 'reportes'
  | 'suscripciones'
  | 'ayuda'
  | 'configuracion'
  | 'moderacion'
  | 'admin_planes';

@Component({
  selector: 'app-espacio-artista',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="layout-espacio">
      <!-- ================= BARRA LATERAL ================= -->
      <aside class="barra-lateral">
        <div>
          <div class="marca-logo" (click)="navegar('inicio')">
            <span class="icono-check-logo">✓</span>
            <span>Aegis<span style="color: var(--morado-primario);">Art</span></span>
          </div>

          <div class="caja-usuario-sidebar">
            <div class="avatar-nc">{{ perfil?.iniciales || 'AG' }}</div>
            <div style="overflow: hidden;">
              <div style="font-size: 13px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: var(--texto-principal);">
                {{ perfil?.nombre_apellido || 'Cargando...' }}
              </div>
              <div style="font-size: 11px; color: var(--texto-secundario);">
                {{ etiquetaRolSidebar() }}
              </div>
            </div>
          </div>

          <nav>
            <div style="font-size: 10px; font-weight: 700; color: var(--texto-secundario); text-transform: uppercase; letter-spacing: 0.7px; padding: 4px 14px 6px;">
              Tu portafolio
            </div>
            <div class="nav-item" [class.activo]="vistaActual === 'inicio'" (click)="navegar('inicio')">
              <span>Inicio</span>
            </div>
            <div class="nav-item" [class.activo]="vistaActual === 'subir_obra' || vistaActual === 'procesando' || vistaActual === 'subida_exito'" (click)="navegar('subir_obra')">
              <span>Subir obra</span>
            </div>
            <div class="nav-item" [class.activo]="vistaActual === 'mis_obras' || vistaActual === 'detalle_obra'" (click)="navegar('mis_obras')">
              <span>Mis obras</span>
            </div>
            <div class="nav-item" [class.activo]="vistaActual === 'certificados'" (click)="navegar('certificados')">
              <span>Certificados</span>
            </div>
            <div class="nav-item" [class.activo]="vistaActual === 'monitoreo'" (click)="navegar('monitoreo')">
              <span>Monitoreo</span>
            </div>
            <div class="nav-item" [class.activo]="vistaActual === 'coincidencias' || vistaActual === 'comparar'" (click)="navegar('coincidencias')">
              <span>Coincidencias</span>
              <span *ngIf="resumenInicio?.metricas?.coincidencias > 0"
                    style="background: var(--morado-primario); color: #fff; font-size: 11px; padding: 1px 7px; border-radius: 99px; font-weight: 700;">
                {{ resumenInicio.metricas.coincidencias }}
              </span>
            </div>
            <div class="nav-item" [class.activo]="vistaActual === 'explorar_reclamar'" (click)="navegar('explorar_reclamar')">
              <span>Explorar y reclamar</span>
            </div>
            <div class="nav-item" [class.activo]="vistaActual === 'reportes'" (click)="navegar('reportes')">
              <span>Reportes PDF</span>
            </div>

            <div style="font-size: 10px; font-weight: 700; color: var(--texto-secundario); text-transform: uppercase; letter-spacing: 0.7px; padding: 14px 14px 6px;">
              Cuenta y soporte
            </div>
            <div class="nav-item" [class.activo]="vistaActual === 'suscripciones'" (click)="navegar('suscripciones')">
              <span>Suscripción y pagos</span>
            </div>
            <div class="nav-item" [class.activo]="vistaActual === 'ayuda'" (click)="navegar('ayuda')">
              <span>Centro de ayuda</span>
            </div>
            <div class="nav-item" [class.activo]="vistaActual === 'configuracion'" (click)="navegar('configuracion')">
              <span>Configuración</span>
            </div>

            <div *ngIf="perfil?.rol === 'moderador' || perfil?.rol === 'dueno'"
                 style="font-size: 10px; font-weight: 700; color: var(--morado-primario); text-transform: uppercase; letter-spacing: 0.7px; padding: 14px 14px 6px;">
              Equipo AegisArt
            </div>
            <div *ngIf="perfil?.rol === 'moderador' || perfil?.rol === 'dueno'"
                 class="nav-item" [class.activo]="vistaActual === 'moderacion'" (click)="navegar('moderacion')">
              <span>Moderación</span>
            </div>
            <div *ngIf="perfil?.rol === 'dueno'"
                 class="nav-item" [class.activo]="vistaActual === 'admin_planes'" (click)="navegar('admin_planes')">
              <span>Panel ejecutivo</span>
            </div>
          </nav>

          <div class="caja-cuota-sidebar">
            <div style="font-size: 12px; font-weight: 700; color: var(--texto-principal);">Espacio protegido</div>
            <div class="barra-progreso-fondo">
              <div class="barra-progreso-relleno" [style.width.%]="porcentajeCuota()"></div>
            </div>
            <div style="font-size: 11px; color: var(--texto-secundario);">
              {{ perfil?.obras_protegidas_actuales || 0 }} / {{ perfil?.limite_obras_plan || 50 }} obras ({{ perfil?.nombre_plan || 'Creador' }})
            </div>
          </div>
        </div>

        <button class="btn-secundario" style="margin-top: 16px; width: 100%; font-size: 13px;" (click)="cerrarSesion()">
          Cerrar sesión
        </button>
      </aside>

      <!-- ================= CONTENIDO PRINCIPAL ================= -->
      <div class="contenido-principal">
        <header class="barra-superior">
          <div style="font-size: 13px; color: var(--texto-secundario); display: flex; align-items: center; gap: 10px; flex-wrap: wrap;">
            <span>Tu espacio · <strong style="color: var(--texto-principal);">{{ nombreVistaLegible() }}</strong></span>
            <span class="badge badge-monitoreo" style="font-size: 11px;">{{ etiquetaRolHeader() }}</span>
          </div>

          <div style="display: flex; align-items: center; gap: 12px; position: relative;">
            <!-- Selector rápido Modo Claro / Oscuro -->
            <button class="btn-secundario" style="padding: 8px 13px; font-size: 13px;"
                    (click)="alternarTemaRapido()"
                    [title]="'Cambiar a modo ' + (temaActual === 'oscuro' ? 'claro' : 'oscuro')">
              {{ temaActual === 'oscuro' ? '☀ Claro' : '🌙 Oscuro' }}
            </button>

            <!-- Campana de Notificaciones -->
            <button class="btn-secundario" style="padding: 8px 13px; font-size: 13px; position: relative;"
                    (click)="panelNotifAbierto = !panelNotifAbierto">
              🔔
              <span *ngIf="(resumenInicio?.notificaciones_no_leidas || 0) > 0"
                    style="background: var(--rojo-error); color: #fff; border-radius: 99px; font-size: 10px; font-weight: 700; padding: 1px 6px;">
                {{ resumenInicio.notificaciones_no_leidas }}
              </span>
            </button>

            <div *ngIf="panelNotifAbierto"
                 class="tarjeta-blanca"
                 style="position: absolute; top: 48px; right: 0; width: 370px; z-index: 300; padding: 16px;">
              <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
                <strong style="font-size: 14px;">Notificaciones</strong>
                <div style="display: flex; gap: 10px; align-items: center;">
                  <a (click)="marcarTodasLeidas()" style="font-size: 11px; color: var(--morado-primario); cursor: pointer; font-weight: 600;">
                    Marcar todas leídas
                  </a>
                  <a (click)="panelNotifAbierto = false" style="font-size: 12px; cursor: pointer; color: var(--texto-secundario);">✕</a>
                </div>
              </div>
              <div *ngIf="!(resumenInicio?.notificaciones?.length)" style="padding: 16px 0; text-align: center; font-size: 12px; color: var(--texto-secundario);">
                No tienes notificaciones recientes.
              </div>
              <div *ngFor="let n of (resumenInicio?.notificaciones || [])"
                   (click)="abrirNotificacion(n)"
                   [style.background]="n.leida ? 'var(--bg-card)' : 'var(--bg-soft)'"
                   style="padding: 10px; border-radius: 10px; border: 1px solid var(--borde-gris); margin-bottom: 8px; cursor: pointer;">
                <div style="display: flex; justify-content: space-between; gap: 8px; align-items: center;">
                  <span style="font-size: 12px; font-weight: 700; color: var(--texto-principal);">{{ n.titulo }}</span>
                  <span *ngIf="!n.leida" style="width: 7px; height: 7px; border-radius: 50%; background: var(--morado-primario); flex-shrink: 0;"></span>
                </div>
                <p style="font-size: 11px; color: var(--texto-secundario); margin-top: 3px; line-height: 1.4;">{{ n.mensaje }}</p>
                <span style="font-size: 10px; color: var(--texto-secundario);">{{ n.fecha }}</span>
              </div>
            </div>

            <button class="btn-primario" style="padding: 9px 18px;" (click)="navegar('subir_obra')">
              + Proteger obra
            </button>
          </div>
        </header>

        <main class="cuerpo-vista">

          <!-- ==================== 1. INICIO ==================== -->
          <div *ngIf="vistaActual === 'inicio'">
            <div style="margin-bottom: 24px;">
              <p style="font-size: 11px; font-weight: 700; color: var(--texto-secundario); text-transform: uppercase; letter-spacing: 0.7px;">
                PANEL CREATIVO
              </p>
              <h1 style="font-size: 32px; font-weight: 800;">
                ¡Hola, {{ resumenInicio?.nombre_saludo || 'artista' }}!
              </h1>
              <p style="font-size: 14px; color: var(--texto-secundario);">
                Todo en orden para seguir creando con tranquilidad y respaldo verificable.
              </p>
            </div>

            <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 24px;">
              <div class="tarjeta-blanca">
                <p style="font-size: 12px; color: var(--texto-secundario); margin-bottom: 8px;">Obras protegidas</p>
                <div style="font-size: 32px; font-weight: 800; color: var(--morado-primario);">
                  {{ resumenInicio?.metricas?.obras_protegidas ?? 0 }}
                </div>
                <p style="font-size: 11px; color: var(--texto-secundario); margin-top: 4px;">Portafolio activo</p>
              </div>
              <div class="tarjeta-blanca">
                <p style="font-size: 12px; color: var(--texto-secundario); margin-bottom: 8px;">Coincidencias</p>
                <div style="font-size: 32px; font-weight: 800; color: var(--ambar-alerta);">
                  {{ resumenInicio?.metricas?.coincidencias ?? 0 }}
                </div>
                <p style="font-size: 11px; color: var(--texto-secundario); margin-top: 4px;">Detectadas para revisar</p>
              </div>
              <div class="tarjeta-blanca">
                <p style="font-size: 12px; color: var(--texto-secundario); margin-bottom: 8px;">Monitoreando</p>
                <div style="font-size: 32px; font-weight: 800; color: var(--azul-info);">
                  {{ resumenInicio?.metricas?.monitoreando ?? 0 }}
                </div>
                <p style="font-size: 11px; color: var(--texto-secundario); margin-top: 4px;">Con vigilancia activa</p>
              </div>
              <div class="tarjeta-blanca">
                <p style="font-size: 12px; color: var(--texto-secundario); margin-bottom: 8px;">Certificados Blockchain</p>
                <div style="font-size: 32px; font-weight: 800; color: var(--verde-exito);">
                  {{ resumenInicio?.metricas?.certificados ?? 0 }}
                </div>
                <p style="font-size: 11px; color: var(--texto-secundario); margin-top: 4px;">Respaldo criptográfico</p>
              </div>
            </div>

            <div style="display: grid; grid-template-columns: 1.35fr 0.9fr; gap: 20px;">
              <div style="display: flex; flex-direction: column; gap: 20px;">
                <div class="tarjeta-blanca">
                  <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px;">
                    <div>
                      <h2 style="font-size: 16px; font-weight: 700;">Vigilancia y actividad del catálogo</h2>
                      <p style="font-size: 12px; color: var(--texto-secundario);">Evolución de alertas, blindajes y certificaciones registradas</p>
                    </div>
                  </div>

                  <div style="height: 155px; display: flex; align-items: flex-end; justify-content: space-between; gap: 14px; padding: 14px 16px 8px; border-bottom: 1px solid var(--borde-gris); background: var(--bg-soft); border-radius: 12px;">
                    <div *ngFor="let valor of (resumenInicio?.vigilancia_semanas || [1, 2, 2, 4, 5, 7]); let i = index"
                         style="flex: 1; display: flex; flex-direction: column; align-items: center; gap: 6px; height: 100%; justify-content: flex-end;">
                      <span style="font-size: 11px; font-weight: 700; color: var(--morado-primario);">{{ valor }}</span>
                      <div [style.height.px]="MathMax(18, MathMin(110, valor * 16))"
                           style="width: 100%; max-width: 44px; background: linear-gradient(180deg, var(--morado-primario), #b89eff); border-radius: 8px 8px 4px 4px;">
                      </div>
                      <span style="font-size: 11px; color: var(--texto-secundario);">S{{ i + 1 }}</span>
                    </div>
                  </div>
                </div>

                <div class="tarjeta-blanca" style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px;">
                  <div (click)="navegar('subir_obra')" style="padding: 14px; background: var(--bg-soft); border: 1px solid var(--lavanda-borde); border-radius: 12px; cursor: pointer;">
                    <div style="font-weight: 700; font-size: 13px; margin-bottom: 4px;">Subir obra</div>
                    <div style="font-size: 11px; color: var(--texto-secundario);">Blinda contra IA y certifica tu archivo</div>
                  </div>
                  <div (click)="navegar('monitoreo')" style="padding: 14px; background: var(--bg-soft); border: 1px solid var(--lavanda-borde); border-radius: 12px; cursor: pointer;">
                    <div style="font-weight: 700; font-size: 13px; margin-bottom: 4px;">Analizar enlace o imagen</div>
                    <div style="font-size: 11px; color: var(--texto-secundario);">Detecta una o varias copias al instante</div>
                  </div>
                  <div (click)="navegar('explorar_reclamar')" style="padding: 14px; background: var(--bg-soft); border: 1px solid var(--lavanda-borde); border-radius: 12px; cursor: pointer;">
                    <div style="font-weight: 700; font-size: 13px; margin-bottom: 4px;">Explorar catálogo</div>
                    <div style="font-size: 11px; color: var(--texto-secundario);">Verifica y reclama obras subidas sin permiso</div>
                  </div>
                </div>
              </div>

              <div class="tarjeta-blanca">
                <h2 style="font-size: 16px; font-weight: 700; margin-bottom: 14px;">Actividad reciente</h2>
                <div *ngFor="let act of (resumenInicio?.actividad_reciente || [])"
                     style="padding: 11px 12px; background: var(--bg-soft); border: 1px solid var(--borde-gris); border-radius: 10px; margin-bottom: 10px; display: flex; justify-content: space-between; align-items: center; gap: 10px;">
                  <span style="font-size: 12px; font-weight: 600;">{{ act.etiqueta }}</span>
                  <span style="font-size: 11px; color: var(--texto-secundario); white-space: nowrap;">{{ act.tiempo }}</span>
                </div>
                <div style="display: flex; gap: 10px; margin-top: 12px; flex-wrap: wrap;">
                  <button class="btn-secundario" style="flex: 1; font-size: 12px;" (click)="navegar('coincidencias')">
                    Ver coincidencias →
                  </button>
                  <button class="btn-secundario" style="flex: 1; font-size: 12px;" (click)="navegar('ayuda')">
                    ¿Dudas? Ir a Ayuda
                  </button>
                </div>
              </div>
            </div>
          </div>

          <!-- ==================== 2. SUBIR OBRA ==================== -->
          <div *ngIf="vistaActual === 'subir_obra'">
            <div style="margin-bottom: 20px;">
              <p style="font-size: 11px; font-weight: 700; color: var(--texto-secundario); text-transform: uppercase;">PROTEGER OBRA</p>
              <h1 style="font-size: 28px; font-weight: 800;">Sube y blinda tu obra digital</h1>
              <p style="font-size: 14px; color: var(--texto-secundario);">
                Aplica protección imperceptible contra entrenamiento de IA, marca invisible DCT/DWT y respaldo Blockchain.
              </p>
            </div>

            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 24px;">
              <div class="tarjeta-blanca">
                <h3 style="font-size: 15px; font-weight: 700; margin-bottom: 14px;">1. Selecciona tu archivo</h3>
                <div style="border: 2px dashed var(--lavanda-borde); border-radius: 14px; padding: 30px; text-align: center; background: var(--bg-soft); cursor: pointer;"
                     (click)="inputArchivoObra.click()">
                  <input #inputArchivoObra type="file" hidden accept=".png,.jpg,.jpeg,.webp" (change)="alSeleccionarArchivo($event)">
                  <div style="font-size: 30px; margin-bottom: 8px;">🖼</div>
                  <p style="font-size: 14px; font-weight: 600;">
                    {{ archivoSeleccionado ? archivoSeleccionado.name : 'Haz clic para elegir tu ilustración' }}
                  </p>
                  <p style="font-size: 12px; color: var(--texto-secundario); margin-top: 4px;">
                    PNG, JPG o WEBP · Máximo 20 MB
                  </p>
                </div>

                <div *ngIf="previewUrlObra" style="margin-top: 14px; text-align: center;">
                  <img [src]="previewUrlObra" alt="Vista previa" style="max-height: 210px; border-radius: 12px; border: 1px solid var(--borde-gris);">
                </div>

                <div *ngIf="errorSubida" style="margin-top: 12px; padding: 11px 14px; border-radius: 10px; background: var(--rojo-fondo); border: 1px solid var(--rojo-error); color: var(--rojo-error); font-size: 13px;">
                  {{ errorSubida }}
                </div>
              </div>

              <div class="tarjeta-blanca">
                <h3 style="font-size: 15px; font-weight: 700; margin-bottom: 14px;">2. Detalles y nivel de defensa</h3>
                <div class="grupo-campo">
                  <label>Título de la obra</label>
                  <input type="text" class="input-aegis" [(ngModel)]="formObra.titulo" maxlength="120" placeholder="Ej: Ecos de otro mundo">
                </div>
                <div class="grupo-campo">
                  <label>Descripción breve (opcional)</label>
                  <textarea class="textarea-aegis" rows="2" [(ngModel)]="formObra.descripcion" placeholder="Técnica, concepto o historia de tu obra..."></textarea>
                </div>

                <div class="grupo-campo">
                  <label>Nivel de protección</label>
                  <div style="display: flex; flex-direction: column; gap: 8px;">
                    <label *ngFor="let n of nivelesProteccion"
                           style="display: flex; justify-content: space-between; align-items: center; padding: 10px 12px; border: 1px solid var(--borde-gris); border-radius: 10px; cursor: pointer;"
                           [style.border-color]="formObra.nivel_proteccion === n.id ? 'var(--morado-primario)' : 'var(--borde-gris)'"
                           [style.background]="formObra.nivel_proteccion === n.id ? 'var(--lavanda-suave)' : 'transparent'">
                      <div>
                        <strong style="font-size: 13px; color: var(--texto-principal);">{{ n.nombre }}</strong>
                        <p style="font-size: 11px; color: var(--texto-secundario);">{{ n.desc }}</p>
                      </div>
                      <input type="radio" name="nivelProt" [value]="n.id" [(ngModel)]="formObra.nivel_proteccion">
                    </label>
                  </div>
                </div>

                <!-- Declaración de inspiración previa -->
                <div style="padding: 12px 14px; background: var(--bg-soft); border: 1px solid var(--lavanda-borde); border-radius: 12px; margin-bottom: 16px;">
                  <label style="display: flex; align-items: center; gap: 8px; cursor: pointer; font-size: 13px; font-weight: 600;">
                    <input type="checkbox" [(ngModel)]="formObra.es_inspirada">
                    ¿Esta obra está inspirada en otra obra de AegisArt?
                  </label>
                  <div *ngIf="formObra.es_inspirada" style="margin-top: 10px;">
                    <select class="select-aegis" [(ngModel)]="formObra.obra_inspirada_id">
                      <option value="">Selecciona la obra original de referencia...</option>
                      <option *ngFor="let item of catalogoInspiracion" [value]="item.id">
                        {{ item.titulo }} — {{ item.autor }} ({{ item.codigo_obra }})
                      </option>
                    </select>
                    <p *ngIf="!formObra.obra_inspirada_id" style="font-size: 11px; color: var(--texto-secundario); margin-top: 6px;">
                      Si no seleccionas una referencia específica, tu creación se registrará como obra independiente.
                    </p>
                    <p *ngIf="formObra.obra_inspirada_id" style="font-size: 11px; color: var(--morado-primario); margin-top: 6px;">
                      Se registrará el reconocimiento de inspiración y enviaremos un aviso cortés por correo al autor original.
                    </p>
                  </div>
                </div>

                <button class="btn-primario" style="width: 100%; padding: 13px;" [disabled]="!archivoSeleccionado" (click)="protegerYRegistrar()">
                  Proteger y certificar obra →
                </button>
              </div>
            </div>
          </div>

          <!-- ==================== 2B. PROCESANDO OBRA ==================== -->
          <div *ngIf="vistaActual === 'procesando'" class="tarjeta-blanca" style="max-width: 560px; margin: 40px auto; text-align: center; padding: 36px;">
            <div style="font-size: 42px; margin-bottom: 10px;">⏳</div>
            <h2 style="font-size: 22px; font-weight: 800; margin-bottom: 6px;">Blindando y certificando tu obra</h2>
            <p style="font-size: 13px; color: var(--texto-secundario); margin-bottom: 20px;">
              Estamos aplicando protección contra IA, marca invisible y generando tu prueba criptográfica en Blockchain.
            </p>

            <div *ngIf="demoraExtendida" style="background: var(--azul-fondo); color: var(--azul-info); border-radius: 10px; padding: 10px 14px; font-size: 12px; margin-bottom: 16px;">
              El análisis perceptual y el registro en Blockchain están tomando unos segundos adicionales. No cierres esta ventana.
            </div>

            <div style="text-align: left; display: flex; flex-direction: column; gap: 10px; margin-bottom: 20px;">
              <div *ngFor="let paso of pasosProceso; let i = index"
                   style="display: flex; align-items: center; gap: 10px; padding: 10px 14px; border-radius: 10px; background: var(--bg-soft); border: 1px solid var(--borde-gris);">
                <span style="width: 22px; height: 22px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 12px; font-weight: 700;"
                      [style.background]="pasoActual > i ? 'var(--verde-exito)' : 'var(--lavanda-borde)'"
                      [style.color]="pasoActual > i ? '#fff' : 'var(--morado-primario)'">
                  {{ pasoActual > i ? '✓' : (i + 1) }}
                </span>
                <span style="font-size: 13px; font-weight: 600;">{{ paso }}</span>
              </div>
            </div>

            <div *ngIf="errorSubida" style="background: var(--rojo-fondo); border: 1px solid var(--rojo-error); color: var(--rojo-error); padding: 12px; border-radius: 10px; font-size: 13px; margin-bottom: 14px;">
              {{ errorSubida }}
            </div>

            <div *ngIf="errorSubida" style="display: flex; gap: 10px; justify-content: center;">
              <button class="btn-primario" (click)="protegerYRegistrar()">Reintentar subida</button>
              <button class="btn-secundario" (click)="vistaActual = 'subir_obra'">Editar datos</button>
            </div>
          </div>

          <!-- ==================== 2C. ÉXITO SUBIDA ==================== -->
          <div *ngIf="vistaActual === 'subida_exito' && resultadoSubida" class="tarjeta-blanca" style="max-width: 780px; margin: 10px auto;">
            <span class="badge" [ngClass]="resultadoSubida.obra.es_sospechosa ? 'badge-alerta' : 'badge-protegida'" style="margin-bottom: 10px;">
              {{ resultadoSubida.obra.es_sospechosa ? 'Registrada · En revisión preventiva' : 'Protegida y certificada en Blockchain' }}
            </span>
            <h1 style="font-size: 26px; font-weight: 800; margin-bottom: 6px;">{{ resultadoSubida.obra.titulo }}</h1>
            <p style="font-size: 13px; color: var(--texto-secundario); margin-bottom: 18px;">
              Código {{ resultadoSubida.obra.codigo_obra }} · Certificado {{ resultadoSubida.obra.codigo_certificado }}
            </p>

            <div *ngIf="resultadoSubida.correo_inspiracion_enviado"
                 style="background: var(--verde-fondo); color: var(--verde-exito); padding: 10px 14px; border-radius: 10px; font-size: 12px; margin-bottom: 14px;">
              Se envió un aviso automático por correo al autor de "{{ resultadoSubida.obra.obra_inspirada_en }}" reconociendo tu inspiración.
            </div>

            <div *ngIf="resultadoSubida.obra.es_sospechosa"
                 style="background: var(--ambar-fondo); color: var(--ambar-alerta); padding: 10px 14px; border-radius: 10px; font-size: 12px; margin-bottom: 14px;">
              <strong>Aviso de moderación:</strong> {{ resultadoSubida.obra.motivo_sospecha }}
            </div>

            <div style="display: grid; grid-template-columns: 240px 1fr; gap: 20px; align-items: center;">
              <img [src]="resultadoSubida.obra.url_imagen" alt="Obra blindada"
                   style="width: 100%; border-radius: 12px; border: 1px solid var(--borde-gris);">
              <div style="display: flex; flex-direction: column; gap: 8px; font-size: 13px;">
                <div><strong>Protección IA:</strong> {{ resultadoSubida.obra.proteccion_ia }}</div>
                <div><strong>Marca invisible DCT/DWT:</strong> {{ resultadoSubida.obra.marca_invisible }}</div>
                <div><strong>Huella SHA-256:</strong> <code style="font-size: 11px;">{{ resultadoSubida.obra.hash_corto }}...</code></div>
                <div><strong>Transacción Blockchain:</strong> <code style="font-size: 11px;">{{ resultadoSubida.obra.tx_blockchain }}</code></div>
                <div *ngIf="resultadoSubida.obra.obra_inspirada_en">
                  <strong>Inspirada en:</strong> {{ resultadoSubida.obra.obra_inspirada_en }}
                </div>
              </div>
            </div>

            <div style="display: flex; gap: 10px; margin-top: 22px; flex-wrap: wrap;">
              <a class="btn-primario" style="text-decoration: none;"
                 [href]="api.obtenerUrlDescargaProtegida(resultadoSubida.obra.id)" target="_blank">
                Descargar imagen blindada (anti-IA)
              </a>
              <a class="btn-secundario" style="text-decoration: none;"
                 [href]="api.obtenerUrlDescargaPdfObra(resultadoSubida.obra.id)" target="_blank">
                Descargar reporte de autoría (PDF)
              </a>
              <button class="btn-secundario" (click)="verDetalleObra(resultadoSubida.obra.id)">Ver detalle completo</button>
              <button class="btn-secundario" (click)="navegar('mis_obras')">Ir a Mis obras</button>
            </div>
          </div>

          <!-- ==================== 3. MIS OBRAS ==================== -->
          <div *ngIf="vistaActual === 'mis_obras'">
            <div style="display: flex; justify-content: space-between; align-items: flex-end; margin-bottom: 20px; flex-wrap: wrap; gap: 14px;">
              <div>
                <p style="font-size: 11px; font-weight: 700; color: var(--texto-secundario); text-transform: uppercase;">CATÁLOGO PERSONAL</p>
                <h1 style="font-size: 28px; font-weight: 800;">Mis obras protegidas</h1>
              </div>
              <div style="display: flex; gap: 10px; flex-wrap: wrap;">
                <input type="text" class="input-aegis" style="width: 240px;" [(ngModel)]="buscarObraTxt" (ngModelChange)="cargarObras()" placeholder="Buscar por título o código...">
                <select class="select-aegis" style="width: 210px;" [(ngModel)]="filtroEstadoObra" (ngModelChange)="cargarObras()">
                  <option value="Todas">Todos los estados</option>
                  <option value="Protegida">Protegida</option>
                  <option value="Monitoreando">Monitoreando</option>
                  <option value="Coincidencia encontrada">Coincidencia encontrada</option>
                  <option value="En revisión">En revisión</option>
                  <option value="Rechazada">Rechazada</option>
                </select>
              </div>
            </div>

            <div *ngIf="obrasLista.length === 0" class="tarjeta-blanca" style="text-align: center; padding: 42px;">
              <p style="font-size: 16px; font-weight: 700; margin-bottom: 6px;">No hay obras que coincidan con tu filtro</p>
              <p style="font-size: 13px; color: var(--texto-secundario); margin-bottom: 16px;">
                Prueba con otra búsqueda o registra una nueva ilustración para blindarla hoy.
              </p>
              <div style="display: flex; gap: 10px; justify-content: center;">
                <button *ngIf="buscarObraTxt || filtroEstadoObra !== 'Todas'" class="btn-secundario" (click)="buscarObraTxt = ''; filtroEstadoObra = 'Todas'; cargarObras()">
                  Limpiar filtros
                </button>
                <button class="btn-primario" (click)="navegar('subir_obra')">+ Proteger nueva obra</button>
              </div>
            </div>

            <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px;">
              <div *ngFor="let o of obrasLista" class="tarjeta-blanca" style="padding: 16px; display: flex; flex-direction: column; justify-content: space-between;">
                <div>
                  <img [src]="o.url_imagen" [alt]="o.titulo"
                       style="width: 100%; height: 185px; object-fit: cover; border-radius: 12px; margin-bottom: 12px; border: 1px solid var(--borde-gris);">
                  <div style="display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 6px;">
                    <span class="badge" [ngClass]="claseBadgeEstadoObra(o.estado)">{{ o.estado }}</span>
                    <span style="font-size: 11px; color: var(--texto-secundario);">{{ o.codigo_obra }}</span>
                  </div>
                  <h3 style="font-size: 16px; font-weight: 700; margin-bottom: 4px;">{{ o.titulo }}</h3>
                  <p style="font-size: 12px; color: var(--texto-secundario); margin-bottom: 8px;">{{ o.fecha_registro }} · Cert. {{ o.codigo_certificado }}</p>
                  <p *ngIf="o.obra_inspirada_titulo" style="font-size: 11px; color: var(--morado-primario); margin-bottom: 8px;">
                    Inspirada en: {{ o.obra_inspirada_titulo }}
                  </p>
                </div>
                <div style="display: flex; flex-direction: column; gap: 8px; margin-top: 8px;">
                  <button class="btn-secundario" style="width: 100%; padding: 9px; font-size: 13px;" (click)="verDetalleObra(o.id)">
                    Ver detalle y certificado →
                  </button>
                  <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px;">
                    <a class="btn-secundario" style="text-align: center; padding: 7px 8px; font-size: 11px; text-decoration: none;"
                       [href]="api.obtenerUrlDescargaProtegida(o.id)" target="_blank">
                      Imagen blindada
                    </a>
                    <a class="btn-secundario" style="text-align: center; padding: 7px 8px; font-size: 11px; text-decoration: none;"
                       [href]="api.obtenerUrlDescargaPdfObra(o.id)" target="_blank">
                      Autoría PDF
                    </a>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- ==================== 3B. DETALLE DE OBRA ==================== -->
          <div *ngIf="vistaActual === 'detalle_obra' && obraDetalle">
            <a (click)="navegar('mis_obras')" style="font-size: 13px; color: var(--morado-primario); cursor: pointer; font-weight: 600;">
              ← Volver a Mis obras
            </a>

            <div class="tarjeta-blanca" style="margin-top: 14px; display: grid; grid-template-columns: 320px 1fr; gap: 28px;">
              <img [src]="obraDetalle.url_imagen" [alt]="obraDetalle.titulo"
                   style="width: 100%; border-radius: 14px; border: 1px solid var(--borde-gris);">
              <div>
                <span class="badge" [ngClass]="claseBadgeEstadoObra(obraDetalle.estado)" style="margin-bottom: 10px;">
                  {{ obraDetalle.estado }}
                </span>
                <h1 style="font-size: 26px; font-weight: 800; margin-bottom: 6px;">{{ obraDetalle.titulo }}</h1>
                <p style="font-size: 13px; color: var(--texto-secundario); margin-bottom: 16px;">
                  {{ obraDetalle.descripcion || 'Sin descripción adicional.' }}
                </p>

                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 12px; padding: 14px; background: var(--bg-soft); border-radius: 12px; margin-bottom: 16px; font-size: 12px;">
                  <div><strong>Código:</strong> {{ obraDetalle.codigo_obra }}</div>
                  <div><strong>Certificado:</strong> {{ obraDetalle.certificado?.codigo_certificado }}</div>
                  <div><strong>Protección IA:</strong> {{ obraDetalle.proteccion_contra_ia }}</div>
                  <div><strong>Marca DCT/DWT:</strong> {{ obraDetalle.marca_invisible }}</div>
                  <div style="grid-column: span 2;"><strong>SHA-256:</strong> <code style="word-break: break-all;">{{ obraDetalle.hash_sha256 }}</code></div>
                  <div style="grid-column: span 2;"><strong>Tx Blockchain:</strong> <code style="word-break: break-all;">{{ obraDetalle.certificado?.hash_transaccion }}</code></div>
                  <div *ngIf="obraDetalle.obra_inspirada_titulo" style="grid-column: span 2;">
                    <strong>Inspirada en:</strong> {{ obraDetalle.obra_inspirada_titulo }}
                  </div>
                </div>

                <div style="display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 16px;">
                  <a class="btn-primario" style="text-decoration: none;"
                     [href]="api.obtenerUrlDescargaProtegida(obraDetalle.id)" target="_blank">
                    Descargar imagen blindada (anti-IA)
                  </a>
                  <a class="btn-secundario" style="text-decoration: none;"
                     [href]="api.obtenerUrlDescargaPdfObra(obraDetalle.id)" target="_blank">
                    Descargar reporte de autoría (PDF)
                  </a>
                </div>

                <!-- Lista de 1, 2 o más coincidencias vinculadas a esta obra -->
                <div *ngIf="obraDetalle.coincidencias_asociadas?.length > 0" style="margin-top: 12px;">
                  <h3 style="font-size: 14px; font-weight: 700; margin-bottom: 8px;">
                    Coincidencias asociadas a esta obra ({{ obraDetalle.coincidencias_asociadas.length }})
                  </h3>
                  <div *ngFor="let c of obraDetalle.coincidencias_asociadas"
                       style="display: flex; justify-content: space-between; align-items: center; padding: 10px 12px; border: 1px solid var(--borde-gris); border-radius: 10px; margin-bottom: 8px; font-size: 12px;">
                    <div>
                      <strong>{{ c.codigo_caso }}</strong> · {{ c.plataforma }} · <span style="color: var(--morado-primario); font-weight: 700;">{{ c.porcentaje_similitud }}% similitud</span>
                    </div>
                    <button class="btn-secundario" style="padding: 6px 12px; font-size: 11px;" (click)="abrirComparacion(c.id)">
                      Comparar →
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- ==================== 4. CERTIFICADOS ==================== -->
          <div *ngIf="vistaActual === 'certificados'">
            <p style="font-size: 11px; font-weight: 700; color: var(--texto-secundario); text-transform: uppercase;">AUTORÍA BLOCKCHAIN</p>
            <h1 style="font-size: 28px; font-weight: 800; margin-bottom: 18px;">Certificados de autoría</h1>

            <div class="tarjeta-blanca">
              <div *ngFor="let o of obrasLista"
                   style="display: flex; justify-content: space-between; align-items: center; gap: 16px; padding: 14px 0; border-bottom: 1px solid var(--borde-gris);">
                <div style="display: flex; align-items: center; gap: 14px;">
                  <img [src]="o.url_imagen" [alt]="o.titulo" style="width: 58px; height: 58px; object-fit: cover; border-radius: 10px;">
                  <div>
                    <div style="font-weight: 700; font-size: 15px;">{{ o.titulo }}</div>
                    <div style="font-size: 12px; color: var(--texto-secundario);">
                      Certificado <strong>{{ o.codigo_certificado }}</strong> · {{ o.fecha_registro }}
                    </div>
                    <div style="font-size: 11px; color: var(--texto-secundario);">Huella: <code>{{ o.hash_corto }}...</code></div>
                  </div>
                </div>
                <div style="display: flex; gap: 8px; flex-wrap: wrap;">
                  <a class="btn-primario" style="padding: 8px 14px; font-size: 12px; text-decoration: none;"
                     [href]="api.obtenerUrlDescargaProtegida(o.id)" target="_blank">
                    Imagen blindada
                  </a>
                  <a class="btn-secundario" style="padding: 8px 14px; font-size: 12px; text-decoration: none;"
                     [href]="api.obtenerUrlDescargaPdfObra(o.id)" target="_blank">
                    Reporte PDF
                  </a>
                  <button class="btn-secundario" style="padding: 8px 14px; font-size: 12px;" (click)="verDetalleObra(o.id)">
                    Ver respaldo Blockchain
                  </button>
                </div>
              </div>
              <div *ngIf="obrasLista.length === 0" style="text-align: center; padding: 28px; color: var(--texto-secundario);">
                Aún no tienes certificados registrados.
              </div>
            </div>
          </div>

          <!-- ==================== 5. MONITOREO ==================== -->
          <div *ngIf="vistaActual === 'monitoreo'">
            <p style="font-size: 11px; font-weight: 700; color: var(--texto-secundario); text-transform: uppercase;">VIGILANCIA INTELIGENTE</p>
            <h1 style="font-size: 28px; font-weight: 800; margin-bottom: 6px;">Monitoreo web y análisis de copias</h1>
            <p style="font-size: 14px; color: var(--texto-secundario); margin-bottom: 20px;">
              Analiza enlaces públicos o sube capturas sospechosas para detectar una o múltiples coincidencias contra tu catálogo.
            </p>

            <div class="tarjeta-blanca" style="margin-bottom: 20px;">
              <div style="display: flex; gap: 8px; margin-bottom: 16px;">
                <button [class]="modoMonitoreo === 'url' ? 'btn-primario' : 'btn-secundario'" style="padding: 9px 16px; font-size: 13px;" (click)="modoMonitoreo = 'url'">
                  🔗 Analizar por URL
                </button>
                <button [class]="modoMonitoreo === 'archivo' ? 'btn-primario' : 'btn-secundario'" style="padding: 9px 16px; font-size: 13px;" (click)="modoMonitoreo = 'archivo'">
                  🖼 Subir imagen sospechosa
                </button>
              </div>

              <!-- Análisis por URL -->
              <div *ngIf="modoMonitoreo === 'url'" style="display: grid; grid-template-columns: 1.6fr 1fr auto; gap: 12px; align-items: end;">
                <div class="grupo-campo" style="margin: 0;">
                  <label>URL de imagen o publicación pública</label>
                  <input type="text" class="input-aegis" [(ngModel)]="urlEscaneoTemporal" placeholder="https://plataforma.com/publicacion-o-imagen.png">
                </div>
                <div class="grupo-campo" style="margin: 0;">
                  <label>Comparar contra</label>
                  <select class="select-aegis" [(ngModel)]="obraObjetivoEscaneo">
                    <option value="">Todas mis obras</option>
                    <option *ngFor="let o of obrasLista" [value]="o.id">{{ o.titulo }}</option>
                  </select>
                </div>
                <button class="btn-primario" [disabled]="escaneandoUrl" (click)="ejecutarEscaneoUrl()">
                  {{ escaneandoUrl ? 'Analizando...' : 'Escanear ahora' }}
                </button>
              </div>

              <!-- Análisis por Archivo -->
              <div *ngIf="modoMonitoreo === 'archivo'" style="display: grid; grid-template-columns: 1.4fr 1fr 1fr auto; gap: 12px; align-items: end;">
                <div class="grupo-campo" style="margin: 0;">
                  <label>Imagen o captura sospechosa</label>
                  <input type="file" class="input-aegis" accept=".png,.jpg,.jpeg,.webp" (change)="alSeleccionarArchivoSospechoso($event)">
                </div>
                <div class="grupo-campo" style="margin: 0;">
                  <label>Origen</label>
                  <select class="select-aegis" [(ngModel)]="plataformaArchivoSospechoso">
                    <option value="Instagram">Instagram</option>
                    <option value="X / Twitter">X / Twitter</option>
                    <option value="Pinterest">Pinterest</option>
                    <option value="Archivo local verificado">Archivo local</option>
                  </select>
                </div>
                <div class="grupo-campo" style="margin: 0;">
                  <label>Comparar contra</label>
                  <select class="select-aegis" [(ngModel)]="obraObjetivoEscaneo">
                    <option value="">Todas mis obras</option>
                    <option *ngFor="let o of obrasLista" [value]="o.id">{{ o.titulo }}</option>
                  </select>
                </div>
                <button class="btn-primario" [disabled]="escaneandoUrl || !archivoSospechosoMonitoreo" (click)="ejecutarEscaneoArchivo()">
                  {{ escaneandoUrl ? 'Comparando...' : 'Comparar imagen' }}
                </button>
              </div>

              <!-- Resultados inmediatos (incluyendo 2+ coincidencias detectadas) -->
              <div *ngIf="resultadoEscaneo" style="margin-top: 18px; padding: 16px; border-radius: 12px; background: var(--bg-soft); border: 1px solid var(--lavanda-borde);">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
                  <strong style="font-size: 14px;" [style.color]="resultadoEscaneo.coincidencia_detectada ? 'var(--ambar-alerta)' : 'var(--verde-exito)'">
                    {{ resultadoEscaneo.mensaje }}
                  </strong>
                  <span *ngIf="resultadoEscaneo.total_coincidencias_detectadas > 0" class="badge badge-alerta">
                    {{ resultadoEscaneo.total_coincidencias_detectadas }} coincidencia(s) hallada(s)
                  </span>
                </div>

                <div *ngFor="let match of (resultadoEscaneo.coincidencias_detectadas || [])"
                     style="display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 12px; background: var(--bg-card); border: 1px solid var(--borde-gris); border-radius: 10px; margin-top: 8px;">
                  <div>
                    <div style="font-size: 13px; font-weight: 700;">
                      {{ match.titulo_obra }} <span style="font-weight: 500; color: var(--texto-secundario);">({{ match.codigo_caso }})</span>
                    </div>
                    <div style="font-size: 12px; color: var(--texto-secundario); margin-top: 2px;">
                      Similitud total: <strong>{{ match.porcentaje_similitud }}%</strong> · pHash {{ match.similitud_visual_phash }}% · CLIP {{ match.similitud_semantica_clip }}%
                    </div>
                    <div style="font-size: 11px; color: var(--morado-primario); margin-top: 2px;">{{ match.diferencias_detectadas }}</div>
                  </div>
                  <button class="btn-secundario" style="padding: 8px 14px; font-size: 12px;" (click)="abrirComparacion(match.coincidencia_id)">
                    Comparar lado a lado →
                  </button>
                </div>
              </div>
            </div>

            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 20px;">
              <div class="tarjeta-blanca">
                <h3 style="font-size: 15px; font-weight: 700; margin-bottom: 14px;">Canales monitoreados</h3>
                <div *ngFor="let p of (estadoMonitoreo?.plataformas || [])" style="margin-bottom: 12px;">
                  <div style="display: flex; justify-content: space-between; font-size: 12px; margin-bottom: 4px;">
                    <strong>{{ p.nombre }}</strong>
                    <span style="color: var(--texto-secundario);">{{ p.coincidencias }} coincidencia(s)</span>
                  </div>
                  <div class="barra-progreso-fondo" style="margin: 0;">
                    <div class="barra-progreso-relleno" [style.width.%]="p.progreso"></div>
                  </div>
                </div>
              </div>

              <div class="tarjeta-blanca">
                <h3 style="font-size: 15px; font-weight: 700; margin-bottom: 14px;">Historial de escaneos recientes</h3>
                <div *ngFor="let h of (estadoMonitoreo?.historial_escaneos || [])"
                     style="padding: 10px 12px; border: 1px solid var(--borde-gris); border-radius: 10px; margin-bottom: 8px; font-size: 12px;">
                  <div style="display: flex; justify-content: space-between;">
                    <strong>{{ h.plataforma_detectada }}</strong>
                    <span style="color: var(--texto-secundario);">{{ h.fecha }}</span>
                  </div>
                  <div style="color: var(--texto-secundario); margin-top: 2px; word-break: break-all;">{{ h.url_ingresada }}</div>
                  <div style="margin-top: 4px; color: var(--morado-primario); font-weight: 600;">
                    {{ h.estado_escaneo }} (máx. {{ h.mayor_similitud }}%)
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- ==================== 6. COINCIDENCIAS (2+ claras y organizadas) ==================== -->
          <div *ngIf="vistaActual === 'coincidencias'">
            <div style="display: flex; justify-content: space-between; align-items: flex-end; margin-bottom: 18px; flex-wrap: wrap; gap: 14px;">
              <div>
                <p style="font-size: 11px; font-weight: 700; color: var(--texto-secundario); text-transform: uppercase;">DETECCIONES</p>
                <h1 style="font-size: 28px; font-weight: 800;">Coincidencias encontradas</h1>
                <p style="font-size: 13px; color: var(--texto-secundario);">
                  Visualiza y compara todas las detecciones externas o del catálogo interno asociadas a tus obras.
                </p>
              </div>
              <div style="display: flex; gap: 10px; flex-wrap: wrap;">
                <select class="select-aegis" style="width: 195px;" [(ngModel)]="filtroObraCoinc" (ngModelChange)="cargarCoincidencias()">
                  <option value="">Todas mis obras</option>
                  <option *ngFor="let o of obrasLista" [value]="o.id">{{ o.titulo }}</option>
                </select>
                <select class="select-aegis" style="width: 175px;" [(ngModel)]="filtroCoincidencia" (ngModelChange)="cargarCoincidencias()">
                  <option value="Todas">Todas</option>
                  <option value="Similitud > 90%">Similitud &gt;= 90%</option>
                  <option value="Últimas 24 horas">Últimas 24 horas</option>
                </select>
                <select class="select-aegis" style="width: 175px;" [(ngModel)]="ordenCoincidencia" (ngModelChange)="cargarCoincidencias()">
                  <option value="similitud_desc">Mayor similitud</option>
                  <option value="similitud_asc">Menor similitud</option>
                  <option value="recientes">Más recientes</option>
                </select>
              </div>
            </div>

            <div style="margin-bottom: 14px; font-size: 13px; color: var(--texto-secundario); display: flex; justify-content: space-between; align-items: center;">
              <span>Mostrando <strong>{{ coincidenciasLista.length }}</strong> coincidencia(s) detectada(s)</span>
              <button *ngIf="filtroObraCoinc || filtroCoincidencia !== 'Todas'" class="btn-secundario" style="padding: 6px 12px; font-size: 12px;"
                      (click)="filtroObraCoinc = ''; filtroCoincidencia = 'Todas'; cargarCoincidencias()">
                Restablecer filtros
              </button>
            </div>

            <div *ngIf="coincidenciasLista.length === 0" class="tarjeta-blanca" style="text-align: center; padding: 38px;">
              <p style="font-size: 15px; font-weight: 700; margin-bottom: 6px;">Sin coincidencias bajo este filtro</p>
              <p style="font-size: 13px; color: var(--texto-secundario);">Ejecuta un nuevo escaneo en Monitoreo o cambia los criterios de búsqueda.</p>
            </div>

            <div style="display: flex; flex-direction: column; gap: 14px;">
              <div *ngFor="let c of coincidenciasLista" class="tarjeta-blanca"
                   style="padding: 18px; display: grid; grid-template-columns: 112px 1fr auto; gap: 18px; align-items: center;">
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 4px;">
                  <img [src]="c.url_imagen_original" alt="Original" style="width: 54px; height: 74px; object-fit: cover; border-radius: 6px; border: 1px solid var(--borde-gris);">
                  <img [src]="c.url_imagen_copia" alt="Copia" style="width: 54px; height: 74px; object-fit: cover; border-radius: 6px; border: 1px solid var(--borde-gris);">
                </div>
                <div>
                  <div style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 5px;">
                    <span class="badge" [ngClass]="c.porcentaje_similitud >= 90 ? 'badge-error' : 'badge-alerta'">
                      {{ c.porcentaje_similitud }}% similitud
                    </span>
                    <span class="badge badge-monitoreo">{{ c.plataforma }}</span>
                    <span class="badge" [ngClass]="c.estado_artista === 'Confirmado' ? 'badge-protegida' : (c.estado_artista === 'Descartado' ? 'badge-inactivo' : 'badge-alerta')">
                      {{ c.estado_artista }}
                    </span>
                    <span style="font-size: 11px; color: var(--texto-secundario);">{{ c.codigo_caso }} · {{ c.fecha_deteccion }}</span>
                  </div>
                  <div style="font-size: 16px; font-weight: 700; margin-bottom: 3px;">
                    Obra: {{ c.titulo_obra }} <span style="font-size: 12px; font-weight: 500; color: var(--texto-secundario);">({{ c.codigo_obra }})</span>
                  </div>
                  <div style="font-size: 12px; color: var(--texto-secundario);">
                    pHash {{ c.similitud_visual_phash }}% · CLIP {{ c.similitud_semantica_clip }}% · {{ c.diferencias_detectadas }}
                  </div>
                </div>
                <div style="display: flex; gap: 8px;">
                  <button class="btn-primario" style="padding: 9px 14px; font-size: 12px;" (click)="abrirComparacion(c.id)">
                    Comparar →
                  </button>
                  <a class="btn-secundario" style="padding: 9px 14px; font-size: 12px; text-decoration: none;"
                     [href]="api.obtenerUrlDescargaPdf(c.id)" target="_blank">
                    PDF
                  </a>
                </div>
              </div>
            </div>
          </div>

          <!-- ==================== 6B. COMPARAR LADO A LADO ==================== -->
          <div *ngIf="vistaActual === 'comparar' && coincidenciaDetalle">
            <a (click)="navegar('coincidencias')" style="font-size: 13px; color: var(--morado-primario); cursor: pointer; font-weight: 600;">
              ← Volver a Coincidencias
            </a>

            <div class="tarjeta-blanca" style="margin-top: 14px;">
              <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 18px; flex-wrap: wrap; gap: 12px;">
                <div>
                  <span style="font-size: 11px; color: var(--texto-secundario); font-weight: 700;">CASO {{ coincidenciaDetalle.codigo_caso }} · {{ coincidenciaDetalle.plataforma }}</span>
                  <h1 style="font-size: 24px; font-weight: 800;">Comparativa técnica: {{ coincidenciaDetalle.titulo_obra }}</h1>
                </div>
                <div style="font-size: 28px; font-weight: 800; color: var(--morado-primario);">
                  {{ coincidenciaDetalle.porcentaje_similitud }}% similitud
                </div>
              </div>

              <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 20px;">
                <div style="padding: 14px; background: var(--bg-soft); border-radius: 12px; border: 1px solid var(--borde-gris);">
                  <div style="font-size: 12px; font-weight: 700; margin-bottom: 8px; color: var(--verde-exito);">Tu obra protegida ({{ coincidenciaDetalle.fecha_registro_obra }})</div>
                  <img [src]="coincidenciaDetalle.url_imagen_original" alt="Original" style="width: 100%; max-height: 300px; object-fit: contain; border-radius: 10px;">
                  <div style="font-size: 11px; color: var(--texto-secundario); margin-top: 8px;">
                    Huella: <code>{{ coincidenciaDetalle.hash_original_corto }}</code> · Cert. {{ coincidenciaDetalle.codigo_certificado }}
                  </div>
                </div>
                <div style="padding: 14px; background: var(--bg-soft); border-radius: 12px; border: 1px solid var(--borde-gris);">
                  <div style="font-size: 12px; font-weight: 700; margin-bottom: 8px; color: var(--ambar-alerta);">Coincidencia detectada ({{ coincidenciaDetalle.fecha_deteccion }})</div>
                  <img [src]="coincidenciaDetalle.url_imagen_copia" alt="Copia detectada" style="width: 100%; max-height: 300px; object-fit: contain; border-radius: 10px;">
                  <div style="font-size: 11px; color: var(--texto-secundario); margin-top: 8px; word-break: break-all;">
                    Origen: {{ coincidenciaDetalle.url_detectada }}
                  </div>
                </div>
              </div>

              <div style="padding: 14px; background: var(--bg-soft); border-radius: 12px; margin-bottom: 18px; font-size: 13px; display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px;">
                <div><strong>Similitud pHash:</strong> {{ coincidenciaDetalle.similitud_visual_phash }}%</div>
                <div><strong>Similitud CLIP:</strong> {{ coincidenciaDetalle.similitud_semantica_clip }}%</div>
                <div><strong>Marca DCT/DWT:</strong> {{ coincidenciaDetalle.marca_invisible_identificada ? 'Identificada en copia' : 'No detectada' }}</div>
                <div style="grid-column: span 3;"><strong>Diferencias observadas:</strong> {{ coincidenciaDetalle.diferencias_detectadas }}</div>
              </div>

              <div style="display: flex; justify-content: space-between; flex-wrap: wrap; gap: 10px;">
                <div style="display: flex; gap: 10px; flex-wrap: wrap;">
                  <button class="btn-primario" (click)="cambiarEstadoCoincidencia(coincidenciaDetalle.id, 'Confirmado')">Confirmar plagio</button>
                  <button class="btn-secundario" (click)="cambiarEstadoCoincidencia(coincidenciaDetalle.id, 'Reclamo')">Enviar reclamo a moderación</button>
                  <button class="btn-secundario" (click)="cambiarEstadoCoincidencia(coincidenciaDetalle.id, 'Descartado')">Descartar coincidencia</button>
                </div>
                <a class="btn-primario" style="text-decoration: none;" [href]="api.obtenerUrlDescargaPdf(coincidenciaDetalle.id)" target="_blank">
                  Descargar reporte técnico PDF
                </a>
              </div>
            </div>
          </div>

          <!-- ==================== 7. EXPLORAR Y RECLAMAR AUTORÍA ==================== -->
          <div *ngIf="vistaActual === 'explorar_reclamar'">
            <div style="display: flex; justify-content: space-between; align-items: flex-end; margin-bottom: 18px; flex-wrap: wrap; gap: 12px;">
              <div>
                <p style="font-size: 11px; font-weight: 700; color: var(--texto-secundario); text-transform: uppercase;">DEFENSA DEL AUTOR ORIGINAL</p>
                <h1 style="font-size: 28px; font-weight: 800;">Explorar catálogo y reclamar autoría</h1>
                <p style="font-size: 13px; color: var(--texto-secundario);">
                  Si otro usuario publicó tu ilustración sin permiso antes que tú, búscala aquí o sube tu archivo para reportarla a moderación.
                </p>
              </div>
              <div style="display: flex; gap: 8px;">
                <button [class]="tabExplorar === 'catalogo' ? 'btn-primario' : 'btn-secundario'" style="padding: 9px 16px; font-size: 13px;"
                        (click)="tabExplorar = 'catalogo'; cargarCatalogoExplorar()">
                  Explorar obras
                </button>
                <button [class]="tabExplorar === 'mis_reportes' ? 'btn-primario' : 'btn-secundario'" style="padding: 9px 16px; font-size: 13px;"
                        (click)="tabExplorar = 'mis_reportes'; cargarMisReportesPlagio()">
                  Mis reclamos ({{ misReportesPlagio.length }})
                </button>
              </div>
            </div>

            <!-- SUBTAB CATÁLOGO AJENO -->
            <div *ngIf="tabExplorar === 'catalogo'">
              <div class="tarjeta-blanca" style="margin-bottom: 20px; display: grid; grid-template-columns: 1.1fr 1.2fr; gap: 18px; align-items: center;">
                <div>
                  <label style="font-size: 12px; font-weight: 700; display: block; margin-bottom: 6px;">Buscar por título o código de obra</label>
                  <div style="display: flex; gap: 8px;">
                    <input type="text" class="input-aegis" [(ngModel)]="buscarCatalogoTxt" (ngModelChange)="cargarCatalogoExplorar()" placeholder="Ej: Horizonte, OBRA-006...">
                  </div>
                </div>
                <div>
                  <label style="font-size: 12px; font-weight: 700; display: block; margin-bottom: 6px;">O sube tu ilustración original para detectar copias subidas por terceros</label>
                  <div style="display: flex; gap: 8px; align-items: center;">
                    <input type="file" class="input-aegis" accept=".png,.jpg,.jpeg,.webp" (change)="buscarSimilaresPorArchivo($event)">
                    <button *ngIf="similaresCatalogo" class="btn-secundario" style="padding: 10px 12px; white-space: nowrap;" (click)="similaresCatalogo = null">Limpiar</button>
                  </div>
                </div>
              </div>

              <!-- Coincidencias visuales en catálogo ajeno -->
              <div *ngIf="similaresCatalogo" class="tarjeta-blanca" style="margin-bottom: 20px;">
                <h3 style="font-size: 15px; font-weight: 700; margin-bottom: 10px;">
                  Resultados visuales en el catálogo ({{ similaresCatalogo.total_encontradas }})
                </h3>
                <div *ngIf="similaresCatalogo.total_encontradas === 0" style="font-size: 13px; color: var(--texto-secundario);">
                  No se detectaron obras de otros usuarios con similitud visual &gt;= 60%.
                </div>
                <div *ngFor="let m of (similaresCatalogo.coincidencias || [])"
                     style="display: flex; justify-content: space-between; align-items: center; gap: 14px; padding: 12px; border: 1px solid var(--borde-gris); border-radius: 12px; margin-bottom: 8px;">
                  <div style="display: flex; gap: 12px; align-items: center;">
                    <img [src]="m.url_imagen" [alt]="m.titulo" style="width: 68px; height: 68px; object-fit: cover; border-radius: 8px;">
                    <div>
                      <div style="font-weight: 700; font-size: 14px;">{{ m.titulo }} ({{ m.codigo_obra }})</div>
                      <div style="font-size: 12px; color: var(--texto-secundario);">Publicado por {{ m.autor }} · {{ m.fecha_registro }}</div>
                      <div style="font-size: 12px; color: var(--morado-primario); font-weight: 700;">
                        {{ m.porcentaje_similitud }}% similitud (pHash {{ m.similitud_visual_phash }}% · CLIP {{ m.similitud_semantica_clip }}%)
                      </div>
                    </div>
                  </div>
                  <button class="btn-primario" style="padding: 8px 14px; font-size: 12px;"
                          (click)="abrirModalReportePlagio({ id: m.obra_id, titulo: m.titulo, codigo_obra: m.codigo_obra, autor: m.autor, url_imagen: m.url_imagen })">
                    Reportar autoría previa
                  </button>
                </div>
              </div>

              <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px;">
                <div *ngFor="let o of catalogoExplorar" class="tarjeta-blanca" style="padding: 16px; display: flex; flex-direction: column; justify-content: space-between;">
                  <div>
                    <img [src]="o.url_imagen" [alt]="o.titulo" style="width: 100%; height: 170px; object-fit: cover; border-radius: 10px; margin-bottom: 10px;">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px;">
                      <span style="font-size: 11px; color: var(--texto-secundario);">{{ o.codigo_obra }}</span>
                      <span *ngIf="o.estado_mi_reporte" class="badge badge-alerta">Reclamo {{ o.estado_mi_reporte }}</span>
                    </div>
                    <h3 style="font-size: 15px; font-weight: 700; margin-bottom: 3px;">{{ o.titulo }}</h3>
                    <p style="font-size: 12px; color: var(--texto-secundario); margin-bottom: 10px;">Autor registrado: {{ o.autor }} · {{ o.fecha_registro }}</p>
                  </div>
                  <button class="btn-secundario" style="width: 100%; font-size: 12px;"
                          [disabled]="o.estado_mi_reporte === 'Pendiente'"
                          (click)="abrirModalReportePlagio(o)">
                    {{ o.estado_mi_reporte === 'Pendiente' ? 'Reclamo pendiente de revisión' : 'Reportar plagio / Reclamar autoría' }}
                  </button>
                </div>
              </div>
            </div>

            <!-- SUBTAB MIS RECLAMOS ENVIADOS -->
            <div *ngIf="tabExplorar === 'mis_reportes'" class="tarjeta-blanca">
              <div *ngIf="misReportesPlagio.length === 0" style="text-align: center; padding: 30px; color: var(--texto-secundario);">
                No has enviado reclamos formales de autoría hasta el momento.
              </div>
              <div *ngFor="let r of misReportesPlagio"
                   style="display: grid; grid-template-columns: 90px 1fr; gap: 16px; padding: 14px 0; border-bottom: 1px solid var(--borde-gris);">
                <img [src]="r.url_imagen_reportada" [alt]="r.titulo_obra" style="width: 90px; height: 90px; object-fit: cover; border-radius: 10px;">
                <div>
                  <div style="display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 4px;">
                    <strong>{{ r.codigo_reporte }} · {{ r.titulo_obra }}</strong>
                    <span class="badge" [ngClass]="r.estado === 'Aprobado' ? 'badge-protegida' : (r.estado === 'Rechazado' ? 'badge-error' : 'badge-alerta')">
                      {{ r.estado }}
                    </span>
                  </div>
                  <p style="font-size: 12px; color: var(--texto-secundario);">Motivo: {{ r.motivo }} · Publicado por {{ r.autor_reportado }}</p>
                  <p style="font-size: 12px; margin-top: 4px;">{{ r.descripcion_evidencia }}</p>
                  <p *ngIf="r.similitud_prueba_porcentaje" style="font-size: 11px; color: var(--morado-primario); margin-top: 4px;">
                    Similitud calculada con tu archivo de respaldo: <strong>{{ r.similitud_prueba_porcentaje }}%</strong>
                  </p>
                  <div *ngIf="r.clasificacion_caso || r.comentarios_moderador"
                       style="margin-top: 8px; padding: 8px 12px; border-radius: 8px; background: var(--bg-soft); font-size: 12px;">
                    <strong>Resolución ({{ r.clasificacion_caso }}):</strong> {{ r.comentarios_moderador }}
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- ==================== 8. REPORTES PDF ==================== -->
          <div *ngIf="vistaActual === 'reportes'">
            <p style="font-size: 11px; font-weight: 700; color: var(--texto-secundario); text-transform: uppercase;">EVIDENCIA LEGAL</p>
            <h1 style="font-size: 28px; font-weight: 800; margin-bottom: 18px;">Reportes de autoría y evidencia técnica (PDF)</h1>

            <div class="tarjeta-blanca" style="margin-bottom: 20px;">
              <h2 style="font-size: 16px; font-weight: 700; margin-bottom: 10px;">Reportes de autoría por obra registrada</h2>
              <div *ngIf="obrasLista.length === 0" style="text-align: center; padding: 20px; color: var(--texto-secundario);">
                Aún no tienes obras protegidas registradas.
              </div>
              <div *ngFor="let o of obrasLista"
                   style="display: flex; justify-content: space-between; align-items: center; gap: 14px; padding: 12px 0; border-bottom: 1px solid var(--borde-gris); flex-wrap: wrap;">
                <div>
                  <div style="font-weight: 700; font-size: 15px;">{{ o.codigo_obra }} · {{ o.titulo }}</div>
                  <div style="font-size: 12px; color: var(--texto-secundario);">
                    Certificado {{ o.codigo_certificado }} · {{ o.fecha_registro }} · {{ o.estado }}
                  </div>
                </div>
                <div style="display: flex; gap: 8px;">
                  <a class="btn-secundario" style="padding: 8px 14px; font-size: 12px; text-decoration: none;"
                     [href]="api.obtenerUrlDescargaProtegida(o.id)" target="_blank">
                    Imagen blindada
                  </a>
                  <a class="btn-primario" style="padding: 8px 14px; font-size: 12px; text-decoration: none;"
                     [href]="api.obtenerUrlDescargaPdfObra(o.id)" target="_blank">
                    Descargar autoría PDF
                  </a>
                </div>
              </div>
            </div>

            <div class="tarjeta-blanca">
              <h2 style="font-size: 16px; font-weight: 700; margin-bottom: 10px;">Reportes periciales de coincidencias detectadas</h2>
              <div *ngIf="coincidenciasLista.length === 0" style="text-align: center; padding: 32px;">
                <p style="font-size: 15px; font-weight: 700; margin-bottom: 6px;">Sin reportes de coincidencias pendientes</p>
                <p style="font-size: 13px; color: var(--texto-secundario); margin-bottom: 16px;">
                  Cuando detectes coincidencias en Monitoreo podrás descargar aquí tu reporte PDF comparativo con huella Blockchain.
                </p>
                <button class="btn-primario" (click)="navegar('monitoreo')">Ir a Monitoreo</button>
              </div>

              <div *ngFor="let c of coincidenciasLista"
                   style="display: flex; justify-content: space-between; align-items: center; gap: 14px; padding: 14px 0; border-bottom: 1px solid var(--borde-gris);">
                <div>
                  <div style="font-weight: 700; font-size: 15px;">{{ c.codigo_caso }} · {{ c.titulo_obra }}</div>
                  <div style="font-size: 12px; color: var(--texto-secundario);">
                    {{ c.plataforma }} · Similitud {{ c.porcentaje_similitud }}% · {{ c.fecha_deteccion }}
                  </div>
                </div>
                <a class="btn-primario" style="padding: 9px 16px; font-size: 12px; text-decoration: none;"
                   [href]="api.obtenerUrlDescargaPdf(c.id)" target="_blank">
                  Descargar PDF
                </a>
              </div>
            </div>
          </div>

          <!-- ==================== 9. SUSCRIPCIONES Y PAGOS ==================== -->
          <div *ngIf="vistaActual === 'suscripciones'">
            <p style="font-size: 11px; font-weight: 700; color: var(--texto-secundario); text-transform: uppercase;">MEMBRESÍA Y FACTURACIÓN</p>
            <h1 style="font-size: 28px; font-weight: 800; margin-bottom: 18px;">Suscripción y pagos</h1>

            <div style="display: grid; grid-template-columns: 1.2fr 0.9fr; gap: 20px; margin-bottom: 20px;">
              <div class="tarjeta-blanca">
                <span class="badge badge-protegida" style="margin-bottom: 10px;">Plan activo</span>
                <h2 style="font-size: 24px; font-weight: 800;">Plan {{ perfil?.nombre_plan || 'Creador' }}</h2>
                <p style="font-size: 14px; color: var(--texto-secundario); margin: 4px 0 14px;">
                  {{ perfil?.precio_plan > 0 ? ('S/' + (perfil?.precio_plan | number:'1.2-2') + ' / ' + (perfil?.periodicidad_plan || 'Mensual')) : 'Gratuito' }}
                  · Hasta {{ perfil?.limite_obras_plan || 50 }} obras protegidas
                </p>
                <div style="font-size: 12px; color: var(--texto-secundario); margin-bottom: 16px;">
                  Próxima renovación: <strong>{{ perfil?.proxima_renovacion }}</strong>
                </div>
                <div style="display: flex; gap: 10px; flex-wrap: wrap;">
                  <button class="btn-primario" (click)="abrirModalCambiarPlan()">Cambiar o administrar plan</button>
                </div>
              </div>

              <div class="tarjeta-blanca">
                <h3 style="font-size: 15px; font-weight: 700; margin-bottom: 10px;">Método de pago</h3>
                <p style="font-size: 13px; color: var(--texto-secundario); margin-bottom: 16px;">
                  {{ perfil?.metodo_pago_resumen || 'Visa terminada en 4821 · vence 10/27' }}
                </p>
                <button class="btn-secundario" style="width: 100%;" (click)="abrirModalMetodoPago()">
                  Actualizar tarjeta o método de pago
                </button>
              </div>
            </div>

            <div class="tarjeta-blanca">
              <h3 style="font-size: 16px; font-weight: 700; margin-bottom: 12px;">Historial de pagos y comprobantes</h3>
              <div *ngIf="misPagos.length === 0" style="font-size: 13px; color: var(--texto-secundario);">
                Aún no hay movimientos de facturación registrados.
              </div>
              <div *ngFor="let pg of misPagos"
                   style="display: flex; justify-content: space-between; align-items: center; padding: 11px 0; border-bottom: 1px solid var(--borde-gris); font-size: 13px;">
                <div>
                  <strong>{{ pg.concepto }}</strong>
                  <div style="font-size: 11px; color: var(--texto-secundario);">{{ pg.codigo_comprobante }} · {{ pg.metodo_pago }} · {{ pg.fecha_pago }}</div>
                </div>
                <div style="text-align: right;">
                  <div style="font-weight: 700;">S/{{ pg.monto | number:'1.2-2' }}</div>
                  <span class="badge badge-protegida" style="font-size: 11px;">{{ pg.estado }}</span>
                </div>
              </div>
            </div>
          </div>

          <!-- ==================== 10. CENTRO DE AYUDA ==================== -->
          <div *ngIf="vistaActual === 'ayuda'">
            <div style="margin-bottom: 20px;">
              <p style="font-size: 11px; font-weight: 700; color: var(--texto-secundario); text-transform: uppercase;">SOPORTE Y GUÍAS</p>
              <h1 style="font-size: 28px; font-weight: 800;">Centro de ayuda de AegisArt</h1>
              <p style="font-size: 14px; color: var(--texto-secundario);">
                Aprende cómo funciona la protección contra IA, el registro Blockchain y la gestión de coincidencias.
              </p>
            </div>

            <div class="tarjeta-blanca" style="margin-bottom: 20px;">
              <div style="display: flex; gap: 12px; align-items: center; flex-wrap: wrap; margin-bottom: 14px;">
                <input type="text" class="input-aegis" style="flex: 1; min-width: 240px;"
                       [(ngModel)]="busquedaAyuda" (ngModelChange)="cargarAyuda()"
                       placeholder="Busca un tema (ej: blockchain, marca invisible, plagio, modo oscuro...)">
              </div>
              <div style="display: flex; gap: 8px; flex-wrap: wrap;">
                <button *ngFor="let cat of categoriasAyuda"
                        [class]="categoriaAyudaActiva === cat ? 'btn-primario' : 'btn-secundario'"
                        style="padding: 7px 14px; font-size: 12px;"
                        (click)="categoriaAyudaActiva = cat; cargarAyuda()">
                  {{ cat }}
                </button>
              </div>
            </div>

            <div *ngIf="articulosAyuda.length === 0" class="tarjeta-blanca" style="text-align: center; padding: 34px; margin-bottom: 20px;">
              <p style="font-size: 15px; font-weight: 700; margin-bottom: 6px;">No encontramos artículos para "{{ busquedaAyuda }}"</p>
              <p style="font-size: 13px; color: var(--texto-secundario); margin-bottom: 14px;">
                Prueba buscando términos más generales o envíanos tu consulta en el formulario de abajo.
              </p>
              <button class="btn-secundario" (click)="busquedaAyuda = ''; categoriaAyudaActiva = 'Todas'; cargarAyuda()">
                Ver todas las guías
              </button>
            </div>

            <div style="display: flex; flex-direction: column; gap: 12px; margin-bottom: 24px;">
              <div *ngFor="let art of articulosAyuda" class="tarjeta-blanca" style="padding: 18px; cursor: pointer;"
                   (click)="articuloExpandidoId = (articuloExpandidoId === art.id ? null : art.id)">
                <div style="display: flex; justify-content: space-between; align-items: center; gap: 12px;">
                  <div>
                    <span class="badge badge-monitoreo" style="margin-bottom: 6px; font-size: 11px;">{{ art.categoria }}</span>
                    <h3 style="font-size: 15px; font-weight: 700;">{{ art.titulo }}</h3>
                    <p style="font-size: 12px; color: var(--texto-secundario); margin-top: 2px;">{{ art.resumen }}</p>
                  </div>
                  <span style="font-size: 18px; color: var(--morado-primario);">{{ articuloExpandidoId === art.id ? '−' : '+' }}</span>
                </div>
                <div *ngIf="articuloExpandidoId === art.id" style="margin-top: 14px; padding-top: 12px; border-top: 1px solid var(--borde-gris); font-size: 13px; line-height: 1.6;">
                  <p style="margin-bottom: 10px;">{{ art.contenido }}</p>
                  <div *ngFor="let paso of (art.pasos || [])" style="font-size: 12px; color: var(--texto-secundario); margin-bottom: 4px;">
                    {{ paso }}
                  </div>
                </div>
              </div>
            </div>

            <!-- Formulario consulta personalizada -->
            <div class="tarjeta-blanca">
              <h3 style="font-size: 16px; font-weight: 700; margin-bottom: 6px;">¿Aún tienes dudas? Envíanos tu consulta</h3>
              <p style="font-size: 12px; color: var(--texto-secundario); margin-bottom: 14px;">Nuestro equipo de soporte revisará tu caso.</p>
              <div class="grupo-campo">
                <label>Asunto</label>
                <input type="text" class="input-aegis" [(ngModel)]="formConsultaAyuda.asunto" placeholder="Ej: Duda sobre verificación de certificado">
              </div>
              <div class="grupo-campo">
                <label>Mensaje</label>
                <textarea class="textarea-aegis" rows="3" [(ngModel)]="formConsultaAyuda.mensaje" placeholder="Describe detalladamente tu consulta (mínimo 10 caracteres)..."></textarea>
              </div>
              <div *ngIf="errorConsultaAyuda" style="color: var(--rojo-error); font-size: 12px; margin-bottom: 10px;">
                {{ errorConsultaAyuda }}
              </div>
              <button class="btn-primario" (click)="enviarConsultaSoporte()">Enviar consulta →</button>
            </div>
          </div>

          <!-- ==================== 11. CONFIGURACIÓN (Perfil + Tema + Bandeja de correos) ==================== -->
          <div *ngIf="vistaActual === 'configuracion'">
            <p style="font-size: 11px; font-weight: 700; color: var(--texto-secundario); text-transform: uppercase;">PREFERENCIAS</p>
            <h1 style="font-size: 28px; font-weight: 800; margin-bottom: 18px;">Configuración de cuenta</h1>

            <div style="display: grid; grid-template-columns: 1.1fr 0.9fr; gap: 20px; margin-bottom: 20px;">
              <div class="tarjeta-blanca">
                <h3 style="font-size: 16px; font-weight: 700; margin-bottom: 14px;">Datos de tu perfil</h3>
                <div class="grupo-campo">
                  <label>Nombre y apellido</label>
                  <input type="text" class="input-aegis" [(ngModel)]="formPerfil.nombre_apellido">
                </div>
                <div class="grupo-campo">
                  <label>Correo electrónico</label>
                  <input type="email" class="input-aegis" [(ngModel)]="formPerfil.correo">
                </div>
                <div class="grupo-campo">
                  <label>Especialidad artística</label>
                  <input type="text" class="input-aegis" [(ngModel)]="formPerfil.especialidad">
                </div>
                <div class="grupo-campo">
                  <label>Nueva contraseña (opcional, mínimo 8 caracteres)</label>
                  <input type="password" class="input-aegis" [(ngModel)]="formPerfil.nueva_contrasena" placeholder="Déjalo vacío para mantener tu clave actual">
                </div>
                <div *ngIf="errorPerfil" style="color: var(--rojo-error); font-size: 12px; margin-bottom: 10px;">
                  {{ errorPerfil }}
                </div>
                <button class="btn-primario" (click)="guardarPerfil()">Guardar cambios</button>
              </div>

              <!-- Preferencia de tema Claro / Oscuro -->
              <div class="tarjeta-blanca">
                <h3 style="font-size: 16px; font-weight: 700; margin-bottom: 6px;">Apariencia e interfaz</h3>
                <p style="font-size: 12px; color: var(--texto-secundario); margin-bottom: 14px;">
                  Elige el tema visual que prefieres; tu selección queda guardada en tu cuenta.
                </p>

                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 12px;">
                  <div (click)="seleccionarTema('claro')"
                       [style.border-color]="temaActual === 'claro' ? 'var(--morado-primario)' : 'var(--borde-gris)'"
                       [style.background]="temaActual === 'claro' ? 'var(--lavanda-suave)' : 'var(--bg-soft)'"
                       style="border: 2px solid; border-radius: 14px; padding: 16px; cursor: pointer;">
                    <div style="height: 46px; background: #fbfaff; border: 1px solid #e4dcfa; border-radius: 8px; margin-bottom: 10px; display: flex; align-items: center; justify-content: center; color: #22143b; font-weight: 700; font-size: 12px;">
                      ☀ Modo Claro
                    </div>
                    <div style="font-size: 13px; font-weight: 700;">Tema Claro</div>
                    <div style="font-size: 11px; color: var(--texto-secundario);">Fondo luminoso y limpio</div>
                  </div>

                  <div (click)="seleccionarTema('oscuro')"
                       [style.border-color]="temaActual === 'oscuro' ? 'var(--morado-primario)' : 'var(--borde-gris)'"
                       [style.background]="temaActual === 'oscuro' ? 'var(--lavanda-suave)' : 'var(--bg-soft)'"
                       style="border: 2px solid; border-radius: 14px; padding: 16px; cursor: pointer;">
                    <div style="height: 46px; background: #140d24; border: 1px solid #3a2d5c; border-radius: 8px; margin-bottom: 10px; display: flex; align-items: center; justify-content: center; color: #f3effd; font-weight: 700; font-size: 12px;">
                      🌙 Modo Oscuro
                    </div>
                    <div style="font-size: 13px; font-weight: 700;">Tema Oscuro</div>
                    <div style="font-size: 11px; color: var(--texto-secundario);">Menor fatiga visual</div>
                  </div>
                </div>
              </div>
            </div>

            <!-- Bandeja de avisos por correo -->
            <div class="tarjeta-blanca">
              <h3 style="font-size: 16px; font-weight: 700; margin-bottom: 6px;">Bandeja de avisos por correo electrónico</h3>
              <p style="font-size: 12px; color: var(--texto-secundario); margin-bottom: 14px;">
                Notificaciones enviadas a tu dirección cuando otro creador declara inspiración en una de tus obras.
              </p>

              <div *ngIf="correosRecibidos.length === 0" style="font-size: 13px; color: var(--texto-secundario); padding: 14px 0;">
                Aún no has recibido correos de reconocimiento de inspiración.
              </div>

              <div *ngFor="let mail of correosRecibidos"
                   style="display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 12px; border: 1px solid var(--borde-gris); border-radius: 12px; margin-bottom: 8px;">
                <div>
                  <div style="font-size: 13px; font-weight: 700;">{{ mail.asunto }}</div>
                  <div style="font-size: 11px; color: var(--texto-secundario); margin-top: 2px;">
                    Para: {{ mail.destinatario_correo }} · {{ mail.fecha_envio }} · <span style="color: var(--verde-exito);">{{ mail.estado_envio }}</span>
                  </div>
                </div>
                <button class="btn-secundario" style="padding: 7px 12px; font-size: 12px;" (click)="correoSeleccionado = mail">
                  Leer aviso
                </button>
              </div>
            </div>
          </div>

          <!-- ==================== 12. MODERACIÓN (Solo Moderador / Dueño) ==================== -->
          <div *ngIf="vistaActual === 'moderacion'">
            <div style="display: flex; justify-content: space-between; align-items: flex-end; margin-bottom: 18px; flex-wrap: wrap; gap: 12px;">
              <div>
                <p style="font-size: 11px; font-weight: 700; color: var(--morado-primario); text-transform: uppercase;">EQUIPO DE CONFIANZA Y SEGURIDAD</p>
                <h1 style="font-size: 28px; font-weight: 800;">Centro de moderación y revisión</h1>
              </div>
              <div style="display: flex; gap: 8px; flex-wrap: wrap;">
                <button [class]="tabModeracion === 'sospechosas' ? 'btn-primario' : 'btn-secundario'" style="padding: 8px 14px; font-size: 12px;"
                        (click)="tabModeracion = 'sospechosas'">
                  Obras detectadas ({{ datosModeracion?.obras_sospechosas?.length || 0 }})
                </button>
                <button [class]="tabModeracion === 'reportes' ? 'btn-primario' : 'btn-secundario'" style="padding: 8px 14px; font-size: 12px;"
                        (click)="tabModeracion = 'reportes'">
                  Reclamos de autoría ({{ datosModeracion?.reportes_plagio?.length || 0 }})
                </button>
                <button [class]="tabModeracion === 'apelaciones' ? 'btn-primario' : 'btn-secundario'" style="padding: 8px 14px; font-size: 12px;"
                        (click)="tabModeracion = 'apelaciones'">
                  Apelaciones ({{ datosModeracion?.casos_en_revision?.length || 0 }})
                </button>
              </div>
            </div>

            <!-- TAB 1: OBRAS DETECTADAS -->
            <div *ngIf="tabModeracion === 'sospechosas'" style="display: flex; flex-direction: column; gap: 14px;">
              <div *ngIf="!(datosModeracion?.obras_sospechosas?.length)" class="tarjeta-blanca" style="text-align: center; padding: 30px; color: var(--texto-secundario);">
                No hay obras sospechosas pendientes en este momento.
              </div>
              <div *ngFor="let ob of (datosModeracion?.obras_sospechosas || [])" class="tarjeta-blanca" style="display: grid; grid-template-columns: 110px 1fr; gap: 18px;">
                <img [src]="ob.url_imagen" [alt]="ob.titulo" style="width: 110px; height: 110px; object-fit: cover; border-radius: 10px; border: 1px solid var(--borde-gris);">
                <div>
                  <div style="display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 4px;">
                    <strong style="font-size: 16px;">{{ ob.titulo }} ({{ ob.codigo_obra }})</strong>
                    <span class="badge" [ngClass]="ob.estado_moderacion === 'Aprobada' ? 'badge-protegida' : (ob.estado_moderacion === 'Rechazada' ? 'badge-error' : 'badge-alerta')">
                      {{ ob.estado_moderacion }}
                    </span>
                  </div>
                  <p style="font-size: 12px; color: var(--texto-secundario); margin-bottom: 6px;">Autor: {{ ob.autor }} · {{ ob.fecha }}</p>
                  <p style="font-size: 12px; color: var(--ambar-alerta); margin-bottom: 8px;">{{ ob.motivo_sospecha }}</p>
                  <div *ngIf="ob.obra_similar_referencia" style="margin-bottom: 10px;">
                    <button class="btn-secundario" style="padding: 6px 12px; font-size: 12px;" (click)="obraSospechosaInspeccion = ob">
                      Inspeccionar comparación ({{ ob.obra_similar_referencia.similitud }}% vs "{{ ob.obra_similar_referencia.titulo }}") →
                    </button>
                  </div>
                  <div style="display: flex; gap: 8px; align-items: center; flex-wrap: wrap;">
                    <input type="text" class="input-aegis" style="flex: 1; min-width: 220px;" [(ngModel)]="ob.comentario_moderador" placeholder="Observaciones para el autor...">
                    <button class="btn-primario" style="padding: 8px 14px; font-size: 12px;"
                            [disabled]="!permisoMod('puede_revisar_sospechosas')"
                            (click)="decidirObraSospechosa(ob.id, 'Aprobada', ob.comentario_moderador)">
                      Aprobar obra
                    </button>
                    <button class="btn-secundario" style="padding: 8px 14px; font-size: 12px; color: var(--rojo-error);"
                            [disabled]="!permisoMod('puede_revisar_sospechosas')"
                            (click)="decidirObraSospechosa(ob.id, 'Rechazada', ob.comentario_moderador)">
                      Rechazar por plagio
                    </button>
                  </div>
                </div>
              </div>
            </div>

            <!-- TAB 2: RECLAMOS DE AUTORÍA -->
            <div *ngIf="tabModeracion === 'reportes'" style="display: flex; flex-direction: column; gap: 14px;">
              <div *ngIf="!(datosModeracion?.reportes_plagio?.length)" class="tarjeta-blanca" style="text-align: center; padding: 30px; color: var(--texto-secundario);">
                No hay reclamos de autoría registrados.
              </div>
              <div *ngFor="let rp of (datosModeracion?.reportes_plagio || [])" class="tarjeta-blanca">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
                  <div>
                    <strong style="font-size: 16px;">{{ rp.codigo_reporte }} · {{ rp.titulo_obra }} ({{ rp.codigo_obra }})</strong>
                    <div style="font-size: 12px; color: var(--texto-secundario);">
                      Reclama: <strong>{{ rp.reportante }}</strong> · Autor reportado: {{ rp.autor_reportado }} · {{ rp.fecha_creacion }}
                    </div>
                  </div>
                  <span class="badge" [ngClass]="rp.estado === 'Aprobado' ? 'badge-protegida' : (rp.estado === 'Rechazado' ? 'badge-error' : 'badge-alerta')">
                    {{ rp.estado }}
                  </span>
                </div>

                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-bottom: 12px;">
                  <div style="padding: 10px; background: var(--bg-soft); border-radius: 10px;">
                    <div style="font-size: 11px; font-weight: 700; margin-bottom: 6px;">Publicación reportada en catálogo</div>
                    <img [src]="rp.url_imagen_reportada" alt="Reportada" style="width: 100%; max-height: 170px; object-fit: contain; border-radius: 8px;">
                  </div>
                  <div style="padding: 10px; background: var(--bg-soft); border-radius: 10px;">
                    <div style="font-size: 11px; font-weight: 700; margin-bottom: 6px;">
                      Prueba del reclamante
                      <span *ngIf="rp.similitud_prueba_porcentaje" style="color: var(--morado-primario);">({{ rp.similitud_prueba_porcentaje }}% similitud IA)</span>
                    </div>
                    <img *ngIf="rp.url_archivo_prueba" [src]="rp.url_archivo_prueba" alt="Prueba" style="width: 100%; max-height: 170px; object-fit: contain; border-radius: 8px;">
                    <p *ngIf="!rp.url_archivo_prueba" style="font-size: 12px; color: var(--texto-secundario); padding: 24px 0;">
                      Sin archivo adjunto (evidencia textual / URL externa).
                    </p>
                  </div>
                </div>

                <p style="font-size: 13px; margin-bottom: 6px;"><strong>Motivo:</strong> {{ rp.motivo }}</p>
                <p style="font-size: 12px; color: var(--texto-secundario); margin-bottom: 10px;">{{ rp.descripcion_evidencia }}</p>

                <div *ngIf="rp.estado === 'Pendiente'" style="display: grid; grid-template-columns: 240px 1fr auto auto; gap: 10px; align-items: center;">
                  <select class="select-aegis" [(ngModel)]="rp.clasificacionInput">
                    <option value="Uso no autorizado de arte previo">Uso no autorizado de arte previo</option>
                    <option value="Derivación sin atribución">Derivación sin atribución</option>
                    <option value="Autoría original verificada">Autoría original verificada</option>
                    <option value="Evidencia insuficiente">Evidencia insuficiente</option>
                  </select>
                  <input type="text" class="input-aegis" [(ngModel)]="rp.comentarioInput" placeholder="Justificación técnica (mín. 10 caracteres)...">
                  <button class="btn-primario" style="padding: 9px 14px; font-size: 12px;"
                          [disabled]="!permisoMod('puede_gestionar_reportes')"
                          (click)="resolverReportePlagioUI(rp, 'Aprobado')">
                    Aprobar y retirar obra
                  </button>
                  <button class="btn-secundario" style="padding: 9px 14px; font-size: 12px;"
                          [disabled]="!permisoMod('puede_gestionar_reportes')"
                          (click)="resolverReportePlagioUI(rp, 'Rechazado')">
                    Rechazar reclamo
                  </button>
                </div>
                <div *ngIf="rp.estado !== 'Pendiente'" style="padding: 10px; border-radius: 8px; background: var(--bg-soft); font-size: 12px;">
                  <strong>Clasificación:</strong> {{ rp.clasificacion_caso }} · <strong>Comentario:</strong> {{ rp.comentarios_moderador }}
                </div>
              </div>
            </div>

            <!-- TAB 3: APELACIONES DE MONITOREO -->
            <div *ngIf="tabModeracion === 'apelaciones'" style="display: flex; flex-direction: column; gap: 12px;">
              <div *ngIf="!(datosModeracion?.casos_en_revision?.length)" class="tarjeta-blanca" style="text-align: center; padding: 30px; color: var(--texto-secundario);">
                No hay apelaciones en revisión actualmente.
              </div>
              <div *ngFor="let caso of (datosModeracion?.casos_en_revision || [])" class="tarjeta-blanca">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
                  <strong>{{ caso.codigo_completo }} · {{ caso.obra_titulo }}</strong>
                  <span class="badge" [ngClass]="caso.estado_moderador === 'Aceptada' ? 'badge-protegida' : (caso.estado_moderador === 'Rechazada' ? 'badge-error' : 'badge-alerta')">
                    {{ caso.estado_moderador || 'En revisión' }}
                  </span>
                </div>
                <p style="font-size: 12px; color: var(--texto-secundario); margin-bottom: 10px;">
                  Autor: {{ caso.autor }} · Similitud: {{ caso.similitud }}% · Marca DCT: {{ caso.marca_invisible_detectada ? 'Sí' : 'No' }}
                </p>
                <div style="display: flex; gap: 10px; flex-wrap: wrap;">
                  <input type="text" class="input-aegis" style="flex: 1;" [(ngModel)]="caso.comentarios_moderador" placeholder="Resolución de apelación...">
                  <button class="btn-primario" style="padding: 8px 14px; font-size: 12px;"
                          [disabled]="!permisoMod('puede_resolver_apelaciones')"
                          (click)="decidirApelacion(caso.id, 'Aceptada', caso.comentarios_moderador)">
                    Aceptar reclamo
                  </button>
                  <button class="btn-secundario" style="padding: 8px 14px; font-size: 12px;"
                          [disabled]="!permisoMod('puede_resolver_apelaciones')"
                          (click)="decidirApelacion(caso.id, 'Rechazada', caso.comentarios_moderador)">
                    Desestimar
                  </button>
                </div>
              </div>
            </div>

            <!-- Rendimiento del Motor IA (solo si tiene permiso) -->
            <div *ngIf="permisoMod('puede_ver_metricas_ia') && metricasIa" class="tarjeta-blanca" style="margin-top: 20px;">
              <h3 style="font-size: 15px; font-weight: 700; margin-bottom: 10px;">Rendimiento del motor de clasificación visual</h3>
              <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; font-size: 13px;">
                <div style="padding: 12px; background: var(--bg-soft); border-radius: 10px;">
                  <div style="font-size: 11px; color: var(--texto-secundario);">Algoritmo activo</div>
                  <strong>{{ metricasIa.algoritmo }}</strong>
                </div>
                <div style="padding: 12px; background: var(--bg-soft); border-radius: 10px;">
                  <div style="font-size: 11px; color: var(--texto-secundario);">Exactitud (Test)</div>
                  <strong style="color: var(--morado-primario);">{{ metricasIa.accuracy_porcentaje }}%</strong>
                </div>
                <div style="padding: 12px; background: var(--bg-soft); border-radius: 10px;">
                  <div style="font-size: 11px; color: var(--texto-secundario);">F1-Score (Test)</div>
                  <strong style="color: var(--verde-exito);">{{ metricasIa.f1_score_porcentaje }}%</strong>
                </div>
                <div style="padding: 12px; background: var(--bg-soft); border-radius: 10px;">
                  <div style="font-size: 11px; color: var(--texto-secundario);">Muestras auditadas</div>
                  <strong>{{ metricasIa.total_registros_dataset }} imágenes</strong>
                </div>
              </div>
            </div>
          </div>

          <!-- ==================== 13. PANEL EJECUTIVO DUEÑO (KPIs + Gráficos SVG + Planes + Moderadores) ==================== -->
          <div *ngIf="vistaActual === 'admin_planes'">
            <div style="display: flex; justify-content: space-between; align-items: flex-end; margin-bottom: 18px; flex-wrap: wrap; gap: 12px;">
              <div>
                <p style="font-size: 11px; font-weight: 700; color: var(--morado-primario); text-transform: uppercase;">ADMINISTRACIÓN EJECUTIVA</p>
                <h1 style="font-size: 28px; font-weight: 800;">Panel de gestión y analítica</h1>
              </div>
              <div style="display: flex; gap: 8px; flex-wrap: wrap;">
                <button [class]="tabAdmin === 'metricas' ? 'btn-primario' : 'btn-secundario'" style="padding: 9px 15px; font-size: 13px;"
                        (click)="tabAdmin = 'metricas'; cargarAdmin()">
                  Resumen y gráficos
                </button>
                <button [class]="tabAdmin === 'planes' ? 'btn-primario' : 'btn-secundario'" style="padding: 9px 15px; font-size: 13px;"
                        (click)="tabAdmin = 'planes'; cargarPlanes()">
                  Planes de suscripción
                </button>
                <button [class]="tabAdmin === 'moderadores' ? 'btn-primario' : 'btn-secundario'" style="padding: 9px 15px; font-size: 13px;"
                        (click)="tabAdmin = 'moderadores'; cargarModeradores()">
                  Equipo de moderación
                </button>
              </div>
            </div>

            <!-- SUBTAB 1: MÉTRICAS Y GRÁFICOS VISUALES (US-12) -->
            <div *ngIf="tabAdmin === 'metricas' && metricasDueno">
              <div style="display: grid; grid-template-columns: repeat(5, 1fr); gap: 14px; margin-bottom: 20px;">
                <div class="tarjeta-blanca" style="padding: 18px;">
                  <div style="font-size: 11px; color: var(--texto-secundario); margin-bottom: 6px;">Artistas registrados</div>
                  <div style="font-size: 28px; font-weight: 800; color: var(--morado-primario);">{{ metricasDueno.total_artistas_registrados }}</div>
                </div>
                <div class="tarjeta-blanca" style="padding: 18px;">
                  <div style="font-size: 11px; color: var(--texto-secundario); margin-bottom: 6px;">Obras protegidas</div>
                  <div style="font-size: 28px; font-weight: 800;">{{ metricasDueno.total_obras_registradas }}</div>
                </div>
                <div class="tarjeta-blanca" style="padding: 18px;">
                  <div style="font-size: 11px; color: var(--texto-secundario); margin-bottom: 6px;">Certificados Blockchain</div>
                  <div style="font-size: 28px; font-weight: 800; color: var(--verde-exito);">{{ metricasDueno.total_certificados_blockchain }}</div>
                </div>
                <div class="tarjeta-blanca" style="padding: 18px;">
                  <div style="font-size: 11px; color: var(--texto-secundario); margin-bottom: 6px;">Moderadores activos</div>
                  <div style="font-size: 28px; font-weight: 800; color: var(--azul-info);">{{ metricasDueno.total_moderadores_activos }}</div>
                </div>
                <div class="tarjeta-blanca" style="padding: 18px;">
                  <div style="font-size: 11px; color: var(--texto-secundario); margin-bottom: 6px;">Ingreso mensual est.</div>
                  <div style="font-size: 24px; font-weight: 800; color: var(--verde-exito);">S/{{ metricasDueno.ingresos_mensuales_estimados | number:'1.2-2' }}</div>
                </div>
              </div>

              <!-- Fila 1 de Gráficos SVG -->
              <div style="display: grid; grid-template-columns: 1.25fr 1fr; gap: 20px; margin-bottom: 20px;">
                <!-- Gráfico 1: Barras agrupadas SVG de crecimiento mensual -->
                <div class="tarjeta-blanca">
                  <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; flex-wrap: wrap; gap: 8px;">
                    <div>
                      <h3 style="font-size: 15px; font-weight: 700;">Crecimiento de artistas y obras</h3>
                      <p style="font-size: 12px; color: var(--texto-secundario);">Evolución comparativa del catálogo y comunidad</p>
                    </div>
                    <div style="display: flex; gap: 12px; font-size: 11px;">
                      <span style="display: inline-flex; align-items: center; gap: 5px;">
                        <span style="width: 10px; height: 10px; border-radius: 3px; background: #129c68; display: inline-block;"></span> Artistas
                      </span>
                      <span style="display: inline-flex; align-items: center; gap: 5px;">
                        <span style="width: 10px; height: 10px; border-radius: 3px; background: #7b4dff; display: inline-block;"></span> Obras
                      </span>
                    </div>
                  </div>

                  <svg viewBox="0 0 480 215" style="width: 100%; height: 220px; display: block;">
                    <line x1="40" y1="25" x2="460" y2="25" stroke="var(--borde-gris)" stroke-dasharray="4 4"/>
                    <line x1="40" y1="75" x2="460" y2="75" stroke="var(--borde-gris)" stroke-dasharray="4 4"/>
                    <line x1="40" y1="125" x2="460" y2="125" stroke="var(--borde-gris)" stroke-dasharray="4 4"/>
                    <line x1="40" y1="175" x2="460" y2="175" stroke="var(--borde-gris)" stroke-width="1.5"/>

                    <g *ngFor="let g of barrasCrecimientoSvg()">
                      <rect [attr.x]="g.xArt" [attr.y]="g.yArt" width="26" [attr.height]="g.hArt" rx="5" fill="#129c68"/>
                      <text [attr.x]="g.xArt + 13" [attr.y]="g.yArt - 5" text-anchor="middle" font-size="10" font-weight="700" fill="var(--texto-principal)">{{ g.artistas }}</text>

                      <rect [attr.x]="g.xObra" [attr.y]="g.yObra" width="26" [attr.height]="g.hObra" rx="5" fill="#7b4dff"/>
                      <text [attr.x]="g.xObra + 13" [attr.y]="g.yObra - 5" text-anchor="middle" font-size="10" font-weight="700" fill="var(--texto-principal)">{{ g.obras }}</text>

                      <text [attr.x]="g.xCentro" y="196" text-anchor="middle" font-size="11" fill="var(--texto-secundario)">{{ g.mes }}</text>
                    </g>
                  </svg>
                </div>

                <!-- Gráfico 2: Donut SVG de estado de obras -->
                <div class="tarjeta-blanca">
                  <h3 style="font-size: 15px; font-weight: 700; margin-bottom: 4px;">Distribución del portafolio por estado</h3>
                  <p style="font-size: 12px; color: var(--texto-secundario); margin-bottom: 12px;">Proporción actual de obras registradas</p>

                  <div style="display: flex; align-items: center; gap: 20px; flex-wrap: wrap;">
                    <svg viewBox="0 0 150 150" style="width: 156px; height: 156px; flex-shrink: 0;">
                      <circle cx="75" cy="75" r="52" fill="none" stroke="var(--bg-muted)" stroke-width="20"/>
                      <circle *ngFor="let seg of segmentosDonutEstados()"
                              cx="75" cy="75" r="52" fill="none"
                              [attr.stroke]="seg.color"
                              stroke-width="20"
                              [attr.stroke-dasharray]="seg.dashArray"
                              [attr.stroke-dashoffset]="seg.dashOffset"
                              transform="rotate(-90 75 75)"/>
                      <text x="75" y="72" text-anchor="middle" font-size="22" font-weight="800" fill="var(--texto-principal)">
                        {{ metricasDueno.total_obras_registradas }}
                      </text>
                      <text x="75" y="88" text-anchor="middle" font-size="10" fill="var(--texto-secundario)">obras</text>
                    </svg>

                    <div style="flex: 1; display: flex; flex-direction: column; gap: 8px; font-size: 12px;">
                      <div *ngFor="let item of segmentosDonutEstados()" style="display: flex; justify-content: space-between; align-items: center; gap: 8px;">
                        <span style="display: inline-flex; align-items: center; gap: 7px;">
                          <span [style.background]="item.color" style="width: 10px; height: 10px; border-radius: 3px; display: inline-block;"></span>
                          {{ item.estado }}
                        </span>
                        <strong>{{ item.cantidad }} ({{ item.porcentaje }}%)</strong>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              <!-- Fila 2 de Gráficos: Adopción de planes + Actividad de seguridad -->
              <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 20px;">
                <div class="tarjeta-blanca">
                  <h3 style="font-size: 15px; font-weight: 700; margin-bottom: 4px;">Artistas por plan de suscripción</h3>
                  <p style="font-size: 12px; color: var(--texto-secundario); margin-bottom: 14px;">Distribución comercial y cobertura elegida</p>
                  <div *ngFor="let dp of (metricasDueno.distribucion_planes || [])" style="margin-bottom: 12px;">
                    <div style="display: flex; justify-content: space-between; font-size: 12px; margin-bottom: 4px;">
                      <strong>{{ dp.plan }} <span style="font-weight: 400; color: var(--texto-secundario);">(S/{{ dp.precio | number:'1.2-2' }})</span></strong>
                      <span>{{ dp.artistas }} artista(s)</span>
                    </div>
                    <div class="barra-progreso-fondo" style="margin: 0; height: 10px;">
                      <div class="barra-progreso-relleno" [style.width.%]="anchoBarraPlan(dp.artistas)"></div>
                    </div>
                  </div>
                </div>

                <div class="tarjeta-blanca">
                  <h3 style="font-size: 15px; font-weight: 700; margin-bottom: 4px;">Actividad de protección y alertas</h3>
                  <p style="font-size: 12px; color: var(--texto-secundario); margin-bottom: 14px;">Eventos detectados por el sistema de monitoreo y moderación</p>
                  <div *ngFor="let act of (metricasDueno.actividad_seguridad || [])" style="margin-bottom: 12px;">
                    <div style="display: flex; justify-content: space-between; font-size: 12px; margin-bottom: 4px;">
                      <strong>{{ act.etiqueta }}</strong>
                      <span>{{ act.valor }} evento(s)</span>
                    </div>
                    <div class="barra-progreso-fondo" style="margin: 0; height: 10px;">
                      <div class="barra-progreso-relleno" style="background: linear-gradient(90deg, var(--azul-info), var(--morado-primario));" [style.width.%]="anchoBarraSeguridad(act.valor)"></div>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <!-- SUBTAB 2: PLANES DE SUSCRIPCIÓN (US-06) -->
            <div *ngIf="tabAdmin === 'planes'">
              <div class="tarjeta-blanca" style="margin-bottom: 16px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px;">
                <div style="display: flex; gap: 10px; flex-wrap: wrap;">
                  <input type="text" class="input-aegis" style="width: 210px;" [(ngModel)]="filtroBuscarPlan" (ngModelChange)="cargarPlanes()" placeholder="Buscar plan...">
                  <select class="select-aegis" style="width: 170px;" [(ngModel)]="filtroEstadoPlan" (ngModelChange)="cargarPlanes()">
                    <option value="Todos los estados">Todos los estados</option>
                    <option value="Activo">Activo</option>
                    <option value="Inactivo">Inactivo</option>
                  </select>
                  <select class="select-aegis" style="width: 190px;" [(ngModel)]="filtroPeriodPlan" (ngModelChange)="cargarPlanes()">
                    <option value="Todas las periodicidades">Todas las periodicidades</option>
                    <option value="Semanal">Semanal</option>
                    <option value="Mensual">Mensual</option>
                    <option value="Anual">Anual</option>
                  </select>
                </div>
                <button class="btn-primario" (click)="abrirModalNuevoPlan()">+ Crear plan</button>
              </div>

              <div style="display: grid; grid-template-columns: repeat(2, 1fr); gap: 16px;">
                <div *ngFor="let p of planesLista" class="tarjeta-blanca">
                  <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
                    <h3 style="font-size: 18px; font-weight: 800;">{{ p.nombre }}</h3>
                    <span class="badge" [ngClass]="p.estado === 'Activo' ? 'badge-protegida' : 'badge-inactivo'">{{ p.estado }}</span>
                  </div>
                  <p style="font-size: 13px; color: var(--texto-secundario); margin-bottom: 10px;">{{ p.descripcion }}</p>
                  <div style="font-size: 22px; font-weight: 800; color: var(--morado-primario); margin-bottom: 8px;">
                    {{ p.precio_formateado }} <span style="font-size: 12px; font-weight: 500; color: var(--texto-secundario);">/ {{ p.periodicidad }}</span>
                  </div>
                  <div style="font-size: 12px; color: var(--texto-secundario); margin-bottom: 14px;">
                    Protege hasta <strong>{{ p.obras_protegidas }}</strong> obras · Monitorea <strong>{{ p.obras_monitoreo }}</strong> ({{ p.frecuencia_monitoreo }})
                  </div>
                  <button class="btn-secundario" style="width: 100%; font-size: 12px;" (click)="editarPlan(p)">Editar plan</button>
                </div>
              </div>
            </div>

            <!-- SUBTAB 3: EQUIPO DE MODERACIÓN Y PERMISOS (US-13) -->
            <div *ngIf="tabAdmin === 'moderadores'">
              <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px;">
                <p style="font-size: 13px; color: var(--texto-secundario);">
                  Asigna qué módulos operativos puede ejecutar cada moderador de AegisArt.
                </p>
                <button class="btn-primario" (click)="abrirModalNuevoModerador()">+ Nuevo moderador</button>
              </div>

              <div style="display: flex; flex-direction: column; gap: 14px;">
                <div *ngFor="let mod of moderadoresLista" class="tarjeta-blanca">
                  <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px; margin-bottom: 12px;">
                    <div>
                      <strong style="font-size: 16px;">{{ mod.nombre_apellido }}</strong>
                      <div style="font-size: 12px; color: var(--texto-secundario);">
                        {{ mod.correo }} · DNI {{ mod.dni }} · Registrado {{ mod.fecha_registro }}
                      </div>
                    </div>
                    <label style="display: flex; align-items: center; gap: 8px; font-size: 13px; font-weight: 600; cursor: pointer;">
                      <input type="checkbox" [(ngModel)]="mod.activo">
                      Cuenta {{ mod.activo ? 'Activa' : 'Suspendida' }}
                    </label>
                  </div>

                  <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-bottom: 14px; font-size: 12px;">
                    <label style="padding: 10px; background: var(--bg-soft); border: 1px solid var(--borde-gris); border-radius: 10px; display: flex; align-items: center; gap: 7px; cursor: pointer;">
                      <input type="checkbox" [(ngModel)]="mod.permisos.puede_revisar_sospechosas">
                      Revisar obras detectadas
                    </label>
                    <label style="padding: 10px; background: var(--bg-soft); border: 1px solid var(--borde-gris); border-radius: 10px; display: flex; align-items: center; gap: 7px; cursor: pointer;">
                      <input type="checkbox" [(ngModel)]="mod.permisos.puede_gestionar_reportes">
                      Resolver reclamos de plagio
                    </label>
                    <label style="padding: 10px; background: var(--bg-soft); border: 1px solid var(--borde-gris); border-radius: 10px; display: flex; align-items: center; gap: 7px; cursor: pointer;">
                      <input type="checkbox" [(ngModel)]="mod.permisos.puede_resolver_apelaciones">
                      Resolver apelaciones
                    </label>
                    <label style="padding: 10px; background: var(--bg-soft); border: 1px solid var(--borde-gris); border-radius: 10px; display: flex; align-items: center; gap: 7px; cursor: pointer;">
                      <input type="checkbox" [(ngModel)]="mod.permisos.puede_ver_metricas_ia">
                      Ver métricas del motor IA
                    </label>
                  </div>

                  <button class="btn-primario" style="padding: 8px 16px; font-size: 12px;" (click)="guardarPermisosModerador(mod)">
                    Guardar permisos
                  </button>
                </div>
              </div>
            </div>
          </div>

        </main>

        <footer class="pie-vista">
          <span>© 2026 AegisArt · Protección Preventiva y Certificación Digital</span>
          <span>Blockchain EVM · Blindaje DCT/DWT · CLIP ViT-B/32</span>
        </footer>
      </div>
    </div>

    <!-- ================= MODALES REUTILIZABLES ================= -->

    <!-- Modal 1: Reportar plagio / Reclamar autoría (US-14) -->
    <div *ngIf="obraAReportar" class="modal-fondo" (click)="obraAReportar = null">
      <div class="modal-caja" (click)="$event.stopPropagation()">
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px;">
          <h2 style="font-size: 18px; font-weight: 800;">Reclamar autoría previa</h2>
          <button class="btn-secundario" style="padding: 6px 12px;" (click)="obraAReportar = null">✕</button>
        </div>
        <p style="font-size: 13px; color: var(--texto-secundario); margin-bottom: 14px;">
          Reportando: <strong>{{ obraAReportar.titulo }}</strong> ({{ obraAReportar.codigo_obra }}) · Publicada por {{ obraAReportar.autor }}
        </p>

        <div class="grupo-campo">
          <label>Motivo del reporte</label>
          <select class="select-aegis" [(ngModel)]="formReportePlagio.motivo">
            <option value="Uso no autorizado de mi obra previa">Uso no autorizado de mi obra previa</option>
            <option value="Copia directa con recortes o filtros">Copia directa con recortes o filtros</option>
            <option value="Suplantación de identidad artística">Suplantación de identidad artística</option>
          </select>
        </div>
        <div class="grupo-campo">
          <label>Descripción de tu evidencia (mínimo 15 caracteres)</label>
          <textarea class="textarea-aegis" rows="3" [(ngModel)]="formReportePlagio.descripcion" placeholder="Explica cuándo creaste el archivo original, bocetos o dónde se publicó previamente..."></textarea>
        </div>
        <div class="grupo-campo">
          <label>URL de respaldo externo (opcional)</label>
          <input type="text" class="input-aegis" [(ngModel)]="formReportePlagio.url_evidencia" placeholder="https://behance.net/mi-proceso-original">
        </div>
        <div class="grupo-campo">
          <label>Archivo original o boceto de prueba (opcional, recomienda PNG/JPG)</label>
          <input type="file" class="input-aegis" accept=".png,.jpg,.jpeg,.webp" (change)="alSeleccionarArchivoPruebaReporte($event)">
        </div>

        <div *ngIf="errorReportePlagio" style="color: var(--rojo-error); font-size: 12px; margin-bottom: 10px;">
          {{ errorReportePlagio }}
        </div>
        <div style="display: flex; justify-content: flex-end; gap: 10px;">
          <button class="btn-secundario" (click)="obraAReportar = null">Cancelar</button>
          <button class="btn-primario" [disabled]="enviandoReportePlagio" (click)="enviarReportePlagio()">
            {{ enviandoReportePlagio ? 'Enviando...' : 'Enviar reclamo a moderación' }}
          </button>
        </div>
      </div>
    </div>

    <!-- Modal 2: Inspección lado a lado en Moderación -->
    <div *ngIf="obraSospechosaInspeccion" class="modal-fondo" (click)="obraSospechosaInspeccion = null">
      <div class="modal-caja" (click)="$event.stopPropagation()">
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px;">
          <h2 style="font-size: 18px; font-weight: 800;">Comparativa visual para moderación</h2>
          <button class="btn-secundario" style="padding: 6px 12px;" (click)="obraSospechosaInspeccion = null">✕</button>
        </div>
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-bottom: 14px;">
          <div style="padding: 10px; background: var(--bg-soft); border-radius: 10px;">
            <div style="font-size: 11px; font-weight: 700; margin-bottom: 6px;">Nueva publicación ({{ obraSospechosaInspeccion.autor }})</div>
            <img [src]="obraSospechosaInspeccion.url_imagen" alt="Sospechosa" style="width: 100%; max-height: 220px; object-fit: contain; border-radius: 8px;">
          </div>
          <div *ngIf="obraSospechosaInspeccion.obra_similar_referencia" style="padding: 10px; background: var(--bg-soft); border-radius: 10px;">
            <div style="font-size: 11px; font-weight: 700; margin-bottom: 6px; color: var(--morado-primario);">
              Obra previa similar ({{ obraSospechosaInspeccion.obra_similar_referencia.similitud }}%)
            </div>
            <img [src]="obraSospechosaInspeccion.obra_similar_referencia.url_imagen" alt="Referencia" style="width: 100%; max-height: 220px; object-fit: contain; border-radius: 8px;">
            <div style="font-size: 11px; color: var(--texto-secundario); margin-top: 6px;">
              "{{ obraSospechosaInspeccion.obra_similar_referencia.titulo }}" — {{ obraSospechosaInspeccion.obra_similar_referencia.autor }}
            </div>
          </div>
        </div>
        <p style="font-size: 12px; color: var(--texto-secundario);">{{ obraSospechosaInspeccion.motivo_sospecha }}</p>
      </div>
    </div>

    <!-- Modal 3: Crear / Editar Plan (US-06) -->
    <div *ngIf="mostrarModalPlan" class="modal-fondo" (click)="mostrarModalPlan = false">
      <div class="modal-caja" (click)="$event.stopPropagation()">
        <h2 style="font-size: 18px; font-weight: 800; margin-bottom: 14px;">
          {{ planEditandoId ? 'Editar plan de suscripción' : 'Crear nuevo plan' }}
        </h2>
        <div class="grupo-campo">
          <label>Nombre del plan</label>
          <input type="text" class="input-aegis" [(ngModel)]="formPlan.nombre" maxlength="40">
        </div>
        <div class="grupo-campo">
          <label>Descripción</label>
          <input type="text" class="input-aegis" [(ngModel)]="formPlan.descripcion" maxlength="200">
        </div>
        <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 10px;">
          <div class="grupo-campo">
            <label>Precio (S/)</label>
            <input type="number" class="input-aegis" [(ngModel)]="formPlan.precio" min="0" step="0.1">
          </div>
          <div class="grupo-campo">
            <label>Periodicidad</label>
            <select class="select-aegis" [(ngModel)]="formPlan.periodicidad">
              <option value="Semanal">Semanal</option>
              <option value="Mensual">Mensual</option>
              <option value="Anual">Anual</option>
            </select>
          </div>
          <div class="grupo-campo">
            <label>Estado</label>
            <select class="select-aegis" [(ngModel)]="formPlan.estado">
              <option value="Activo">Activo</option>
              <option value="Inactivo">Inactivo</option>
            </select>
          </div>
        </div>
        <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 10px;">
          <div class="grupo-campo">
            <label>Obras protegidas</label>
            <input type="number" class="input-aegis" [(ngModel)]="formPlan.obras_protegidas" min="1">
          </div>
          <div class="grupo-campo">
            <label>Obras en monitoreo</label>
            <input type="number" class="input-aegis" [(ngModel)]="formPlan.obras_monitoreo" min="1">
          </div>
          <div class="grupo-campo">
            <label>Frecuencia</label>
            <select class="select-aegis" [(ngModel)]="formPlan.frecuencia_monitoreo">
              <option value="Semanal">Semanal</option>
              <option value="Diaria">Diaria</option>
            </select>
          </div>
        </div>
        <div *ngIf="errorModalPlan" style="color: var(--rojo-error); font-size: 12px; margin-bottom: 10px;">
          {{ errorModalPlan }}
        </div>
        <div style="display: flex; justify-content: flex-end; gap: 10px;">
          <button class="btn-secundario" (click)="mostrarModalPlan = false">Cancelar</button>
          <button class="btn-primario" (click)="guardarPlan()">Guardar plan</button>
        </div>
      </div>
    </div>

    <!-- Modal 4: Nuevo Moderador (US-13) -->
    <div *ngIf="mostrarModalModerador" class="modal-fondo" (click)="mostrarModalModerador = false">
      <div class="modal-caja" (click)="$event.stopPropagation()">
        <h2 style="font-size: 18px; font-weight: 800; margin-bottom: 14px;">Registrar nueva cuenta de moderación</h2>
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 12px;">
          <div class="grupo-campo">
            <label>Nombre completo</label>
            <input type="text" class="input-aegis" [(ngModel)]="formNuevoMod.nombre_apellido" placeholder="Nombre y apellido">
          </div>
          <div class="grupo-campo">
            <label>DNI (8 dígitos)</label>
            <input type="text" class="input-aegis" [(ngModel)]="formNuevoMod.dni" maxlength="8" placeholder="70123456">
          </div>
          <div class="grupo-campo">
            <label>Correo corporativo</label>
            <input type="email" class="input-aegis" [(ngModel)]="formNuevoMod.correo" placeholder="nombre@aegisart.pe">
          </div>
          <div class="grupo-campo">
            <label>Celular</label>
            <input type="text" class="input-aegis" [(ngModel)]="formNuevoMod.celular" placeholder="+51 9XXXXXXXX">
          </div>
        </div>
        <div class="grupo-campo">
          <label>Contraseña inicial (mínimo 8 caracteres)</label>
          <input type="password" class="input-aegis" [(ngModel)]="formNuevoMod.contrasena" placeholder="••••••••">
        </div>
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 12px; font-size: 12px;">
          <label style="display: flex; align-items: center; gap: 6px;"><input type="checkbox" [(ngModel)]="formNuevoMod.permisos.puede_revisar_sospechosas"> Revisar obras detectadas</label>
          <label style="display: flex; align-items: center; gap: 6px;"><input type="checkbox" [(ngModel)]="formNuevoMod.permisos.puede_gestionar_reportes"> Resolver reclamos de plagio</label>
          <label style="display: flex; align-items: center; gap: 6px;"><input type="checkbox" [(ngModel)]="formNuevoMod.permisos.puede_resolver_apelaciones"> Resolver apelaciones</label>
          <label style="display: flex; align-items: center; gap: 6px;"><input type="checkbox" [(ngModel)]="formNuevoMod.permisos.puede_ver_metricas_ia"> Ver métricas del motor IA</label>
        </div>
        <div *ngIf="errorNuevoMod" style="color: var(--rojo-error); font-size: 12px; margin-bottom: 10px;">
          {{ errorNuevoMod }}
        </div>
        <div style="display: flex; justify-content: flex-end; gap: 10px;">
          <button class="btn-secundario" (click)="mostrarModalModerador = false">Cancelar</button>
          <button class="btn-primario" (click)="crearModeradorUI()">Crear moderador</button>
        </div>
      </div>
    </div>

    <!-- Modal 5: Cambiar Plan (Artista US-06) -->
    <div *ngIf="mostrarModalCambiarPlan" class="modal-fondo" (click)="mostrarModalCambiarPlan = false">
      <div class="modal-caja" (click)="$event.stopPropagation()">
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px;">
          <h2 style="font-size: 18px; font-weight: 800;">Selecciona tu plan</h2>
          <button class="btn-secundario" style="padding: 6px 12px;" (click)="mostrarModalCambiarPlan = false">✕</button>
        </div>
        <div *ngFor="let pl of planesDisponiblesModal"
             style="display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 14px; border: 1px solid var(--borde-gris); border-radius: 12px; margin-bottom: 10px;">
          <div>
            <strong>{{ pl.nombre }}</strong> · {{ pl.precio_formateado }} / {{ pl.periodicidad }}
            <div style="font-size: 12px; color: var(--texto-secundario);">
              {{ pl.obras_protegidas }} obras protegidas · {{ pl.obras_monitoreo }} en monitoreo ({{ pl.frecuencia_monitoreo }})
            </div>
          </div>
          <button class="btn-primario" style="padding: 8px 14px; font-size: 12px;"
                  [disabled]="perfil?.nombre_plan === pl.nombre"
                  (click)="confirmarCambioSuscripcion(pl.id)">
            {{ perfil?.nombre_plan === pl.nombre ? 'Actual' : 'Elegir' }}
          </button>
        </div>
      </div>
    </div>

    <!-- Modal 6: Actualizar Método de Pago -->
    <div *ngIf="mostrarModalPago" class="modal-fondo" (click)="mostrarModalPago = false">
      <div class="modal-caja" style="max-width: 460px;" (click)="$event.stopPropagation()">
        <h2 style="font-size: 18px; font-weight: 800; margin-bottom: 14px;">Actualizar método de pago</h2>
        <div class="grupo-campo">
          <label>Titular de la tarjeta</label>
          <input type="text" class="input-aegis" [(ngModel)]="formPago.titular">
        </div>
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 10px;">
          <div class="grupo-campo">
            <label>Últimos 4 dígitos</label>
            <input type="text" class="input-aegis" [(ngModel)]="formPago.ultimos_4" maxlength="4" placeholder="4821">
          </div>
          <div class="grupo-campo">
            <label>Vencimiento (MM/AA)</label>
            <input type="text" class="input-aegis" [(ngModel)]="formPago.vencimiento" maxlength="5" placeholder="10/28">
          </div>
        </div>
        <div *ngIf="errorPago" style="color: var(--rojo-error); font-size: 12px; margin-bottom: 10px;">{{ errorPago }}</div>
        <div style="display: flex; justify-content: flex-end; gap: 10px;">
          <button class="btn-secundario" (click)="mostrarModalPago = false">Cancelar</button>
          <button class="btn-primario" (click)="guardarMetodoPago()">Guardar tarjeta</button>
        </div>
      </div>
    </div>

    <!-- Modal 7: Vista previa correo recibido (US-18) -->
    <div *ngIf="correoSeleccionado" class="modal-fondo" (click)="correoSeleccionado = null">
      <div class="modal-caja" (click)="$event.stopPropagation()">
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px;">
          <h2 style="font-size: 17px; font-weight: 800;">{{ correoSeleccionado.asunto }}</h2>
          <button class="btn-secundario" style="padding: 6px 12px;" (click)="correoSeleccionado = null">✕</button>
        </div>
        <p style="font-size: 12px; color: var(--texto-secundario); margin-bottom: 14px;">
          Para: {{ correoSeleccionado.destinatario_correo }} · {{ correoSeleccionado.fecha_envio }} · {{ correoSeleccionado.estado_envio }}
        </p>
        <div style="padding: 16px; background: var(--bg-soft); border-radius: 12px; font-size: 13px; line-height: 1.6;">
          {{ correoSeleccionado.cuerpo_resumen }}
        </div>
      </div>
    </div>

    <!-- Toast de retroalimentación no bloqueante -->
    <div *ngIf="toastMensaje" class="toast-flotante" [ngClass]="toastTipo === 'error' ? 'toast-error' : 'toast-exito'">
      <span>{{ toastMensaje }}</span>
      <a (click)="toastMensaje = ''" style="cursor: pointer; font-weight: 800;">✕</a>
    </div>
  `
})
export class EspacioArtistaComponent implements OnInit, OnDestroy {
  vistaActual: VistaEspacio = 'inicio';
  temaActual: 'claro' | 'oscuro' = 'claro';
  perfil: any = null;
  resumenInicio: any = null;
  panelNotifAbierto = false;

  // Toast no bloqueante
  toastMensaje = '';
  toastTipo: 'exito' | 'error' = 'exito';
  private timerToast: any = null;

  // Subir Obra
  nivelesProteccion = [
    { id: 'Ligera', nombre: 'Ligera', desc: 'Huella digital SHA-256, marca invisible DCT/DWT y Blockchain' },
    { id: 'Equilibrada', nombre: 'Equilibrada (recomendada)', desc: 'Defensa adversarial anti-IA balanceada sin alterar el trazo' },
    { id: 'Maxima', nombre: 'Máxima', desc: 'Mayor resistencia frecuencial y vigilancia prioritaria' }
  ];
  formObra = { titulo: '', descripcion: '', nivel_proteccion: 'Equilibrada', es_inspirada: false, obra_inspirada_id: '' };
  archivoSeleccionado: File | null = null;
  previewUrlObra: string | null = null;
  errorSubida = '';
  catalogoInspiracion: any[] = [];
  pasosProceso = [
    'Verificando formato e integridad del archivo',
    'Aplicando protección adversarial anti-IA y marca invisible DCT/DWT',
    'Extrayendo huellas pHash y embeddings CLIP (512-d)',
    'Registrando certificado en Smart Contract Blockchain'
  ];
  pasoActual = 0;
  demoraExtendida = false;
  private timerDemora: any = null;
  resultadoSubida: any = null;

  // Mis Obras y Detalle
  obrasLista: any[] = [];
  buscarObraTxt = '';
  filtroEstadoObra = 'Todas';
  obraDetalle: any = null;

  // Monitoreo y Coincidencias
  estadoMonitoreo: any = null;
  modoMonitoreo: 'url' | 'archivo' = 'url';
  urlEscaneoTemporal = '';
  obraObjetivoEscaneo = '';
  archivoSospechosoMonitoreo: File | null = null;
  plataformaArchivoSospechoso = 'Instagram';
  escaneandoUrl = false;
  resultadoEscaneo: any = null;
  coincidenciasLista: any[] = [];
  filtroCoincidencia = 'Todas';
  filtroObraCoinc = '';
  ordenCoincidencia = 'similitud_desc';
  coincidenciaDetalle: any = null;

  // Explorar y reclamar autoría (US-14)
  tabExplorar: 'catalogo' | 'mis_reportes' = 'catalogo';
  buscarCatalogoTxt = '';
  catalogoExplorar: any[] = [];
  similaresCatalogo: any = null;
  misReportesPlagio: any[] = [];
  obraAReportar: any = null;
  formReportePlagio = { motivo: 'Uso no autorizado de mi obra previa', descripcion: '', url_evidencia: '' };
  archivoPruebaReporte: File | null = null;
  errorReportePlagio = '';
  enviandoReportePlagio = false;

  // Planes, Pagos y Dueño
  tabAdmin: 'metricas' | 'planes' | 'moderadores' = 'metricas';
  planesLista: any[] = [];
  planesDisponiblesModal: any[] = [];
  filtroBuscarPlan = '';
  filtroEstadoPlan = 'Todos los estados';
  filtroPeriodPlan = 'Todas las periodicidades';
  mostrarModalPlan = false;
  planEditandoId: number | null = null;
  formPlan: any = {
    nombre: '', descripcion: '', precio: 0, moneda: 'PEN', periodicidad: 'Mensual',
    obras_protegidas: 50, obras_monitoreo: 25, frecuencia_monitoreo: 'Diaria', estado: 'Activo'
  };
  errorModalPlan = '';
  mostrarModalCambiarPlan = false;
  mostrarModalPago = false;
  formPago = { titular: '', ultimos_4: '', vencimiento: '' };
  errorPago = '';
  misPagos: any[] = [];

  // Moderación y Equipo (US-10, US-13, US-15)
  tabModeracion: 'sospechosas' | 'reportes' | 'apelaciones' = 'sospechosas';
  datosModeracion: any = null;
  metricasIa: any = null;
  metricasDueno: any = null;
  obraSospechosaInspeccion: any = null;
  moderadoresLista: any[] = [];
  mostrarModalModerador = false;
  formNuevoMod: any = {
    nombre_apellido: '', dni: '', correo: '', celular: '+51 ', contrasena: '', activo: true,
    permisos: {
      puede_revisar_sospechosas: true,
      puede_resolver_apelaciones: true,
      puede_ver_metricas_ia: false,
      puede_gestionar_reportes: true
    }
  };
  errorNuevoMod = '';

  // Ayuda (US-16)
  articulosAyuda: any[] = [];
  categoriasAyuda = ['Todas', 'Primeros pasos', 'Protección y Blockchain', 'Monitoreo y Plagio', 'Cuenta y Planes'];
  categoriaAyudaActiva = 'Todas';
  busquedaAyuda = '';
  articuloExpandidoId: string | null = 'que-es-aegisart';
  formConsultaAyuda = { asunto: '', mensaje: '' };
  errorConsultaAyuda = '';

  // Configuración y Correos (US-18 / US-19)
  formPerfil = { nombre_apellido: '', correo: '', especialidad: 'Artista digital', nueva_contrasena: '' };
  errorPerfil = '';
  correosRecibidos: any[] = [];
  correoSeleccionado: any = null;

  constructor(public api: ApiService, private router: Router) {}

  ngOnInit(): void {
    const token = localStorage.getItem('token_aegisart');
    if (!token) {
      this.router.navigate(['/']);
      return;
    }
    this.temaActual = this.api.obtenerTemaLocal();
    this.api.aplicarTema(this.temaActual);
    this.cargarPerfilYResumen();
    this.cargarObras();
    this.cargarCoincidencias();
  }

  ngOnDestroy(): void {
    if (this.timerDemora) clearTimeout(this.timerDemora);
    if (this.timerToast) clearTimeout(this.timerToast);
  }

  MathMax(a: number, b: number): number { return Math.max(a, b); }
  MathMin(a: number, b: number): number { return Math.min(a, b); }

  mostrarToast(mensaje: string, tipo: 'exito' | 'error' = 'exito'): void {
    this.toastMensaje = mensaje;
    this.toastTipo = tipo;
    if (this.timerToast) clearTimeout(this.timerToast);
    this.timerToast = setTimeout(() => {
      this.toastMensaje = '';
    }, 4500);
  }

  private manejarErrorAuth(err: any): void {
    if (err?.status === 401) {
      this.api.cerrarSesion();
      this.router.navigate(['/']);
    }
  }

  cargarPerfilYResumen(): void {
    this.api.obtenerPerfil().subscribe({
      next: (p) => {
        this.perfil = p;
        this.temaActual = this.api.aplicarTema(p.tema_preferido || 'claro');
        this.formPerfil = {
          nombre_apellido: p.nombre_apellido,
          correo: p.correo,
          especialidad: p.especialidad,
          nueva_contrasena: ''
        };
      },
      error: (err) => this.manejarErrorAuth(err)
    });
    this.api.obtenerResumenInicio().subscribe({
      next: (r) => this.resumenInicio = r,
      error: (err) => this.manejarErrorAuth(err)
    });
  }

  navegar(vista: VistaEspacio): void {
    this.vistaActual = vista;
    this.panelNotifAbierto = false;
    if (vista === 'inicio') this.cargarPerfilYResumen();
    if (vista === 'subir_obra') {
      this.errorSubida = '';
      this.api.listarCatalogoInspiracion().subscribe({ next: (cat) => this.catalogoInspiracion = cat });
    }
    if (vista === 'mis_obras' || vista === 'certificados') this.cargarObras();
    if (vista === 'monitoreo') {
      this.cargarObras();
      this.api.obtenerEstadoMonitoreo().subscribe({ next: (e) => this.estadoMonitoreo = e });
    }
    if (vista === 'coincidencias' || vista === 'reportes') {
      this.cargarObras();
      this.cargarCoincidencias();
    }
    if (vista === 'explorar_reclamar') {
      this.cargarCatalogoExplorar();
      this.cargarMisReportesPlagio();
    }
    if (vista === 'suscripciones') {
      this.api.listarMisPagos().subscribe({ next: (pgs) => this.misPagos = pgs });
    }
    if (vista === 'ayuda') this.cargarAyuda();
    if (vista === 'configuracion') {
      this.cargarPerfilYResumen();
      this.api.listarCorreosRecibidos().subscribe({ next: (m) => this.correosRecibidos = m });
    }
    if (vista === 'moderacion') this.cargarModeracion();
    if (vista === 'admin_planes') {
      this.cargarAdmin();
      this.cargarPlanes();
      if (this.tabAdmin === 'moderadores') this.cargarModeradores();
    }
  }

  etiquetaRolSidebar(): string {
    if (this.perfil?.rol === 'dueno') return 'Administración';
    if (this.perfil?.rol === 'moderador') return 'Moderación';
    return 'Plan ' + (this.perfil?.nombre_plan || 'Creador');
  }

  etiquetaRolHeader(): string {
    if (this.perfil?.rol === 'dueno') return 'Dueña de Producto';
    if (this.perfil?.rol === 'moderador') return 'Moderación';
    return 'Artista';
  }

  nombreVistaLegible(): string {
    const mapa: Record<VistaEspacio, string> = {
      inicio: 'Inicio',
      subir_obra: 'Subir obra',
      procesando: 'Protegiendo obra',
      subida_exito: 'Certificado generado',
      mis_obras: 'Mis obras',
      detalle_obra: 'Detalle técnico',
      certificados: 'Certificados',
      monitoreo: 'Monitoreo',
      coincidencias: 'Coincidencias',
      comparar: 'Comparativa técnica',
      explorar_reclamar: 'Explorar y reclamar autoría',
      reportes: 'Reportes PDF',
      suscripciones: 'Suscripción y pagos',
      ayuda: 'Centro de ayuda',
      configuracion: 'Configuración',
      moderacion: 'Moderación',
      admin_planes: 'Panel ejecutivo'
    };
    return mapa[this.vistaActual] || 'Espacio creativo';
  }

  porcentajeCuota(): number {
    const actual = this.perfil?.obras_protegidas_actuales || 0;
    const lim = this.perfil?.limite_obras_plan || 50;
    return Math.min(100, Math.round((actual / Math.max(lim, 1)) * 100));
  }

  claseBadgeEstadoObra(estado: string): string {
    if (estado === 'Protegida') return 'badge-protegida';
    if (estado === 'Monitoreando') return 'badge-monitoreo';
    if (estado === 'Rechazada') return 'badge-error';
    return 'badge-alerta';
  }

  // ============== TEMA CLARO / OSCURO ==============
  alternarTemaRapido(): void {
    const nuevo = this.temaActual === 'oscuro' ? 'claro' : 'oscuro';
    this.seleccionarTema(nuevo);
  }

  seleccionarTema(nuevo: 'claro' | 'oscuro'): void {
    this.temaActual = this.api.aplicarTema(nuevo);
    this.api.actualizarPreferenciaTema(nuevo).subscribe({
      next: () => this.mostrarToast(`Apariencia cambiada a modo ${nuevo}.`),
      error: () => {}
    });
  }

  // ============== NOTIFICACIONES ==============
  marcarTodasLeidas(): void {
    this.api.marcarTodasNotificacionesLeidas().subscribe({
      next: () => {
        if (this.resumenInicio) {
          this.resumenInicio.notificaciones_no_leidas = 0;
          (this.resumenInicio.notificaciones || []).forEach((n: any) => n.leida = true);
        }
      }
    });
  }

  abrirNotificacion(n: any): void {
    if (!n.leida) {
      this.api.marcarNotificacionLeida(n.id).subscribe({
        next: () => {
          n.leida = true;
          if (this.resumenInicio && this.resumenInicio.notificaciones_no_leidas > 0) {
            this.resumenInicio.notificaciones_no_leidas -= 1;
          }
        }
      });
    }
    this.panelNotifAbierto = false;
    if (n.tipo === 'inspiracion_correo') {
      this.navegar('configuracion');
    } else if (n.tipo === 'reporte_plagio' || n.tipo === 'sospechosa') {
      if (this.perfil?.rol === 'moderador' || this.perfil?.rol === 'dueno') {
        this.tabModeracion = n.tipo === 'reporte_plagio' ? 'reportes' : 'sospechosas';
        this.navegar('moderacion');
      } else {
        this.navegar('mis_obras');
      }
    } else {
      this.navegar('coincidencias');
    }
  }

  // ============== SUBIR OBRA ==============
  alSeleccionarArchivo(event: any): void {
    this.errorSubida = '';
    const file: File = event.target.files?.[0];
    if (!file) return;
    const ext = file.name.split('.').pop()?.toLowerCase() || '';
    if (!['png', 'jpg', 'jpeg', 'webp'].includes(ext)) {
      this.errorSubida = 'Formato no compatible. Usa únicamente PNG, JPG, JPEG o WEBP.';
      this.archivoSeleccionado = null;
      this.previewUrlObra = null;
      return;
    }
    if (file.size > 20 * 1024 * 1024) {
      this.errorSubida = 'El archivo excede el límite máximo permitido de 20 MB.';
      this.archivoSeleccionado = null;
      this.previewUrlObra = null;
      return;
    }
    this.archivoSeleccionado = file;
    if (!this.formObra.titulo) {
      this.formObra.titulo = file.name.replace(/\.[^/.]+$/, '').replace(/[_-]+/g, ' ');
    }
    const reader = new FileReader();
    reader.onload = () => this.previewUrlObra = reader.result as string;
    reader.readAsDataURL(file);
  }

  protegerYRegistrar(): void {
    if (!this.archivoSeleccionado) {
      this.errorSubida = 'Selecciona primero un archivo de imagen válido.';
      return;
    }
    if (!this.formObra.titulo || this.formObra.titulo.trim().length < 2) {
      this.errorSubida = 'Ingresa un título de al menos 2 caracteres para tu obra.';
      return;
    }

    this.errorSubida = '';
    this.vistaActual = 'procesando';
    this.pasoActual = 1;
    this.demoraExtendida = false;
    if (this.timerDemora) clearTimeout(this.timerDemora);
    this.timerDemora = setTimeout(() => {
      if (this.vistaActual === 'procesando' && !this.errorSubida) {
        this.demoraExtendida = true;
      }
    }, 2500);

    const fd = new FormData();
    fd.append('titulo', this.formObra.titulo.trim());
    fd.append('descripcion', this.formObra.descripcion || '');
    fd.append('nivel_proteccion', this.formObra.nivel_proteccion);
    if (this.formObra.es_inspirada && this.formObra.obra_inspirada_id) {
      fd.append('obra_inspirada_id', this.formObra.obra_inspirada_id);
    }
    fd.append('archivo', this.archivoSeleccionado);

    setTimeout(() => { if (!this.errorSubida) this.pasoActual = 2; }, 350);
    setTimeout(() => { if (!this.errorSubida) this.pasoActual = 3; }, 750);

    this.api.protegerYRegistrarObra(fd).subscribe({
      next: (resp) => {
        if (this.timerDemora) clearTimeout(this.timerDemora);
        this.pasoActual = 4;
        this.resultadoSubida = resp;
        this.archivoSeleccionado = null;
        this.previewUrlObra = null;
        this.formObra = { titulo: '', descripcion: '', nivel_proteccion: 'Equilibrada', es_inspirada: false, obra_inspirada_id: '' };
        this.cargarPerfilYResumen();
        this.cargarObras();
        this.vistaActual = 'subida_exito';
      },
      error: (err) => {
        if (this.timerDemora) clearTimeout(this.timerDemora);
        this.errorSubida = err.error?.detail || 'No pudimos completar el blindaje. Inténtalo nuevamente.';
      }
    });
  }

  // ============== MIS OBRAS Y DETALLE ==============
  cargarObras(): void {
    this.api.listarObras(this.buscarObraTxt, this.filtroEstadoObra).subscribe({
      next: (res) => this.obrasLista = res,
      error: (err) => this.manejarErrorAuth(err)
    });
  }

  verDetalleObra(obraId: number): void {
    this.api.obtenerDetalleObra(obraId).subscribe({
      next: (det) => {
        this.obraDetalle = det;
        this.vistaActual = 'detalle_obra';
      },
      error: (err) => this.mostrarToast(err.error?.detail || 'No se pudo cargar la obra.', 'error')
    });
  }

  // ============== MONITOREO Y COINCIDENCIAS ==============
  ejecutarEscaneoUrl(): void {
    if (!this.urlEscaneoTemporal || this.urlEscaneoTemporal.trim().length < 5) {
      this.mostrarToast('Ingresa una URL válida para analizar.', 'error');
      return;
    }
    this.escaneandoUrl = true;
    this.resultadoEscaneo = null;
    const obraId = this.obraObjetivoEscaneo ? Number(this.obraObjetivoEscaneo) : null;
    this.api.escanearUrlTemporal(this.urlEscaneoTemporal.trim(), obraId).subscribe({
      next: (res) => {
        this.escaneandoUrl = false;
        this.resultadoEscaneo = res;
        this.api.obtenerEstadoMonitoreo().subscribe({ next: (e) => this.estadoMonitoreo = e });
        this.cargarCoincidencias();
        this.cargarPerfilYResumen();
      },
      error: (err) => {
        this.escaneandoUrl = false;
        this.mostrarToast(err.error?.detail || 'No se pudo analizar la URL ingresada.', 'error');
      }
    });
  }

  alSeleccionarArchivoSospechoso(event: any): void {
    const f: File = event.target.files?.[0];
    this.archivoSospechosoMonitoreo = f || null;
  }

  ejecutarEscaneoArchivo(): void {
    if (!this.archivoSospechosoMonitoreo) return;
    this.escaneandoUrl = true;
    this.resultadoEscaneo = null;
    const fd = new FormData();
    fd.append('plataforma', this.plataformaArchivoSospechoso);
    if (this.obraObjetivoEscaneo) fd.append('obra_id', this.obraObjetivoEscaneo);
    fd.append('archivo', this.archivoSospechosoMonitoreo);

    this.api.escanearArchivoSospechoso(fd).subscribe({
      next: (res) => {
        this.escaneandoUrl = false;
        this.resultadoEscaneo = res;
        this.api.obtenerEstadoMonitoreo().subscribe({ next: (e) => this.estadoMonitoreo = e });
        this.cargarCoincidencias();
        this.cargarPerfilYResumen();
      },
      error: (err) => {
        this.escaneandoUrl = false;
        this.mostrarToast(err.error?.detail || 'No se pudo procesar la imagen seleccionada.', 'error');
      }
    });
  }

  cargarCoincidencias(): void {
    const obraId = this.filtroObraCoinc ? Number(this.filtroObraCoinc) : null;
    this.api.listarCoincidencias(this.filtroCoincidencia, obraId, this.ordenCoincidencia).subscribe({
      next: (res) => this.coincidenciasLista = res,
      error: (err) => this.manejarErrorAuth(err)
    });
  }

  abrirComparacion(coincidenciaId: number): void {
    this.api.obtenerDetalleCoincidencia(coincidenciaId).subscribe({
      next: (det) => {
        this.coincidenciaDetalle = det;
        this.vistaActual = 'comparar';
      },
      error: (err) => this.mostrarToast(err.error?.detail || 'No se pudo abrir la comparativa.', 'error')
    });
  }

  cambiarEstadoCoincidencia(id: number, estado: string): void {
    this.api.actualizarEstadoCoincidencia(id, estado).subscribe({
      next: (res) => {
        this.mostrarToast(res.mensaje);
        this.abrirComparacion(id);
        this.cargarCoincidencias();
      },
      error: (err) => this.mostrarToast(err.error?.detail || 'No se pudo actualizar el estado.', 'error')
    });
  }

  // ============== EXPLORAR Y RECLAMAR AUTORÍA (US-14) ==============
  cargarCatalogoExplorar(): void {
    this.api.explorarCatalogoPublico(this.buscarCatalogoTxt).subscribe({
      next: (res) => this.catalogoExplorar = res
    });
  }

  cargarMisReportesPlagio(): void {
    this.api.listarMisReportesPlagio().subscribe({
      next: (res) => this.misReportesPlagio = res
    });
  }

  buscarSimilaresPorArchivo(event: any): void {
    const f: File = event.target.files?.[0];
    if (!f) return;
    const fd = new FormData();
    fd.append('archivo', f);
    this.api.buscarSimilaresEnCatalogo(fd).subscribe({
      next: (res) => this.similaresCatalogo = res,
      error: (err) => this.mostrarToast(err.error?.detail || 'No se pudo analizar el archivo.', 'error')
    });
  }

  abrirModalReportePlagio(obra: any): void {
    this.obraAReportar = obra;
    this.errorReportePlagio = '';
    this.archivoPruebaReporte = null;
    this.formReportePlagio = { motivo: 'Uso no autorizado de mi obra previa', descripcion: '', url_evidencia: '' };
  }

  alSeleccionarArchivoPruebaReporte(event: any): void {
    this.archivoPruebaReporte = event.target.files?.[0] || null;
  }

  enviarReportePlagio(): void {
    this.errorReportePlagio = '';
    if (!this.formReportePlagio.descripcion || this.formReportePlagio.descripcion.trim().length < 15) {
      this.errorReportePlagio = 'Describe tu evidencia con al menos 15 caracteres.';
      return;
    }
    this.enviandoReportePlagio = true;
    const fd = new FormData();
    fd.append('motivo', this.formReportePlagio.motivo);
    fd.append('descripcion_evidencia', this.formReportePlagio.descripcion.trim());
    fd.append('url_evidencia_externa', this.formReportePlagio.url_evidencia || '');
    if (this.archivoPruebaReporte) fd.append('archivo_prueba', this.archivoPruebaReporte);

    this.api.reportarPlagioObra(this.obraAReportar.id, fd).subscribe({
      next: (res) => {
        this.enviandoReportePlagio = false;
        this.obraAReportar = null;
        this.mostrarToast(res.mensaje);
        this.cargarCatalogoExplorar();
        this.cargarMisReportesPlagio();
      },
      error: (err) => {
        this.enviandoReportePlagio = false;
        this.errorReportePlagio = err.error?.detail || 'No se pudo registrar el reporte.';
      }
    });
  }

  // ============== SUSCRIPCIONES Y PAGOS ==============
  abrirModalCambiarPlan(): void {
    this.api.listarPlanes('', 'Activo', 'Todas las periodicidades').subscribe({
      next: (res) => {
        this.planesDisponiblesModal = res;
        this.mostrarModalCambiarPlan = true;
      }
    });
  }

  confirmarCambioSuscripcion(planId: number): void {
    this.api.cambiarMiSuscripcion(planId).subscribe({
      next: (res) => {
        this.mostrarModalCambiarPlan = false;
        this.mostrarToast(res.mensaje);
        this.cargarPerfilYResumen();
        this.api.listarMisPagos().subscribe({ next: (pgs) => this.misPagos = pgs });
      },
      error: (err) => this.mostrarToast(err.error?.detail || 'No se pudo cambiar de plan.', 'error')
    });
  }

  abrirModalMetodoPago(): void {
    this.errorPago = '';
    this.formPago = { titular: this.perfil?.nombre_apellido || '', ultimos_4: '', vencimiento: '' };
    this.mostrarModalPago = true;
  }

  guardarMetodoPago(): void {
    this.errorPago = '';
    if (!this.formPago.titular || this.formPago.titular.trim().length < 3) {
      this.errorPago = 'Ingresa el nombre del titular.';
      return;
    }
    if (!/^\d{4}$/.test(this.formPago.ultimos_4.trim())) {
      this.errorPago = 'Ingresa los últimos 4 dígitos numéricos.';
      return;
    }
    if (!/^(0[1-9]|1[0-2])\/\d{2}$/.test(this.formPago.vencimiento.trim())) {
      this.errorPago = 'Usa el formato MM/AA (ejemplo: 10/28).';
      return;
    }
    this.api.actualizarMetodoPago(this.formPago).subscribe({
      next: (res) => {
        this.mostrarModalPago = false;
        this.mostrarToast(res.mensaje);
        this.cargarPerfilYResumen();
      },
      error: (err) => this.errorPago = err.error?.detail || 'No se pudo guardar el método de pago.'
    });
  }

  // ============== AYUDA ==============
  cargarAyuda(): void {
    this.api.listarArticulosAyuda(this.busquedaAyuda, this.categoriaAyudaActiva).subscribe({
      next: (res) => this.articulosAyuda = res.articulos || []
    });
  }

  enviarConsultaSoporte(): void {
    this.errorConsultaAyuda = '';
    if (!this.formConsultaAyuda.asunto || this.formConsultaAyuda.asunto.trim().length < 3) {
      this.errorConsultaAyuda = 'Ingresa un asunto de al menos 3 caracteres.';
      return;
    }
    if (!this.formConsultaAyuda.mensaje || this.formConsultaAyuda.mensaje.trim().length < 10) {
      this.errorConsultaAyuda = 'Describe tu duda con al menos 10 caracteres.';
      return;
    }
    this.api.enviarConsultaAyuda(this.formConsultaAyuda.asunto.trim(), this.formConsultaAyuda.mensaje.trim()).subscribe({
      next: (res) => {
        this.formConsultaAyuda = { asunto: '', mensaje: '' };
        this.mostrarToast(res.mensaje);
      },
      error: (err) => this.errorConsultaAyuda = err.error?.detail || 'No se pudo enviar la consulta.'
    });
  }

  // ============== CONFIGURACIÓN ==============
  guardarPerfil(): void {
    this.errorPerfil = '';
    if (this.formPerfil.nueva_contrasena && this.formPerfil.nueva_contrasena.trim().length < 8) {
      this.errorPerfil = 'La nueva contraseña debe tener al menos 8 caracteres.';
      return;
    }
    this.api.actualizarPerfil(this.formPerfil).subscribe({
      next: (res) => {
        this.formPerfil.nueva_contrasena = '';
        this.mostrarToast(res.mensaje);
        this.cargarPerfilYResumen();
      },
      error: (err) => this.errorPerfil = err.error?.detail || 'No se pudo actualizar el perfil.'
    });
  }

  // ============== MODERACIÓN ==============
  cargarModeracion(): void {
    this.api.obtenerCasosModeracion().subscribe({
      next: (res) => {
        res.reportes_plagio = (res.reportes_plagio || []).map((r: any) => ({
          ...r,
          clasificacionInput: r.clasificacion_caso || 'Uso no autorizado de arte previo',
          comentarioInput: r.comentarios_moderador || ''
        }));
        this.datosModeracion = res;
        if (this.permisoMod('puede_ver_metricas_ia')) {
          this.api.obtenerMetricasIa().subscribe({
            next: (m) => this.metricasIa = m,
            error: () => this.metricasIa = null
          });
        }
      },
      error: (err) => this.manejarErrorAuth(err)
    });
  }

  permisoMod(clave: string): boolean {
    if (this.perfil?.rol === 'dueno') return true;
    return Boolean(this.datosModeracion?.permisos?.[clave]);
  }

  decidirObraSospechosa(id: number, decision: string, comentarios: string): void {
    this.api.revisarObraSospechosa(id, decision, comentarios || '').subscribe({
      next: (res) => {
        this.mostrarToast(res.mensaje);
        this.cargarModeracion();
      },
      error: (err) => this.mostrarToast(err.error?.detail || 'No cuentas con permiso para esta acción.', 'error')
    });
  }

  resolverReportePlagioUI(rp: any, decision: 'Aprobado' | 'Rechazado'): void {
    const coment = (rp.comentarioInput || '').trim();
    if (coment.length < 10) {
      this.mostrarToast('Ingresa una justificación técnica de al menos 10 caracteres.', 'error');
      return;
    }
    this.api.resolverReportePlagio(rp.id, decision, rp.clasificacionInput || 'Uso no autorizado de arte previo', coment).subscribe({
      next: (res) => {
        this.mostrarToast(res.mensaje);
        this.cargarModeracion();
      },
      error: (err) => this.mostrarToast(err.error?.detail || 'No se pudo resolver el reclamo.', 'error')
    });
  }

  decidirApelacion(casoId: number, decision: string, comentarios: string): void {
    this.api.resolverCasoModerador(casoId, decision, comentarios || '').subscribe({
      next: (res) => {
        this.mostrarToast(res.mensaje);
        this.cargarModeracion();
      },
      error: (err) => this.mostrarToast(err.error?.detail || 'No se pudo resolver la apelación.', 'error')
    });
  }

  // ============== PANEL EJECUTIVO DUEÑO Y GRÁFICOS SVG ==============
  cargarAdmin(): void {
    this.api.obtenerMetricasDueno().subscribe({
      next: (res) => this.metricasDueno = res,
      error: (err) => this.manejarErrorAuth(err)
    });
  }

  barrasCrecimientoSvg(): any[] {
    const lista = this.metricasDueno?.crecimiento_mensual || [];
    if (!lista.length) return [];
    const maxVal = Math.max(1, ...lista.map((d: any) => Math.max(d.artistas || 0, d.obras || 0)));
    const anchoDisp = 400 / Math.max(lista.length, 1);
    return lista.map((d: any, i: number) => {
      const cx = 60 + i * anchoDisp + anchoDisp * 0.45;
      const hArt = Math.max(4, Math.round(((d.artistas || 0) / maxVal) * 130));
      const hObra = Math.max(4, Math.round(((d.obras || 0) / maxVal) * 130));
      return {
        mes: d.mes,
        artistas: d.artistas || 0,
        obras: d.obras || 0,
        xCentro: cx,
        xArt: cx - 30,
        yArt: 175 - hArt,
        hArt,
        xObra: cx + 4,
        yObra: 175 - hObra,
        hObra
      };
    });
  }

  segmentosDonutEstados(): any[] {
    const dist = this.metricasDueno?.distribucion_estados_obras || [];
    const total = dist.reduce((acc: number, x: any) => acc + (x.cantidad || 0), 0);
    const circ = 2 * Math.PI * 52;
    const colores: Record<string, string> = {
      'Protegida': '#129c68',
      'Monitoreando': '#2d68d8',
      'Coincidencia encontrada': '#c87a19',
      'En revisión': '#7b4dff',
      'Rechazada': '#d93848'
    };
    let acumulado = 0;
    return dist.map((item: any) => {
      const cant = item.cantidad || 0;
      const frac = total > 0 ? cant / total : 0;
      const len = frac * circ;
      const seg = {
        estado: item.estado,
        cantidad: cant,
        porcentaje: Math.round(frac * 100),
        color: colores[item.estado] || '#7b4dff',
        dashArray: `${len} ${circ}`,
        dashOffset: -acumulado
      };
      acumulado += len;
      return seg;
    });
  }

  anchoBarraPlan(valor: number): number {
    if (!valor || valor <= 0) return 0;
    const lista = this.metricasDueno?.distribucion_planes || [];
    const max = Math.max(1, ...lista.map((x: any) => x.artistas || 0));
    return Math.max(8, Math.round((valor / max) * 100));
  }

  anchoBarraSeguridad(valor: number): number {
    if (!valor || valor <= 0) return 0;
    const lista = this.metricasDueno?.actividad_seguridad || [];
    const max = Math.max(1, ...lista.map((x: any) => x.valor || 0));
    return Math.max(8, Math.round((valor / max) * 100));
  }

  // CRUD Planes
  cargarPlanes(): void {
    this.api.listarPlanes(this.filtroBuscarPlan, this.filtroEstadoPlan, this.filtroPeriodPlan).subscribe({
      next: (res) => this.planesLista = res
    });
  }

  abrirModalNuevoPlan(): void {
    this.planEditandoId = null;
    this.errorModalPlan = '';
    this.formPlan = {
      nombre: '', descripcion: '', precio: 29.9, moneda: 'PEN', periodicidad: 'Mensual',
      obras_protegidas: 50, obras_monitoreo: 25, frecuencia_monitoreo: 'Diaria', estado: 'Activo'
    };
    this.mostrarModalPlan = true;
  }

  editarPlan(p: any): void {
    this.planEditandoId = p.id;
    this.errorModalPlan = '';
    this.formPlan = { ...p };
    this.mostrarModalPlan = true;
  }

  guardarPlan(): void {
    this.errorModalPlan = '';
    if (!this.formPlan.nombre?.trim()) {
      this.errorModalPlan = 'El nombre del plan es obligatorio.';
      return;
    }
    if (Number(this.formPlan.obras_monitoreo) > Number(this.formPlan.obras_protegidas)) {
      this.errorModalPlan = 'Las obras en monitoreo no pueden superar el límite de obras protegidas.';
      return;
    }
    const req$ = this.planEditandoId
      ? this.api.actualizarPlan(this.planEditandoId, this.formPlan)
      : this.api.crearPlan(this.formPlan);
    req$.subscribe({
      next: (res) => {
        this.mostrarModalPlan = false;
        this.mostrarToast(res.mensaje);
        this.cargarPlanes();
        this.cargarAdmin();
      },
      error: (err) => this.errorModalPlan = err.error?.detail || 'No se pudo guardar el plan.'
    });
  }

  // Gestión de Moderadores y Permisos (US-13)
  cargarModeradores(): void {
    this.api.listarModeradores().subscribe({
      next: (res) => this.moderadoresLista = res
    });
  }

  abrirModalNuevoModerador(): void {
    this.errorNuevoMod = '';
    this.formNuevoMod = {
      nombre_apellido: '', dni: '', correo: '', celular: '+51 9', contrasena: '', activo: true,
      permisos: {
        puede_revisar_sospechosas: true,
        puede_resolver_apelaciones: true,
        puede_ver_metricas_ia: false,
        puede_gestionar_reportes: true
      }
    };
    this.mostrarModalModerador = true;
  }

  crearModeradorUI(): void {
    this.errorNuevoMod = '';
    this.api.crearModerador(this.formNuevoMod).subscribe({
      next: (res) => {
        this.mostrarModalModerador = false;
        this.mostrarToast(res.mensaje);
        this.cargarModeradores();
        this.cargarAdmin();
      },
      error: (err) => this.errorNuevoMod = err.error?.detail || 'Verifica los datos ingresados para el moderador.'
    });
  }

  guardarPermisosModerador(mod: any): void {
    const tieneAlguno = Object.values(mod.permisos || {}).some(Boolean);
    if (mod.activo && !tieneAlguno) {
      this.mostrarToast('Un moderador activo debe tener al menos un permiso habilitado o suspender su cuenta.', 'error');
      return;
    }
    this.api.actualizarPermisosModerador(mod.id, mod.activo, mod.permisos).subscribe({
      next: (res) => {
        this.mostrarToast(res.mensaje);
        this.cargarModeradores();
        this.cargarAdmin();
      },
      error: (err) => this.mostrarToast(err.error?.detail || 'No se pudieron guardar los permisos.', 'error')
    });
  }

  cerrarSesion(): void {
    this.api.cerrarSesion();
    this.router.navigate(['/']);
  }
}
