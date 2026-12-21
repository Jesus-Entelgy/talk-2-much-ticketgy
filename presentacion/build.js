// Genera ticketgy-flujo.pptx a partir de la documentación técnica (docs/mapa-flujo.html).
const path = require('path');
const pptxgen = require('pptxgenjs');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');
const sharp = require('sharp');
const Fi = require('react-icons/fi');
const { applyTheme } = require(process.env.PPTX_SKILL + '/scripts/apply_theme.js');

const THEME = {
  name: 'Ticketgy Carbono',
  headFontFace: 'Arial',
  bodyFontFace: 'Calibri',
  colors: {
    dk1: '0B0C0E', lt1: 'ECEEF1', dk2: '17191D', lt2: '8A9099',
    accent1: 'A9BDD4', accent2: 'CFAE6C', accent3: '7FBF75', accent4: 'D8B25A', accent5: 'EA8A5C', accent6: 'EC5B50',
    hlink: 'A9BDD4', folHlink: '8A9099',
  },
};
const HEX = THEME.colors;

const pres = new pptxgen();
pres.layout = 'LAYOUT_WIDE'; // 13.33 x 7.5
pres.title = 'Ticketgy · Cómo fluye un ticket';
pres.author = 'Ticketgy';
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;
const BG = C.text1, SURF = C.text2, FG = C.background1, MUTED = C.background2;
const STEEL = C.accent1, GOLD = C.accent2, OK = C.accent3, WARN = C.accent4, HIGH = C.accent5, BAD = C.accent6;

// ---------- Iconos ----------
async function icon(Comp, hex, size = 256) {
  const svg = renderToStaticMarkup(React.createElement(Comp, { color: '#' + hex, size, strokeWidth: 1.6 }));
  const buf = await sharp(Buffer.from(svg)).png().toBuffer();
  return 'image/png;base64,' + buf.toString('base64');
}

// ---------- Layouts ----------
const FOOT = { x: 0.6, y: 7.0, w: 6, h: 0.3, fontSize: 10, color: MUTED, margin: 0 };
pres.defineSlideMaster({
  title: 'PORTADA',
  background: { color: BG },
  objects: [
    { placeholder: { options: { name: 'title', type: 'title', x: 0.8, y: 2.9, w: 11.7, h: 1.3, fontSize: 48, bold: true, color: FG, fontFace: THEME.headFontFace, margin: 0, valign: 'top', align: 'left' }, text: '' } },
    { placeholder: { options: { name: 'body', type: 'body', x: 0.8, y: 4.3, w: 9, h: 0.9, fontSize: 18, color: MUTED, margin: 0, valign: 'top' }, text: '' } },
  ],
});
pres.defineSlideMaster({
  title: 'SECCION',
  background: { color: BG },
  objects: [
    { placeholder: { options: { name: 'kicker', type: 'body', x: 0.8, y: 2.7, w: 6, h: 0.4, fontSize: 14, color: STEEL, margin: 0, charSpacing: 3 }, text: '' } },
    { placeholder: { options: { name: 'title', type: 'title', x: 0.8, y: 3.15, w: 11.5, h: 1.0, fontSize: 40, bold: true, color: FG, fontFace: THEME.headFontFace, margin: 0, valign: 'top', align: 'left' }, text: '' } },
    { placeholder: { options: { name: 'body', type: 'body', x: 0.8, y: 4.2, w: 8.5, h: 1.0, fontSize: 16, color: MUTED, margin: 0, valign: 'top' }, text: '' } },
    { text: { text: 'ticketgy · Documentación técnica', options: { ...FOOT } } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: MUTED, align: 'right' },
});
pres.defineSlideMaster({
  title: 'CONTENIDO',
  background: { color: BG },
  objects: [
    { placeholder: { options: { name: 'kicker', type: 'body', x: 0.6, y: 0.35, w: 8, h: 0.3, fontSize: 11, color: STEEL, margin: 0, charSpacing: 3 }, text: '' } },
    { placeholder: { options: { name: 'title', type: 'title', x: 0.6, y: 0.65, w: 12.1, h: 0.7, fontSize: 32, bold: true, color: FG, fontFace: THEME.headFontFace, margin: 0, valign: 'top', align: 'left' }, text: '' } },
    { text: { text: 'ticketgy · Documentación técnica', options: { ...FOOT } } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: MUTED, align: 'right' },
});

// ---------- Ayudas de dibujo ----------
let objN = 0;
const oname = p => `${p}-${++objN}`;
function box(slide, x, y, w, h, opts = {}) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, {
    x, y, w, h, rectRadius: opts.r ?? 0.1, objectName: oname(opts.name || 'card'),
    fill: { color: opts.fill ?? SURF, transparency: opts.transp ?? 0 },
    line: { color: opts.line ?? MUTED, width: opts.lw ?? 0.75, transparency: opts.ltransp ?? 55 },
  });
}
function text(slide, t, x, y, w, h, o = {}) {
  slide.addText(t, { x, y, w, h, isTextBox: true, margin: 0, fontSize: 14, color: FG, valign: 'top', objectName: oname('txt'), ...o });
}
// Línea con flecha a partir de una lista de puntos (en pulgadas)
function arrow(slide, pts, o = {}) {
  for (let i = 0; i < pts.length - 1; i++) {
    const [x1, y1] = pts[i], [x2, y2] = pts[i + 1];
    const last = i === pts.length - 2;
    slide.addShape(pres.shapes.LINE, {
      x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1), h: Math.abs(y2 - y1),
      flipH: x2 < x1, flipV: y2 < y1, objectName: oname('arrow'),
      line: { color: o.color ?? MUTED, width: o.w ?? 1.25, dashType: o.dash ?? 'solid', endArrowType: last ? 'triangle' : 'none' },
    });
  }
}
function chip(slide, t, x, y, w, o = {}) {
  box(slide, x, y, w, 0.32, { r: 0.06, fill: BG, line: o.line ?? MUTED, ltransp: 50, name: 'chip' });
  text(slide, t, x, y, w, 0.32, { fontSize: 10, color: o.color ?? MUTED, align: 'center', valign: 'middle', fontFace: 'Courier New' });
}

(async () => {
  const ic = {
    user: await icon(Fi.FiUser, HEX.lt1), tool: await icon(Fi.FiTool, HEX.lt1), chart: await icon(Fi.FiBarChart2, HEX.lt1),
    chat: await icon(Fi.FiMessageSquare, HEX.accent2), radar: await icon(Fi.FiRadio, HEX.accent2),
    db: await icon(Fi.FiDatabase, HEX.accent1), lock: await icon(Fi.FiLock, HEX.accent1),
  };

  // ===== 1. Portada =====
  pres.addSection({ title: 'Introducción' });
  let s = pres.addSlide({ masterName: 'PORTADA', sectionTitle: 'Introducción' });
  text(s, [{ text: 'ticket', options: { color: FG } }, { text: 'gy', options: { color: MUTED } }], 0.8, 2.0, 5, 0.6, { fontSize: 26, bold: true, fontFace: 'Arial' });
  s.addText('Cómo fluye un ticket', { placeholder: 'title' });
  s.addText('Documentación técnica del producto: del mensaje del usuario al ticket cerrado y valorado', { placeholder: 'body' });
  ['Python · http.server', 'SQLite', 'Claude Haiku 5.5', 'HTML + JS', 'localhost:5173'].reduce((x, t) => {
    const w = 0.35 + t.length * 0.085; chip(s, t, x, 5.6, w); return x + w + 0.15;
  }, 0.8);
  s.addNotes('Ticketgy convierte una conversación con IA en un ticket de soporte estructurado. Esta presentación recorre el flujo completo tal y como está implementado hoy.');

  // ===== 2. Resumen =====
  s = pres.addSlide({ masterName: 'CONTENIDO', sectionTitle: 'Introducción' });
  s.addText('RESUMEN', { placeholder: 'kicker' });
  s.addText('Un ticket, tres personas y dos puntos de IA', { placeholder: 'title' });
  const actors = [
    [ic.user, 'Usuario', 'Cuenta su problema en un chat. Confirma el ticket, contesta al técnico y valora la solución.'],
    [ic.tool, 'Técnico', 'Recibe tickets asignados por especialidad y carga. Cambia el estado, escribe notas y reasigna.'],
    [ic.chart, 'Responsable', 'Sigue plazos, carga del equipo, incidentes y satisfacción en el panel de métricas.'],
  ];
  actors.forEach(([img, t, d], i) => {
    const x = 0.6 + i * 4.1;
    box(s, x, 1.75, 3.8, 2.6);
    s.addImage({ data: img, x: x + 0.35, y: 2.05, w: 0.5, h: 0.5, objectName: oname('icon') });
    text(s, t, x + 0.35, 2.75, 3.1, 0.4, { fontSize: 20, bold: true, fontFace: 'Arial' });
    text(s, d, x + 0.35, 3.2, 3.1, 1.0, { fontSize: 14, color: MUTED });
  });
  const ai = [
    [ic.chat, 'Chat con IA', 'Guía la conversación, propone el ticket, responde sobre su estado y detecta respuestas y confirmaciones.'],
    [ic.radar, 'Detección de incidentes', 'Compara cada ticket nuevo con los recientes para agrupar incidencias masivas.'],
  ];
  ai.forEach(([img, t, d], i) => {
    const x = 0.6 + i * 6.15;
    box(s, x, 4.65, 5.95, 1.95, { line: GOLD, ltransp: 30 });
    s.addImage({ data: img, x: x + 0.35, y: 4.95, w: 0.45, h: 0.45, objectName: oname('icon') });
    text(s, t, x + 1.0, 4.95, 4.6, 0.4, { fontSize: 18, bold: true, fontFace: 'Arial', color: GOLD });
    text(s, d, x + 1.0, 5.4, 4.6, 1.0, { fontSize: 14, color: MUTED });
  });
  s.addNotes('Tres actores y un único objeto central, el ticket. Claude Haiku interviene en dos sitios: la conversación con el usuario y la comparación de tickets para detectar incidentes masivos.');

  // ===== 3. Mapa conceptual =====
  pres.addSection({ title: 'Flujo' });
  s = pres.addSlide({ masterName: 'CONTENIDO', sectionTitle: 'Flujo' });
  s.addText('MAPA CONCEPTUAL', { placeholder: 'kicker' });
  s.addText('Todo gira alrededor del ticket', { placeholder: 'title' });
  const K = 0.0093, OX = 0.6, OY = 1.62;
  const P = (x, y) => [OX + x * K, OY + y * K];
  const NW = 190 * K, NH = 56 * K;
  const node = (x, y, t, sub, kind) => {
    const [px, py] = P(x, y);
    const style = {
      actor: { fill: FG, transp: 88, line: FG, ltransp: 60, r: 0.26 },
      ai: { fill: SURF, line: GOLD, ltransp: 0, lw: 1.25 },
      key: { fill: STEEL, transp: 82, line: STEEL, ltransp: 0, lw: 1.75 },
      sys: { fill: SURF, line: MUTED, ltransp: 45 },
    }[kind];
    box(s, px, py, NW, NH, { ...style, name: 'node' });
    const runs = [{ text: t, options: { bold: true, fontSize: kind === 'actor' ? 13 : 11.5, breakLine: !!sub } }];
    if (sub) runs.push({ text: sub, options: { fontSize: 10, color: MUTED } });
    text(s, runs, px, py, NW, NH, { align: 'center', valign: 'middle', fontSize: 11 });
  };
  const lbl = (t, x, y, align = 'center', w = 120) => {
    const [px, py] = P(x, y);
    const bx = align === 'center' ? px - (w * K) / 2 : align === 'right' ? px - w * K : px;
    text(s, t, bx, py - 0.1, w * K, 0.2, { fontSize: 10, color: MUTED, align });
  };
  const A = (...pts) => arrow(s, pts.map(([x, y]) => P(x, y)));
  // aristas
  A([220, 68], [288, 68]); A([480, 68], [548, 68]); A([740, 68], [808, 68]); A([1000, 68], [1068, 68]);
  A([1165, 96], [1165, 198]); A([905, 96], [905, 198]); A([905, 256], [905, 358]);
  A([1000, 388], [1068, 388]); A([810, 388], [742, 388]); A([550, 388], [482, 388]);
  A([385, 360], [385, 258]); A([125, 96], [125, 228], [288, 228]); A([480, 228], [645, 228], [645, 358]);
  A([645, 416], [645, 518]); A([1165, 416], [1165, 548], [742, 548]); A([480, 548], [548, 548]);
  arrow(s, [P(905, 40), P(905, 18), P(385, 18), P(385, 38)], { dash: 'dash' });
  // etiquetas
  lbl('cuenta', 254, 56); lbl('propone', 514, 56); lbl('confirma', 774, 56); lbl('compara', 1034, 56);
  lbl('≥ 3 personas en 4 h', 1173, 150, 'left', 150); lbl('categoría', 913, 150, 'left'); lbl('menor carga', 913, 310, 'left');
  lbl('responde', 1034, 376); lbl('registra', 776, 376); lbl('cada 15 s', 516, 376);
  lbl('si Resuelto', 377, 310, 'right'); lbl('contesta', 135, 216, 'left'); lbl('cierra o reabre', 653, 290, 'left', 140);
  lbl('agrega', 653, 468, 'left'); lbl('cumplimiento', 950, 536, 'center', 140); lbl('consulta', 514, 536);
  lbl('la IA lee el estado de los tickets del usuario', 645, 6, 'center', 400);
  // nodos
  node(30, 40, 'Usuario', null, 'actor'); node(810, 360, 'Técnico', null, 'actor'); node(290, 520, 'Responsable', null, 'actor');
  node(290, 40, 'Chat con IA', 'Haiku · /api/chat', 'ai'); node(1070, 40, 'Detección de incidentes', 'match_incident', 'ai');
  node(810, 40, 'Ticket', 'INC-0000', 'key');
  node(550, 40, 'Borrador de ticket', 'conversations.draft', 'sys'); node(1070, 200, 'Incidente masivo', 'IM-0000', 'sys');
  node(810, 200, 'Asignación automática', 'pick_technician', 'sys'); node(1070, 360, 'Plazos (SLA)', 'compute_sla', 'sys');
  node(550, 360, 'Historial de eventos', 'ticket_events', 'sys'); node(290, 360, 'Avisos', '/api/notifications', 'sys');
  node(290, 200, 'Respuesta y cierre', 'reply · confirm · rate', 'sys'); node(550, 520, 'Panel de métricas', '/api/stats', 'sys');
  s.addNotes('Leer de izquierda a derecha: el usuario cuenta su problema, la IA propone un borrador y al confirmarlo nace el ticket. A partir de ahí se asigna, se compara con otros para detectar incidentes y se mide su plazo. Todo lo que ocurre queda en ticket_events, de donde salen los avisos al usuario y las métricas del responsable. Los nodos con borde dorado son los que usan Claude Haiku.');

  // ===== 4. Estados =====
  s = pres.addSlide({ masterName: 'CONTENIDO', sectionTitle: 'Flujo' });
  s.addText('CICLO DE VIDA', { placeholder: 'kicker' });
  s.addText('Cuatro estados; el usuario decide el cierre', { placeholder: 'title' });
  const states = [['Abierto', WARN], ['En curso', STEEL], ['Resuelto', OK], ['Cerrado', MUTED]];
  const SW = 2.55, SG = 0.62, SY = 2.55, SH = 0.9;
  states.forEach(([t, col], i) => {
    const x = 0.75 + i * (SW + SG);
    box(s, x, SY, SW, SH, { line: col, ltransp: 0, lw: 1.75, name: 'state' });
    const sub = { 2: 'la IA pregunta si funciona', 3: 'valoración de 1 a 5' }[i];
    const runs = [{ text: t, options: { fontSize: 20, bold: true, fontFace: 'Arial', breakLine: !!sub } }];
    if (sub) runs.push({ text: sub, options: { fontSize: 11, color: MUTED } });
    text(s, runs, x, SY, SW, SH, { align: 'center', valign: 'middle' });
    if (i < 3) {
      arrow(s, [[x + SW + 0.04, SY + SH / 2], [x + SW + SG - 0.04, SY + SH / 2]]);
      const mid = x + SW + SG / 2, lw = 2.0;
      text(s, i < 2 ? 'técnico' : 'usuario: «sí funciona»', mid - lw / 2, SY - 0.38, lw, 0.3, { fontSize: 12, color: MUTED, align: 'center' });
    }
  });
  const rx = 0.75 + 2 * (SW + SG) + SW / 2, ax = 0.75 + SW / 2;
  arrow(s, [[rx, SY + SH], [rx, 4.15], [ax, 4.15], [ax, SY + SH + 0.04]], { color: BAD, w: 1.5 });
  text(s, 'usuario: «sigue fallando» → vuelve a Abierto con su comentario', ax + 0.3, 4.25, 7, 0.3, { fontSize: 12, color: BAD });
  const facts = [
    ['Abierto y En curso', 'cuentan como carga del técnico y tienen plazo corriendo'],
    ['Resuelto', 'pone una tarjeta de confirmación en el chat del usuario'],
    ['Reapertura', 'guarda el estado y luego el evento «reopened», y el técnico ve «Responde el usuario»'],
  ];
  facts.forEach(([b, d], i) => {
    const x = 0.75 + i * 4.05;
    box(s, x, 5.05, 3.8, 1.45);
    text(s, b, x + 0.3, 5.25, 3.2, 0.35, { fontSize: 15, bold: true });
    text(s, d, x + 0.3, 5.62, 3.25, 0.8, { fontSize: 13, color: MUTED });
  });
  s.addNotes('El técnico mueve el ticket hacia delante con los botones de estado. Desde Resuelto solo el usuario puede cerrar el ticket (y valorarlo) o reabrirlo explicando qué sigue fallando.');

  // ===== 5. Las siete fases =====
  s = pres.addSlide({ masterName: 'CONTENIDO', sectionTitle: 'Flujo' });
  s.addText('PASO A PASO', { placeholder: 'kicker' });
  s.addText('Las siete fases del flujo', { placeholder: 'title' });
  const phases = [
    ['Conversación', 'el usuario cuenta su problema', true],
    ['Apertura', 'confirma el borrador', false],
    ['Asignación', 'especialista con menos carga', false],
    ['Incidentes', 'agrupa avisos iguales', true],
    ['Técnico', 'estado, notas, reasignar', false],
    ['Seguimiento', 'avisos y respuestas', true],
    ['Cierre', 'confirma y valora', false],
  ];
  const PW = 1.62, PG = 0.135;
  phases.forEach(([t, d, isAi], i) => {
    const x = 0.6 + i * (PW + PG);
    s.addShape(pres.shapes.OVAL, { x: x + PW / 2 - 0.42, y: 2.1, w: 0.84, h: 0.84, objectName: oname('step'), fill: { color: isAi ? GOLD : STEEL, transparency: 80 }, line: { color: isAi ? GOLD : STEEL, width: 1.5 } });
    text(s, String(i + 1), x + PW / 2 - 0.42, 2.1, 0.84, 0.84, { fontSize: 24, bold: true, align: 'center', valign: 'middle', fontFace: 'Arial' });
    if (i < 6) arrow(s, [[x + PW / 2 + 0.48, 2.52], [x + PW + PG + PW / 2 - 0.48, 2.52]]);
    text(s, t, x, 3.2, PW, 0.35, { fontSize: 15, bold: true, align: 'center' });
    text(s, d, x, 3.58, PW, 0.7, { fontSize: 12, color: MUTED, align: 'center' });
  });
  box(s, 0.6, 4.75, 12.1, 1.75);
  text(s, [
    { text: 'En dorado, las fases donde interviene la IA. ', options: { bold: true, color: GOLD, breakLine: true } },
    { text: 'Todo cambio de un ticket se guarda como evento en ticket_events (creado, asignado, estado, nota, respuesta, reabierto, confirmado, valorado). De ese historial salen los avisos al usuario, la primera respuesta para los plazos y las métricas del responsable.', options: { color: MUTED } },
  ], 0.95, 5.0, 11.4, 1.35, { fontSize: 14, paraSpaceAfter: 6 });
  s.addNotes('Visión rápida antes del detalle. Las fases 1, 4 y 6 usan Claude Haiku. El historial de eventos es la columna vertebral: alimenta avisos, plazos y métricas.');

  // ===== 6-8. Detalle de fases =====
  const detail = (title, kicker, cards, notes) => {
    const sl = pres.addSlide({ masterName: 'CONTENIDO', sectionTitle: 'Flujo' });
    sl.addText(kicker, { placeholder: 'kicker' });
    sl.addText(title, { placeholder: 'title' });
    const n = cards.length, W = (12.1 - (n - 1) * 0.3) / n;
    cards.forEach(([num, t, isAi, bullets, eps], i) => {
      const x = 0.6 + i * (W + 0.3);
      box(sl, x, 1.7, W, 4.95, { line: isAi ? GOLD : MUTED, ltransp: isAi ? 30 : 55 });
      text(sl, [{ text: `${num}  `, options: { color: isAi ? GOLD : STEEL } }, { text: t }], x + 0.35, 1.95, W - 0.7, 0.45, { fontSize: 20, bold: true, fontFace: 'Arial' });
      if (isAi) chip(sl, 'IA', x + W - 0.85, 1.98, 0.5, { line: GOLD, color: GOLD });
      text(sl, bullets.map((b, j) => ({ text: b, options: { bullet: { indent: 14 }, breakLine: j < bullets.length - 1 } })),
        x + 0.35, 2.65, W - 0.7, 3.0, { fontSize: 16, color: MUTED, paraSpaceAfter: 12 });
      let ey = 5.75;
      eps.forEach(e => { chip(sl, e, x + 0.35, ey, W - 0.7); ey += 0.4; });
    });
    sl.addNotes(notes);
  };
  detail('Del chat al ticket', 'FASES 1 Y 2', [
    ['1', 'Conversación', true, [
      'Texto y hasta 3 capturas, reducidas a 1568 px',
      'La conversación se guarda en el servidor y sobrevive a recargas',
      'Haiku recibe el hilo, los tickets del usuario (sin notas internas) y los incidentes activos',
      'Responde en JSON con esquema fijo: respuesta, borrador, incidente, respuesta al técnico y confirmación',
    ], ['POST /api/chat']],
    ['2', 'Apertura del ticket', false, [
      'Con el borrador listo, el usuario lo confirma o pide cambios',
      'Campos: título, resumen, categoría, prioridad, impacto, sistema, error, desde cuándo y pasos probados',
      'Se guardan capturas y transcripción; la conversación se cierra',
      'Eventos «created» y «assigned»',
    ], ['POST /api/tickets']],
  ], 'El navegador solo envía el mensaje nuevo; el servidor guarda el hilo completo. La IA no abre tickets: propone un borrador y es el usuario quien lo confirma.');
  detail('Asignación e incidentes masivos', 'FASES 3 Y 4', [
    ['3', 'Asignación automática', false, [
      'Técnico activo especialista en la categoría con menos tickets Abiertos o En curso',
      'Si nadie cubre la categoría, el técnico activo con menos carga',
      'Si el ticket entra en un incidente, hereda su técnico',
    ], ['pick_technician()']],
    ['4', 'Incidentes masivos', true, [
      'Haiku compara el ticket nuevo con los incidentes activos y los tickets de otras personas de las últimas 4 h',
      'Encaja en un incidente: se une. 3 personas distintas con lo mismo: se crea uno nuevo',
      'El grupo sube a la prioridad más alta; si la IA falla, hay una heurística de respaldo',
    ], ['detect_incident()', 'POST /api/tech/incidents/:id/…']],
  ], 'La asignación es determinista y la hace el código, no la IA. La IA solo decide si tickets distintos describen el mismo problema; el umbral de 3 personas y la ventana de 4 horas son reglas fijas.');
  detail('Trabajo, seguimiento y cierre', 'FASES 5, 6 Y 7', [
    ['5', 'Técnico', false, [
      'Cambia el estado, escribe notas y reasigna',
      'Notas internas: solo técnicos, nunca llegan al usuario ni a la IA',
      'La primera nota o cambio visible cuenta como primera respuesta',
    ], ['POST …/status', 'POST …/notes']],
    ['6', 'Seguimiento', true, [
      'Avisos cada 15 s en el chat y cada 20 s en el panel técnico',
      'El usuario pregunta a la IA por sus tickets o contesta al técnico',
      'La IA reenvía la respuesta como evento «reply»',
    ], ['GET /api/notifications']],
    ['7', 'Cierre', false, [
      'En Resuelto, el chat pregunta si funciona',
      'Sí: Cerrado y valoración de 1 a 5 con comentario',
      'No: vuelve a Abierto con el comentario',
    ], ['POST …/confirm', 'POST …/rate']],
  ], 'Las notas internas se guardan con la marca internal y se filtran en todas las respuestas al usuario y en el contexto de la IA. El cierre siempre lo confirma el usuario.');

  // ===== 9. Plazos =====
  pres.addSection({ title: 'Reglas y arquitectura' });
  s = pres.addSlide({ masterName: 'CONTENIDO', sectionTitle: 'Reglas y arquitectura' });
  s.addText('REGLAS', { placeholder: 'kicker' });
  s.addText('Plazos por prioridad', { placeholder: 'title' });
  s.addChart(pres.charts.BAR, [
    { name: 'Primera respuesta (h)', labels: ['Crítica', 'Alta', 'Media', 'Baja'], values: [1, 4, 8, 24] },
    { name: 'Resolución (h)', labels: ['Crítica', 'Alta', 'Media', 'Baja'], values: [4, 8, 24, 72] },
  ], {
    x: 0.6, y: 1.65, w: 7.6, h: 4.9, barDir: 'bar', barGrouping: 'clustered', objectName: 'chart-sla',
    chartColors: [HEX.accent1, HEX.accent2], catAxisOrientation: 'maxMin',
    showValue: true, dataLabelPosition: 'outEnd', dataLabelFormatCode: '0" h"', dataLabelColor: HEX.lt1, dataLabelFontSize: 11, dataLabelFontFace: '+mn-lt',
    catAxisLabelColor: HEX.lt1, catAxisLabelFontSize: 13, catAxisLabelFontFace: '+mn-lt', catAxisLineShow: false,
    valAxisHidden: true, valGridLine: { style: 'none' }, catGridLine: { style: 'none' },
    showLegend: true, legendPos: 't', legendColor: HEX.lt2, legendFontSize: 12, legendFontFace: '+mn-lt',
    showTitle: true, title: 'Horas desde la creación del ticket', titleColor: HEX.lt2, titleFontSize: 12, titleFontFace: '+mn-lt',
    barGapWidthPct: 60,
  });
  const rules = [
    ['Sin primera respuesta', 'corre el plazo de respuesta'],
    ['Con primera respuesta', 'corre el plazo de resolución'],
    ['Resuelto o Cerrado', 'cumple si se resolvió antes del límite'],
    ['Fuera de plazo', 'aparece en rojo en el panel técnico y en las métricas'],
  ];
  rules.forEach(([b, d], i) => {
    const y = 1.75 + i * 1.2;
    box(s, 8.6, y, 4.1, 1.0);
    text(s, b, 8.9, y + 0.15, 3.6, 0.35, { fontSize: 15, bold: true });
    text(s, d, 8.9, y + 0.5, 3.6, 0.4, { fontSize: 13, color: MUTED });
  });
  s.addNotes('Los plazos se cuentan en horas naturales desde la creación del ticket. Crítica: 1 h para responder y 4 h para resolver; Baja: 24 h y 72 h.');

  // ===== 10. Datos y permisos =====
  s = pres.addSlide({ masterName: 'CONTENIDO', sectionTitle: 'Reglas y arquitectura' });
  s.addText('ARQUITECTURA', { placeholder: 'kicker' });
  s.addText('Datos y permisos', { placeholder: 'title' });
  s.addImage({ data: ic.db, x: 0.6, y: 1.7, w: 0.38, h: 0.38, objectName: oname('icon') });
  text(s, 'Tablas en SQLite', 1.15, 1.72, 4, 0.36, { fontSize: 17, bold: true, fontFace: 'Arial' });
  const tables = [
    ['users', 'personas y rol'], ['sessions', 'cookie de sesión'], ['conversations', 'hilo y borrador'], ['tickets', 'el ticket y su valoración'],
    ['ticket_events', 'historial y avisos'], ['technicians', 'equipo y especialidades'], ['incidents', 'incidentes masivos'], ['attachments', 'capturas'],
  ];
  tables.forEach(([t, d], i) => {
    const x = 0.6 + (i % 2) * 2.95, y = 2.3 + Math.floor(i / 2) * 1.07;
    box(s, x, y, 2.75, 0.9);
    text(s, t, x + 0.22, y + 0.13, 2.4, 0.3, { fontSize: 13, bold: true, fontFace: 'Courier New', color: STEEL });
    text(s, d, x + 0.22, y + 0.47, 2.4, 0.3, { fontSize: 12, color: MUTED });
  });
  s.addImage({ data: ic.lock, x: 6.9, y: 1.7, w: 0.38, h: 0.38, objectName: oname('icon') });
  text(s, 'Quién puede hacer qué', 7.45, 1.72, 5, 0.36, { fontSize: 17, bold: true, fontFace: 'Arial' });
  const H = (t) => ({ text: t, options: { bold: true, color: MUTED, fontSize: 12 } });
  const Y = { text: 'Sí', options: { color: OK, align: 'center' } }, N = { text: '—', options: { color: MUTED, align: 'center' } };
  const rows = [
    [H(''), { text: 'Usuario', options: { bold: true, color: MUTED, fontSize: 12, align: 'center' } }, { text: 'Técnico', options: { bold: true, color: MUTED, fontSize: 12, align: 'center' } }, { text: 'Responsable', options: { bold: true, color: MUTED, fontSize: 12, align: 'center' } }],
    ['Chat y sus tickets', Y, N, N],
    ['Panel técnico', N, Y, N],
    ['Notas internas', N, Y, N],
    ['Panel de métricas', N, Y, Y],
    ['Capturas', { text: 'Las suyas', options: { color: FG, align: 'center' } }, Y, Y],
  ];
  s.addTable(rows.map(r => r.map(c => (typeof c === 'string' ? { text: c } : c))), {
    x: 6.9, y: 2.3, w: 5.8, colW: [2.2, 1.2, 1.2, 1.2], rowH: 0.52, fontSize: 13, color: FG, fontFace: 'Calibri',
    border: { type: 'solid', color: HEX.dk2, pt: 1 }, fill: { color: HEX.dk2 }, valign: 'middle', margin: [0, 0.12, 0, 0.12], objectName: 'tabla-permisos',
  });
  text(s, 'Contraseñas con scrypt y sesión en cookie HttpOnly. Las rutas no permitidas devuelven 403. Sin clave de Anthropic, el chat funciona en modo demostración.', 6.9, 5.6, 5.8, 0.9, { fontSize: 13, color: MUTED });
  s.addNotes('El responsable solo accede al panel de métricas; las rutas /api/tech son exclusivas de técnicos. Un usuario normal recibe 403 en las rutas técnicas y en las métricas.');

  // ===== 11. Próximos pasos =====
  pres.addSection({ title: 'Cierre' });
  s = pres.addSlide({ masterName: 'SECCION', sectionTitle: 'Cierre' });
  s.addText('PRÓXIMOS PASOS', { placeholder: 'kicker' });
  s.addText('Qué falta para producción', { placeholder: 'title' });
  s.addText('Mejoras identificadas durante el desarrollo; ninguna está implementada todavía.', { placeholder: 'body' });
  const next = [
    ['Pruebas automáticas', 'del flujo completo y de los permisos'],
    ['Plazos en horario laboral', 'y pausa mientras se espera al usuario'],
    ['Agrupar incidentes a mano', 'además de la detección automática'],
    ['Preparar producción', 'servidor, copias de seguridad y secretos'],
  ];
  next.forEach(([b, d], i) => {
    const x = 0.8 + i * 3.0;
    box(s, x, 5.2, 2.8, 1.35);
    text(s, b, x + 0.25, 5.38, 2.35, 0.6, { fontSize: 14, bold: true });
    text(s, d, x + 0.25, 5.95, 2.35, 0.55, { fontSize: 12, color: MUTED });
  });
  s.addNotes('Estas mejoras salieron durante el desarrollo y quedan pendientes. Ninguna bloquea la demo actual en localhost.');

  const out = path.join(__dirname, 'ticketgy-flujo.pptx');
  await pres.writeFile({ fileName: out });
  await applyTheme(out, THEME);
  console.log('ok', out);
})().catch(e => { console.error(e); process.exit(1); });
