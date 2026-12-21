import React from 'react';
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { C, Caption, Chip, Dot, Mark, Panel, appear, count, prog, typed } from './ui';

/* ---------------- 1. Intro ---------------- */
export const Intro: React.FC = () => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({ frame: f - 6, fps, config: { damping: 200 } });
  const shine = interpolate(f, [20, 70], [-30, 130], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
  return (
    <AbsoluteFill style={{ alignItems: 'center', justifyContent: 'center' }}>
      <div style={{ position: 'relative', opacity: s, transform: `translateY(${(1 - s) * 30}px)` }}>
        <Mark size={200} shine={shine} />
      </div>
      <div style={{ ...appear(f, 40, 22), fontSize: 34, color: C.muted, marginTop: 18, letterSpacing: '-0.01em' }}>
        Soporte que te entiende.
      </div>
    </AbsoluteFill>
  );
};

/* ---------------- 2. Problema ---------------- */
const FIELDS = ['Categoría', 'Subcategoría', 'Prioridad', 'Impacto', 'Urgencia', 'Elemento afectado', 'Descripción'];
export const Problem: React.FC = () => {
  const f = useCurrentFrame();
  const strike = prog(f, 48, 26);
  return (
    <AbsoluteFill style={{ alignItems: 'center', justifyContent: 'center' }}>
      <div style={{ display: 'flex', gap: 120, alignItems: 'center' }}>
        <div style={{ width: 640 }}>
          <div style={{ ...appear(f, 4), fontSize: 80, fontWeight: 500, letterSpacing: '-0.045em', lineHeight: 1.04 }}>
            Abrir un ticket no debería ser <span style={{ color: C.dim }}>un formulario.</span>
          </div>
          <div style={{ ...appear(f, 70), fontSize: 34, color: C.muted, marginTop: 34 }}>Basta con contarlo.</div>
        </div>
        <Panel style={{ width: 520, padding: 34, ...appear(f, 12, 22) }}>
          {FIELDS.map((x, i) => (
            <div key={x} style={{ marginBottom: 16, opacity: 1 - strike * 0.75, ...appear(f, 14 + i * 3, 14, 10) }}>
              <div style={{ fontSize: 16, color: C.muted, marginBottom: 6 }}>{x} *</div>
              <div style={{ position: 'relative', height: 40, borderRadius: 10, border: `1px solid ${C.line}`, background: 'rgba(255,255,255,.03)' }}>
                <div style={{
                  position: 'absolute', left: 0, top: '50%', height: 2, background: C.critica,
                  width: `${prog(f, 48 + i * 3, 14) * 100}%`,
                }} />
              </div>
            </div>
          ))}
        </Panel>
      </div>
    </AbsoluteFill>
  );
};

/* ---------------- 3. Chat ---------------- */
const Bubble: React.FC<{ who: 'user' | 'bot'; at: number; children: React.ReactNode }> = ({ who, at, children }) => {
  const f = useCurrentFrame();
  if (f < at) return null;
  const user = who === 'user';
  return (
    <div style={{
      ...appear(f, at, 14, 14),
      alignSelf: user ? 'flex-end' : 'flex-start', maxWidth: '80%', fontSize: 24, lineHeight: 1.45,
      padding: '16px 22px', borderRadius: 20,
      ...(user
        ? { background: C.metal, color: '#0d0e10', borderBottomRightRadius: 6 }
        : { background: 'rgba(255,255,255,.05)', border: `1px solid ${C.line}`, borderBottomLeftRadius: 6 }),
    }}>{children}</div>
  );
};

const Typing: React.FC<{ from: number; to: number }> = ({ from, to }) => {
  const f = useCurrentFrame();
  if (f < from || f >= to) return null;
  return (
    <div style={{ alignSelf: 'flex-start', display: 'flex', gap: 7, padding: '20px 22px', borderRadius: 20, background: 'rgba(255,255,255,.05)', border: `1px solid ${C.line}` }}>
      {[0, 1, 2].map(i => (
        <span key={i} style={{ width: 9, height: 9, borderRadius: '50%', background: C.muted, opacity: 0.3 + 0.7 * Math.abs(Math.sin((f - from) / 6 - i * 0.6)) }} />
      ))}
    </div>
  );
};

const M1 = 'No puedo entrar a la VPN desde casa, me da error 809';
const M2 = 'Desde esta mañana, con wifi y con cable. Tengo una demo a las 12';

export const Chat: React.FC = () => {
  const f = useCurrentFrame();
  const composer = f < 60 ? typed(M1, f, 12, 56) : f >= 128 && f < 170 ? typed(M2, f, 128, 166) : '';
  const press = f >= 268 && f < 276 ? 0.96 : 1;
  const done = f >= 276;
  const assignee = prog(f, 290, 22);
  return (
    <AbsoluteFill>
      <Caption lines={[
        { at: 0, kicker: 'Habla con la IA', text: 'Cuéntalo como a un compañero.' },
        { at: 200, kicker: 'Ticket estructurado', text: 'La IA lo convierte en un ticket.' },
        { at: 285, kicker: 'Asignación automática', text: 'Y lo asigna al técnico adecuado.' },
      ]} />
      <Panel style={{ position: 'absolute', right: 120, top: 90, bottom: 90, width: 980, display: 'flex', flexDirection: 'column', ...appear(f, 0, 20, 40) }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '24px 32px', borderBottom: `1px solid ${C.line}` }}>
          <div style={{ fontSize: 24, fontWeight: 500 }}>Nueva incidencia <span style={{ fontSize: 16, color: C.muted, border: `1px solid ${C.line}`, borderRadius: 6, padding: '3px 9px', marginLeft: 10 }}>IA</span></div>
          <Mark size={24} />
        </div>
        <div style={{ flex: 1, padding: '28px 32px', display: 'flex', flexDirection: 'column', justifyContent: 'flex-end', gap: 16, overflow: 'hidden' }}>
          <Bubble who="bot" at={0}>Hola. Cuéntame qué te pasa y lo resolvemos.</Bubble>
          <Bubble who="user" at={62}>{M1}</Bubble>
          <Typing from={72} to={100} />
          <Bubble who="bot" at={100}>Vaya. ¿Desde cuándo te pasa? ¿Con wifi y con cable?</Bubble>
          <Bubble who="user" at={172}>{M2}</Bubble>
          <Typing from={182} to={204} />
          <Bubble who="bot" at={204}>Entendido, es urgente. Te he preparado el ticket:</Bubble>
          {f >= 214 && (
            <div style={{ ...appear(f, 214, 18), alignSelf: 'flex-start', width: 640, borderRadius: 20, padding: 26, background: 'rgba(255,255,255,.03)', border: `1px solid ${done ? 'rgba(255,255,255,.2)' : C.line}` }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 16, color: C.muted, letterSpacing: '0.08em', textTransform: 'uppercase' }}>
                <span>{done ? 'INC-0062' : 'Borrador de ticket'}</span>
                <span style={{ color: done ? C.ink : C.muted, fontWeight: done ? 600 : 400 }}>{done ? 'Abierto' : 'Revisa y confirma'}</span>
              </div>
              <div style={{ fontSize: 28, fontWeight: 500, margin: '12px 0 18px', letterSpacing: '-0.01em' }}>VPN: error 809 desde casa</div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '14px 24px', fontSize: 21 }}>
                {[
                  ['Categoría', 'Red y VPN', null],
                  ['Prioridad', 'Alta', C.alta],
                  ['Impacto', 'Bloquea mi trabajo', null],
                  ['Afectados', 'Solo yo', null],
                ].map(([k, v, col], i) => (
                  <div key={k as string} style={appear(f, 226 + i * 5, 14, 10)}>
                    <div style={{ fontSize: 15, color: C.muted }}>{k}</div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>{col && <Dot color={col as string} size={10} />}{v}</div>
                  </div>
                ))}
              </div>
              {!done && (
                <div style={{ ...appear(f, 248, 14, 8), marginTop: 22, display: 'flex', gap: 12 }}>
                  <span style={{ background: C.metal, color: '#0d0e10', borderRadius: 12, padding: '12px 24px', fontSize: 20, fontWeight: 500, transform: `scale(${press})`, display: 'inline-block' }}>Abrir ticket</span>
                  <span style={{ border: `1px solid ${C.line}`, borderRadius: 12, padding: '12px 24px', fontSize: 20 }}>Corregir algo</span>
                </div>
              )}
              {done && (
                <div style={{ marginTop: 22, paddingTop: 18, borderTop: `1px solid ${C.line}`, display: 'flex', alignItems: 'center', gap: 16, opacity: assignee, transform: `translateY(${(1 - assignee) * 12}px)` }}>
                  <span style={{ width: 52, height: 52, borderRadius: '50%', background: '#2a2c31', display: 'grid', placeItems: 'center', fontSize: 19, fontWeight: 600 }}>ML</span>
                  <div>
                    <div style={{ fontSize: 22, fontWeight: 500 }}>Marta López</div>
                    <div style={{ fontSize: 16, color: C.muted }}>Red y VPN · primera respuesta en menos de 4 h</div>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
        <div style={{ display: 'flex', gap: 14, padding: '20px 24px', borderTop: `1px solid ${C.line}` }}>
          <div style={{ flex: 1, borderRadius: 14, border: `1px solid ${C.line}`, background: 'rgba(255,255,255,.03)', padding: '16px 20px', fontSize: 22, color: composer ? C.ink : '#5d626a', minHeight: 60 }}>
            {composer || 'Cuéntame qué te pasa…'}{composer && <span style={{ opacity: Math.floor(f / 8) % 2, marginLeft: 2 }}>|</span>}
          </div>
          <div style={{ width: 60, height: 60, borderRadius: 14, background: C.metal, color: '#0d0e10', display: 'grid', placeItems: 'center', fontSize: 26 }}>↑</div>
        </div>
      </Panel>
    </AbsoluteFill>
  );
};

/* ---------------- 4. Técnico ---------------- */
const ROWS: [string, string, string, 'late' | 'warn' | 'line'][] = [
  ['VPN: error 809 desde casa', 'INC-0062 · Laura Gómez', 'Resolver en 3 h 58 min', 'line'],
  ['No llegan correos externos', 'IM-0004 · 12 afectados', 'Incidente masivo', 'late'],
  ['Portátil muy lento al arrancar', 'INC-0049 · Carlos Méndez', 'Vence en 42 min', 'warn'],
  ['Impresora planta 2: error 49', 'INC-0002 · Ana Torres', 'En plazo', 'line'],
];
const NOTE = 'He reiniciado tu perfil de VPN. Prueba de nuevo en 5 minutos.';

export const Tech: React.FC = () => {
  const f = useCurrentFrame();
  const inProgress = f >= 70;
  const note = typed(NOTE, f, 92, 140);
  const sent = f >= 150;
  const toast = prog(f, 160, 18);
  const mins = Math.max(0, 58 - Math.floor(f / 12));
  return (
    <AbsoluteFill>
      <Caption lines={[
        { at: 0, kicker: 'Panel técnico', text: 'Tu equipo, con todo el contexto.' },
        { at: 150, kicker: 'Seguimiento', text: 'Y el usuario se entera al momento.' },
      ]} />
      <Panel style={{ position: 'absolute', right: 120, top: 150, bottom: 80, width: 1000, display: 'grid', gridTemplateColumns: '380px 1fr', ...appear(f, 0, 20, 40) }}>
        <div style={{ borderRight: `1px solid ${C.line}`, padding: 20, display: 'flex', flexDirection: 'column', gap: 6 }}>
          <div style={{ fontSize: 15, color: C.muted, letterSpacing: '0.12em', textTransform: 'uppercase', margin: '6px 8px 12px' }}>Mis tickets</div>
          {ROWS.map(([t, s, sla, tone], i) => (
            <div key={t} style={{ ...appear(f, 6 + i * 4, 14, 10), padding: 14, borderRadius: 12, background: i === 0 ? 'rgba(255,255,255,.05)' : 'transparent', border: `1px solid ${i === 0 ? C.line : 'transparent'}` }}>
              <div style={{ fontSize: 19, fontWeight: 500, lineHeight: 1.3 }}>{t}</div>
              <div style={{ fontSize: 15, color: C.muted, margin: '4px 0 8px' }}>{s}</div>
              <Chip tone={tone} style={{ fontSize: 14 }}>{i === 0 ? `Resolver en 3 h ${mins} min` : sla}</Chip>
            </div>
          ))}
        </div>
        <div style={{ padding: '30px 34px', display: 'flex', flexDirection: 'column' }}>
          <div style={{ display: 'flex', gap: 10, alignItems: 'center', fontSize: 16, color: C.muted }}>
            INC-0062 <Dot color={C.alta} size={9} /> Alta
          </div>
          <div style={{ fontSize: 34, fontWeight: 500, letterSpacing: '-0.03em', margin: '10px 0 6px' }}>VPN: error 809 desde casa</div>
          <div style={{ fontSize: 18, color: C.muted }}>Laura Gómez · tiene una demo a las 12</div>
          <div style={{ display: 'flex', gap: 10, margin: '26px 0', padding: 16, border: `1px solid ${C.line}`, borderRadius: 14, background: 'rgba(255,255,255,.025)' }}>
            {['Abierto', 'En curso', 'Resuelto', 'Cerrado'].map(x => {
              const on = inProgress ? x === 'En curso' : x === 'Abierto';
              return <span key={x} style={{ fontSize: 18, padding: '9px 18px', borderRadius: 10, ...(on ? { background: C.metal, color: '#0d0e10' } : { border: `1px solid ${C.line}` }) }}>{x}</span>;
            })}
          </div>
          <div style={{ fontSize: 15, color: C.muted, letterSpacing: '0.12em', textTransform: 'uppercase', marginBottom: 12 }}>Resumen de la IA</div>
          <div style={{ fontSize: 20, lineHeight: 1.55, color: '#c9ccd2' }}>
            La usuaria no puede conectar a la VPN desde casa (error 809) ni con wifi ni con cable desde esta mañana. Le bloquea una demo.
          </div>
          <div style={{ flex: 1 }} />
          {sent ? (
            <div style={{ ...appear(f, 150, 14, 10), border: `1px solid ${C.line}`, borderRadius: 14, padding: '14px 18px', fontSize: 19, background: 'rgba(255,255,255,.03)' }}>
              <div style={{ fontSize: 15, color: C.muted, marginBottom: 6 }}>Marta López añadió una nota para el usuario</div>
              {NOTE}
            </div>
          ) : (
            <div style={{ display: 'flex', gap: 12, alignItems: 'flex-end' }}>
              <div style={{ flex: 1, minHeight: 96, borderRadius: 14, border: `1px solid ${f >= 92 ? 'rgba(255,255,255,.28)' : C.line}`, padding: '14px 18px', fontSize: 19, color: note ? C.ink : '#5d626a', background: 'rgba(255,255,255,.03)' }}>
                {note || 'Escribe una nota para el usuario…'}
              </div>
              <span style={{ background: C.metal, color: '#0d0e10', borderRadius: 12, padding: '12px 20px', fontSize: 18, fontWeight: 500, transform: `scale(${f >= 142 && f < 150 ? 0.96 : 1})` }}>Enviar</span>
            </div>
          )}
        </div>
      </Panel>
      <div style={{
        position: 'absolute', right: 120, top: 28, width: 540, opacity: toast, transform: `translateY(${(1 - toast) * -30}px)`,
        background: 'rgba(28,29,33,.97)', border: `1px solid rgba(255,255,255,.14)`, borderRadius: 18, padding: '18px 22px',
        boxShadow: '0 30px 60px -20px rgba(0,0,0,.9)', display: 'flex', gap: 14, alignItems: 'flex-start',
      }}>
        <Dot color={C.ink} size={10} />
        <div>
          <div style={{ fontSize: 15, color: C.muted, marginBottom: 4 }}>Chat de Laura · ahora</div>
          <div style={{ fontSize: 19, lineHeight: 1.4 }}><b style={{ fontWeight: 600 }}>Marta López</b> ha respondido en INC-0062 y lo tiene en curso.</div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ---------------- 5. Incidente masivo ---------------- */
const PEOPLE = ['LG', 'CM', 'AT', 'MS', 'EV', 'JC', 'PL', 'RI', 'DT', 'SM', 'PN', 'IM'];
export const Incident: React.FC = () => {
  const f = useCurrentFrame();
  const n = Math.round(count(12, f, 16, 60));
  return (
    <AbsoluteFill>
      <Caption lines={[{ at: 0, kicker: 'Incidencias masivas', text: 'Doce avisos. Un solo problema.' }]} />
      <Panel style={{ position: 'absolute', right: 160, top: '50%', width: 860, padding: 44, transform: `translateY(-50%) ${appear(f, 0, 20).transform}`, opacity: appear(f, 0, 20).opacity, border: '1px solid rgba(236,91,80,.3)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, fontSize: 17, color: C.critica, fontWeight: 600, letterSpacing: '0.1em', textTransform: 'uppercase' }}>
          <span style={{ width: 13, height: 13, borderRadius: '50%', background: C.critica, boxShadow: `0 0 0 ${(f % 30) / 3}px rgba(236,91,80,${0.5 - (f % 30) / 60})` }} />
          IM-0004 · Incidente activo
        </div>
        <div style={{ fontSize: 42, fontWeight: 500, letterSpacing: '-0.03em', margin: '16px 0 30px' }}>No llegan correos externos</div>
        <div style={{ display: 'flex', alignItems: 'baseline', gap: 16 }}>
          <span style={{ fontSize: 120, fontWeight: 500, letterSpacing: '-0.05em', lineHeight: 1 }}>{n}</span>
          <span style={{ fontSize: 26, color: C.muted }}>personas afectadas</span>
        </div>
        <div style={{ display: 'flex', marginTop: 30 }}>
          {PEOPLE.slice(0, n).map((p, i) => (
            <span key={p} style={{ width: 54, height: 54, borderRadius: '50%', marginLeft: i ? -12 : 0, background: '#24262b', border: `2px solid #131417`, display: 'grid', placeItems: 'center', fontSize: 16, fontWeight: 600, color: '#c9ccd2' }}>{p}</span>
          ))}
        </div>
        <div style={{ ...appear(f, 80, 16, 10), marginTop: 30, fontSize: 20, color: C.muted }}>
          Prioridad elevada a <span style={{ color: C.critica }}>Crítica</span> · todos reciben la misma actualización
        </div>
      </Panel>
    </AbsoluteFill>
  );
};

/* ---------------- 6. Dashboard ---------------- */
const DAYS = [['L', 6, 5], ['M', 9, 7], ['X', 7, 8], ['J', 12, 9], ['V', 8, 10], ['S', 3, 4], ['D', 2, 3]] as const;
export const Dashboard: React.FC = () => {
  const f = useCurrentFrame();
  const kpis: [string, string, string][] = [
    ['Pendientes', `${Math.round(count(26, f, 10))}`, 'abiertos o en curso'],
    ['Dentro de plazo', `${Math.round(count(94, f, 14))} %`, 'tickets resueltos'],
    ['Tiempo medio', `${count(4.5, f, 18).toFixed(1).replace('.', ',')} h`, 'apertura a resolución'],
    ['Satisfacción', `${count(4.6, f, 22).toFixed(1).replace('.', ',')} / 5`, '38 valoraciones'],
  ];
  return (
    <AbsoluteFill>
      <Caption lines={[{ at: 0, kicker: 'Panel del responsable', text: 'Y tú lo ves todo, en tiempo real.' }]} />
      <div style={{ position: 'absolute', right: 120, top: 150, width: 1000, display: 'flex', flexDirection: 'column', gap: 20 }}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4,1fr)', gap: 20 }}>
          {kpis.map(([k, v, s], i) => (
            <Panel key={k} style={{ padding: '26px 26px', ...appear(f, 2 + i * 4, 18) }}>
              <div style={{ fontSize: 17, color: C.muted }}>{k}</div>
              <div style={{ fontSize: 50, fontWeight: 500, letterSpacing: '-0.04em', margin: '6px 0 2px', fontVariantNumeric: 'tabular-nums' }}>{v}</div>
              <div style={{ fontSize: 15, color: C.muted }}>{s}</div>
            </Panel>
          ))}
        </div>
        <Panel style={{ padding: '30px 34px', ...appear(f, 18, 20) }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div style={{ fontSize: 22, fontWeight: 500 }}>Actividad de los últimos 7 días</div>
            <div style={{ display: 'flex', gap: 22, fontSize: 17, color: C.muted }}>
              <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}><span style={{ width: 13, height: 13, borderRadius: 3, background: C.s1 }} />Abiertos</span>
              <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}><span style={{ width: 13, height: 13, borderRadius: 3, background: C.s2 }} />Resueltos</span>
            </div>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(7,1fr)', height: 300, alignItems: 'end', marginTop: 26, borderBottom: `1px solid ${C.line}` }}>
            {DAYS.map(([d, a, b], i) => (
              <div key={d} style={{ display: 'flex', gap: 4, justifyContent: 'center', alignItems: 'flex-end', height: '100%' }}>
                <div style={{ width: 30, borderRadius: '5px 5px 0 0', background: C.s1, height: `${(a / 12) * 100 * prog(f, 26 + i * 3, 26)}%` }} />
                <div style={{ width: 30, borderRadius: '5px 5px 0 0', background: C.s2, height: `${(b / 12) * 100 * prog(f, 30 + i * 3, 26)}%` }} />
              </div>
            ))}
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(7,1fr)', textAlign: 'center', fontSize: 16, color: C.muted, marginTop: 10 }}>
            {DAYS.map(([d]) => <span key={d}>{d}</span>)}
          </div>
        </Panel>
      </div>
    </AbsoluteFill>
  );
};

/* ---------------- 7. Cierre ---------------- */
export const Outro: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{ alignItems: 'center', justifyContent: 'center', textAlign: 'center' }}>
      <div style={appear(f, 4, 24)}><Mark size={150} /></div>
      <div style={{ ...appear(f, 22, 22), fontSize: 64, fontWeight: 500, letterSpacing: '-0.045em', marginTop: 26 }}>
        Abre tickets hablando.
      </div>
      <div style={{ ...appear(f, 40, 22), fontSize: 28, color: C.muted, marginTop: 16 }}>
        Sin formularios. Con IA. Con tu equipo.
      </div>
    </AbsoluteFill>
  );
};
