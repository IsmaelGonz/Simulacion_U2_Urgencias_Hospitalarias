/**
 * Vista 3D ISOMÉTRICA (axonométrica) de la Sala de Urgencias.
 * Se observa todo desde arriba con volumen: entrada/ambulancia, triaje,
 * pasillo de desborde y cubículos de observación con camillas.
 *
 * Proyección isométrica propia (sin dependencias), orden de pintado por
 * profundidad, arrastre para girar 360° y rueda para zoom.
 *
 * Pasillo con COLA CON PRIORIDAD: un carril por nivel de gravedad (ESI 1
 * arriba, junto a las camillas). Dentro de cada carril se respeta el orden
 * de llegada; al liberarse una camilla sale el primero del carril más grave.
 *
 * Responsable: INTEGRANTE 5 (vista).
 */

const COLORES_GRAV = { 0: PALETA.sinTriaje, ...PALETA.esi };

// Tema "guardia nocturna": maqueta iluminada sobre un piso oscuro.
// Cambia aquí los colores de la escena; los de la interfaz están en estilos.css.
const T = {
  fondo: "#1a2026", base: "#262f37", muro: "#35414b",
  pisos: { entrada: "#232c35", espera: "#222d33", triaje: "#1e3532", pasillo: "#2a2e33", pasilloOcupado: "#3a3125", atencion: "#1f2f35", alta: "#232b38" },
  aristas: "rgba(0,0,0,0.30)", aristasPiso: "rgba(255,255,255,0.05)",
  rueda: "#3e4a52", pata: "#64757e", bastidor: "#7b8d95", colchon: "#dde6ea", almohada: "#f2f7f9",
  cabecera: "#5f717a", monitor: "#0e1317", suero: "#9fd3f0", libre: "#4fd18b",
  mostrador: "#35514f", cubierta: "#55716e", banca: "#3a4f59", escritorio: "#36524e",
  piel: "#d9ad86", bata: "#e4ebee", franja: "#5cc2b4",
  etiquetaFondo: "rgba(23,28,33,0.92)", etiquetaBorde: "rgba(92,194,180,0.35)",
  texto: "#e3e9ed", tenue: "#93a2ae", acento: "#5cc2b4", espera: "#e8b35a",
  fuente: '600 12px "Fira Sans", system-ui, sans-serif',
};

// Carriles del pasillo (coordenadas del plano 3D)
const PASILLO = { x: 0.6, ancho: 3.8, frente: 2.15, paso: 0.82 };
const carrilZ = (g) => -6.0 + (g - 1) * 2.35;

class EscenaUrgencias3D {
  constructor(canvas) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.yaw = -0.30;
    this.zoom = 1;
    this.cx = canvas.width / 2;
    this.cy = canvas.height * 0.44;
    this.k = 30;
    this.arrastrando = false;
    this.ultimoX = 0;
    this.ultimoY = 0;
    this.animTiempo = 0;
    this.ultimoFrame = 0;

    this.snapshot = {
      tiempo_horas: 0, dia: 1, dia_semana: 0, hora_dia: 12, es_pico: false,
      tasa_lambda: 6.0, tipo_evento: "ESPERANDO", paciente_id: 0, gravedad: 3,
      triaje_ocupados: 0, cola_triaje: 0, camillas_ocupadas: 0, num_camillas: 12,
      pasillo_total: 0, pasillo_por_gravedad: [0, 0, 0, 0, 0],
      camillas_estado: new Array(12).fill(0), riesgo_clinico_nivel: "BAJO",
    };

    this._vincularControles();
    this._loop();
  }

  resetCamara() {
    this.yaw = -0.30;
    this.zoom = 1;
  }

  _vincularControles() {
    this.canvas.addEventListener("mousedown", (e) => {
      this.arrastrando = true;
      this.ultimoX = e.clientX;
      this.ultimoY = e.clientY;
    });
    window.addEventListener("mouseup", () => { this.arrastrando = false; });
    window.addEventListener("mousemove", (e) => {
      if (!this.arrastrando) return;
      const dx = e.clientX - this.ultimoX;
      this.ultimoX = e.clientX;
      this.ultimoY = e.clientY;
      this.yaw += dx * 0.008;
    });
    this.canvas.addEventListener("wheel", (e) => {
      e.preventDefault();
      this.zoom = Math.max(0.65, Math.min(1.9, this.zoom + e.deltaY * -0.0009));
    }, { passive: false });

    let tx = 0;
    this.canvas.addEventListener("touchstart", (e) => {
      if (e.touches.length === 1) tx = e.touches[0].clientX;
    }, { passive: true });
    this.canvas.addEventListener("touchmove", (e) => {
      if (e.touches.length === 1) {
        const dx = e.touches[0].clientX - tx;
        tx = e.touches[0].clientX;
        this.yaw += dx * 0.008;
        if (e.cancelable) e.preventDefault();
      }
    }, { passive: false });
  }

  // ---------- proyección isométrica ----------
  _proyectar(x, y, z) {
    const c = Math.cos(this.yaw), s = Math.sin(this.yaw);
    const rx = x * c - z * s;
    const rz = x * s + z * c;
    const k = this.k * this.zoom;
    return {
      sx: this.cx + rx * k,
      sy: this.cy + rz * 0.5 * k - y * k * 0.92,
      prof: rz,
    };
  }

  _ajustarColor(hex, factor) {
    const num = parseInt(hex.replace("#", ""), 16);
    const r = Math.min(255, Math.max(0, Math.round(((num >> 16) & 255) * factor)));
    const g = Math.min(255, Math.max(0, Math.round(((num >> 8) & 255) * factor)));
    const b = Math.min(255, Math.max(0, Math.round((num & 255) * factor)));
    return `rgb(${r},${g},${b})`;
  }

  _caja(caras, cx, cy, cz, w, h, d, color, opts = {}) {
    const alpha = opts.alpha == null ? 1 : opts.alpha;
    const override = opts.prof;
    const hw = w / 2, hh = h / 2, hd = d / 2;
    const verts = [
      [cx - hw, cy - hh, cz - hd], [cx + hw, cy - hh, cz - hd],
      [cx + hw, cy + hh, cz - hd], [cx - hw, cy + hh, cz - hd],
      [cx - hw, cy - hh, cz + hd], [cx + hw, cy - hh, cz + hd],
      [cx + hw, cy + hh, cz + hd], [cx - hw, cy + hh, cz + hd],
    ];
    const defs = [
      { idx: [3, 2, 6, 7], luz: 1.12 }, // tapa
      { idx: [4, 5, 6, 7], luz: 0.94 }, // frente
      { idx: [0, 1, 2, 3], luz: 0.74 }, // atrás
      { idx: [1, 5, 6, 2], luz: 0.86 }, // derecha
      { idx: [0, 4, 7, 3], luz: 0.80 }, // izquierda
    ];
    const pv = verts.map((v) => this._proyectar(v[0], v[1], v[2]));
    for (const def of defs) {
      const pts = def.idx.map((i) => pv[i]);
      const prof = override != null
        ? override
        : (pts[0].prof + pts[1].prof + pts[2].prof + pts[3].prof) * 0.25;
      caras.push({
        pts, prof, alpha,
        fill: this._ajustarColor(color, def.luz),
        borde: opts.borde || T.aristas,
      });
    }
  }

  _placa(caras, cx, cz, w, d, color, prof, alpha = 1) {
    const pts = [
      this._proyectar(cx - w / 2, 0.02, cz - d / 2),
      this._proyectar(cx + w / 2, 0.02, cz - d / 2),
      this._proyectar(cx + w / 2, 0.02, cz + d / 2),
      this._proyectar(cx - w / 2, 0.02, cz + d / 2),
    ];
    caras.push({ pts, prof, alpha, fill: color, borde: T.aristasPiso });
  }

  _etiqueta(x, y, z, texto, color = T.acento, bg = T.etiquetaFondo) {
    const p = this._proyectar(x, y, z);
    const ctx = this.ctx;
    ctx.save();
    ctx.font = T.fuente;
    const w = ctx.measureText(texto).width + 16;
    ctx.fillStyle = bg;
    ctx.strokeStyle = T.etiquetaBorde;
    ctx.lineWidth = 1;
    if (ctx.roundRect) { ctx.beginPath(); ctx.roundRect(p.sx - w / 2, p.sy - 11, w, 21, 7); }
    else { ctx.beginPath(); ctx.rect(p.sx - w / 2, p.sy - 11, w, 21); }
    ctx.fill(); ctx.stroke();
    ctx.fillStyle = color;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(texto, p.sx, p.sy);
    ctx.restore();
  }

  // ---------- objetos ----------
  _camilla(caras, cx, cz, w, L, grav, pulso) {
    const ocupada = grav > 0;
    const cg = COLORES_GRAV[grav] || COLORES_GRAV[0];
    const fw = w * 0.92;
    // ruedas
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) {
      this._caja(caras, cx + sx * fw * 0.38, 0.09, cz + sz * L * 0.32, 0.14, 0.14, 0.14, T.rueda);
    }
    // patas
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) {
      this._caja(caras, cx + sx * fw * 0.38, 0.24, cz + sz * L * 0.32, 0.07, 0.24, 0.07, T.pata);
    }
    // bastidor
    this._caja(caras, cx, 0.42, cz, fw, 0.12, L, T.bastidor);
    // colchón
    this._caja(caras, cx, 0.53, cz, fw * 0.9, 0.16, L * 0.94, T.colchon);
    // cabecera/piecero
    this._caja(caras, cx, 0.78, cz - L / 2 + 0.05, fw, 0.42, 0.1, T.cabecera);
    this._caja(caras, cx, 0.66, cz + L / 2 - 0.05, fw, 0.24, 0.1, T.cabecera);
    // almohada
    this._caja(caras, cx, 0.63, cz - L * 0.34, fw * 0.6, 0.1, L * 0.2, T.almohada);
    if (ocupada) {
      // manta + paciente
      this._caja(caras, cx, 0.66, cz + L * 0.06, fw * 0.8, 0.18, L * 0.5, cg);
      this._caja(caras, cx, 0.71, cz - L * 0.18, fw * 0.5, 0.22, L * 0.24, cg);
      this._caja(caras, cx, 0.79, cz - L * 0.3, 0.3, 0.22, 0.3, T.piel);
      // monitor sobre portasueros
      const brillo = pulso > 0.5 ? 1.15 : 0.95;
      this._caja(caras, cx + fw * 0.5 + 0.2, 1.55, cz - L * 0.3, 0.05, 1.5, 0.05, T.pata);
      this._caja(caras, cx + fw * 0.5 + 0.2, 1.95, cz - L * 0.3, 0.4, 0.32, 0.14, T.monitor);
      this._caja(caras, cx + fw * 0.5 + 0.2, 1.95, cz - L * 0.3 - 0.08, 0.28, 0.2, 0.02,
        cg, { borde: "rgba(0,0,0,0.2)" });
      // bolsa IV
      this._caja(caras, cx - fw * 0.5 - 0.2, 1.7, cz + L * 0.2, 0.14, 0.3, 0.1, T.suero);
    } else {
      this._caja(caras, cx, 0.9, cz - L / 2 + 0.05, 0.26, 0.14, 0.06, T.libre);
    }
  }

  _persona(caras, cx, cz, grav, y0 = 0.0) {
    const cg = COLORES_GRAV[grav] || COLORES_GRAV[0];
    this._caja(caras, cx, y0 + 0.35, cz, 0.44, 0.7, 0.5, cg);
    this._caja(caras, cx, y0 + 0.86, cz, 0.28, 0.3, 0.28, T.piel);
  }

  _staff(caras, cx, cz, y0 = 0.0) {
    this._caja(caras, cx, y0 + 0.35, cz, 0.44, 0.7, 0.5, T.bata);
    this._caja(caras, cx, y0 + 0.86, cz, 0.28, 0.3, 0.28, T.piel);
    this._caja(caras, cx, y0 + 0.62, cz, 0.12, 0.12, 0.52, T.franja);
  }

  // Plano 3D y posiciones de cada paciente (mismo ID durante todo el recorrido).
  _puesto(i, n) { return [-5.5 + (i % 2) * 2.4, -5.7 + Math.floor(i / 2) * Math.min(2.7, 10 / Math.ceil(n / 2))]; }
  _cama(i, n) {
    const cols = Math.ceil(Math.sqrt(n * 1.1));
    const rows = Math.ceil(n / cols);
    return [4.3 + (i % cols + .5) * 11.5 / cols, -6.6 + (Math.floor(i / cols) + .5) * 10.8 / rows];
  }
  _destino(p, snap) {
    if (p.estado === 'entrada') return [-15, 4.6];
    if (p.estado === 'recepcion') return [-11.9, 2.8];
    if (p.estado === 'cola') return [-10.7 + (p.orden % 3) * .8, -4.8 + Math.floor(p.orden / 3) * .95];
    if (p.estado === 'triaje') return this._puesto(p.puesto, snap.puestos);
    if (p.estado === 'evaluado') return [-2.2, 3.7];
    if (p.estado === 'pasillo') {
      if (snap.prioridad && p.gravedad) return [PASILLO.frente - p.orden * PASILLO.paso, carrilZ(p.gravedad)];
      return [-.8 + (p.orden % 3) * 1.25, -5.6 + Math.floor(p.orden / 3) * 1.15];
    }
    if (p.estado === 'camilla') return this._cama(p.puesto, snap.num_camillas);
    return [14.8, 6.1];
  }
  actualizarSnapshot(snap, instantaneo = false) {
    this.snapshot = snap;
    this.movimientos ||= new Map();
    const ids = new Set();
    for (const p of snap.personas || []) {
      ids.add(p.id);
      const [x,z] = this._destino(p,snap);
      const prev = this.movimientos.get(p.id);
      this.movimientos.set(p.id, {x: instantaneo ? x : prev?.x ?? -15, z: instantaneo ? z : prev?.z ?? 4.6, tx:x,tz:z, p});
    }
    for (const id of this.movimientos.keys()) if (!ids.has(id)) this.movimientos.delete(id);
  }
  _renderizar() {
    const ctx=this.ctx, W=this.canvas.width, H=this.canvas.height, snap=this.snapshot;
    this.cx=W/2; this.cy=H*.52; this.k=Math.min(W/39,H/23);
    ctx.fillStyle=T.fondo; ctx.fillRect(0,0,W,H);
    const caras=[];
    this._caja(caras,0,-.24,0,34,.48,16,T.base,{prof:-1e7});
    const P=T.pisos, zonas=[[-14,0,5,15,P.entrada],[-10.5,0,4,15,P.espera],[-4.9,0,6.6,15,P.triaje],[.6,0,4,15,snap.pasillo_total?P.pasilloOcupado:P.pasillo],[10.1,-1.5,12.5,12,P.atencion],[10.1,6,12.5,2.6,P.alta]];
    for(const [x,z,w,d,c] of zonas) this._placa(caras,x,z,w,d,c,-9e6);
    if(snap.prioridad){
      for(let g=1;g<=5;g++){
        this._placa(caras,PASILLO.x,carrilZ(g),PASILLO.ancho,2.0,COLORES_GRAV[g],-8.9e6,(snap.pasillo_por_gravedad||[])[g-1]?.30:.10);
        // flecha de salida del carril hacia las camillas
        this._placa(caras,PASILLO.x+PASILLO.ancho/2+.25,carrilZ(g),.35,.5,COLORES_GRAV[g],-8.8e6,.55);
      }
    }
    this._caja(caras,0,.55,-7.8,34,1.1,.18,T.muro);
    this._caja(caras,-16.8,.4,0,.18,.8,15.6,T.muro);
    // Mostrador de recepción y personal fijo.
    this._caja(caras,-11.2,.55,4.8,2.0,1.1,.8,T.mostrador);
    this._caja(caras,-11.2,1.15,4.8,2.15,.12,.95,T.cubierta);
    this._staff(caras,-11.2,5.65);
    // Bancas de espera de triaje.
    for(let j=0;j<3;j++){this._caja(caras,-12.2,.42,-5+j*2, .5,.16,1.6,T.banca);this._caja(caras,-12.45,.75,-5+j*2,.13,.6,1.6,T.banca);}
    for(let i=0;i<(snap.puestos||2);i++){
      const [x,z]=this._puesto(i,snap.puestos||2);
      this._caja(caras,x+.65,.46,z, .7,.9,1.2,T.escritorio);
      this._caja(caras,x+.65,.98,z,.48,.3,.07,T.monitor);
      this._staff(caras,x+.6,z+.85);
    }
    const B=snap.num_camillas||12, cols=Math.ceil(Math.sqrt(B*1.1)), rows=Math.ceil(B/cols);
    const bw=Math.min(1.12,11.5/cols*.64), bl=Math.min(2.0,10.8/rows*.8);
    const ocupacion=new Map();
    const pulso=.5+.5*Math.sin(this.animTiempo*3);
    for(const m of (this.movimientos||new Map()).values()){
      const f=Math.min(1,(this.delta||.016)*14);
      m.x+=(m.tx-m.x)*f; m.z+=(m.tz-m.z)*f;
      const cerca=Math.hypot(m.tx-m.x,m.tz-m.z)<.18;
      if(m.p.estado==='camilla' && cerca) ocupacion.set(m.p.puesto,m.p);
      else this._persona(caras,m.x,m.z,m.p.gravedad||0);
    }
    for(let i=0;i<B;i++){
      const [x,z]=this._cama(i,B);const p=ocupacion.get(i);
      this._camilla(caras,x,z,bw,bl,p?.gravedad||0,pulso);
    }
    this._staff(caras,15.9,-6.5);
    caras.sort((a,b)=>a.prof-b.prof);
    for(const c of caras){ctx.globalAlpha=c.alpha;ctx.beginPath();ctx.moveTo(c.pts[0].sx,c.pts[0].sy);for(let i=1;i<c.pts.length;i++)ctx.lineTo(c.pts[i].sx,c.pts[i].sy);ctx.closePath();ctx.fillStyle=c.fill;ctx.fill();if(c.borde){ctx.strokeStyle=c.borde;ctx.lineWidth=.65;ctx.stroke();}}
    ctx.globalAlpha=1;
    this._etiqueta(-14.5,1.9,5.8,'1  Entrada',T.tenue);
    this._etiqueta(-10.9,1.9,3.7,'2  Recepción',T.texto);
    this._etiqueta(-10.5,1.9,-6.5,`Espera de triaje  ${snap.cola_triaje||0}`,T.texto);
    this._etiqueta(-4.8,2.1,-7.2,`3  Triaje  ${snap.triaje_ocupados||0}/${snap.puestos||2}`);
    this._etiqueta(.6,2.1,-7.2,`4  Pasillo  ${snap.pasillo_total||0}${snap.prioridad?'  por gravedad':'  en orden de llegada'}`,snap.pasillo_total?T.espera:T.texto);
    if(snap.prioridad){
      const pc=snap.pasillo_por_gravedad||[], tope=snap.por_carril||5;
      for(let g=1;g<=5;g++){
        const extra=(pc[g-1]||0)-tope;
        if(extra>0) this._etiqueta(PASILLO.frente-tope*PASILLO.paso-.1,1.1,carrilZ(g),`ESI ${g} +${extra}`,COLORES_GRAV[g]);
      }
    }
    this._etiqueta(10.3,2.7,-7.2,`5  Atención  ${snap.camillas_ocupadas||0}/${B}`,(snap.camillas_ocupadas||0)>=B?T.espera:T.acento);
    this._etiqueta(14.5,1.9,6.8,'6  Alta',T.tenue);
    // ID y fase del paciente activo: posición real de la figura.
    for(const m of (this.movimientos||new Map()).values()){
      if(m.p.id===snap.activo){this._etiqueta(m.x,1.65,m.z,`P${m.p.id+1}${m.p.fase?'  fase '+m.p.fase:''}`,T.texto);break;}
    }
  }

  _loop(timestamp) {
    const ahora = typeof timestamp === "number"
      ? timestamp
      : (typeof performance !== "undefined" ? performance.now() : Date.now());
    const bruto = this.ultimoFrame ? (ahora - this.ultimoFrame) / 1000 : 0.016;
    const dt = Math.max(0.0, Math.min(0.06, bruto));
    this.ultimoFrame = ahora;
    this.animTiempo += dt;
    this.delta = dt;
    this._renderizar();
    requestAnimationFrame((t) => this._loop(t));
  }
}

window.EscenaUrgencias3D = EscenaUrgencias3D;
