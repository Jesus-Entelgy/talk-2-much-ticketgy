import React from 'react';
import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from 'remotion';
import { loadFont } from '@remotion/google-fonts/Inter';

export const { fontFamily } = loadFont('normal', { weights: ['300', '400', '500', '600'], subsets: ['latin', 'latin-ext'] });

export const C = {
  bg: '#09090b',
  panel: 'rgba(19,20,23,.92)',
  line: 'rgba(255,255,255,.08)',
  ink: '#ededef',
  muted: '#8a8f98',
  dim: '#5f646c',
  metal: 'linear-gradient(180deg,#f4f5f7,#d3d6db)',
  gold: '#cfae6c',
  baja: '#7fbf75', media: '#d8b25a', alta: '#ea8a5c', critica: '#ec5b50',
  s1: '#5b9cf0', s2: '#f08a4b',
};

const ease = Easing.bezier(0.2, 0.8, 0.2, 1);
const clamp = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const;

export const prog = (f: number, start: number, dur = 18) =>
  interpolate(f, [start, start + dur], [0, 1], { ...clamp, easing: ease });

export const appear = (f: number, start: number, dur = 18, dy = 24): React.CSSProperties => {
  const p = prog(f, start, dur);
  return { opacity: p, transform: `translateY(${(1 - p) * dy}px)` };
};

export const typed = (text: string, f: number, start: number, end: number) =>
  text.slice(0, Math.round(interpolate(f, [start, end], [0, text.length], clamp)));

export const count = (to: number, f: number, start: number, dur = 40) =>
  to * prog(f, start, dur);

/* Fondo carbono: trama muy fina + luz cenital */
export const Carbon: React.FC = () => (
  <AbsoluteFill style={{ background: C.bg }}>
    <AbsoluteFill style={{
      backgroundImage: 'repeating-linear-gradient(45deg, rgba(255,255,255,.012) 0 4px, rgba(0,0,0,.08) 4px 8px)',
    }} />
    <AbsoluteFill style={{
      background: 'radial-gradient(ellipse 90% 70% at 50% -15%, rgba(190,200,215,.11), rgba(190,200,215,.025) 50%, transparent 75%)',
    }} />
  </AbsoluteFill>
);

/* Envoltorio de escena: entra y sale con fundido suave */
export const Scene: React.FC<{ dur: number; children: React.ReactNode }> = ({ dur, children }) => {
  const f = useCurrentFrame();
  const o = interpolate(f, [0, 12, dur - 12, dur], [0, 1, 1, 0], clamp);
  const s = interpolate(f, [0, dur], [1.015, 1], clamp);
  return (
    <AbsoluteFill style={{ fontFamily, color: C.ink, opacity: o, transform: `scale(${s})` }}>
      {children}
    </AbsoluteFill>
  );
};

export const Panel: React.FC<{ style?: React.CSSProperties; children: React.ReactNode }> = ({ style, children }) => (
  <div style={{
    background: C.panel, border: `1px solid ${C.line}`, borderRadius: 24,
    boxShadow: 'inset 0 1px 0 rgba(255,255,255,.05), 0 40px 80px -30px rgba(0,0,0,.8)',
    overflow: 'hidden', ...style,
  }}>{children}</div>
);

export const Mark: React.FC<{ size: number; shine?: number }> = ({ size, shine }) => {
  const base = 'linear-gradient(180deg,#ffffff 20%,#a9aeb6)';
  const glint = shine === undefined ? '' :
    `linear-gradient(100deg, rgba(255,255,255,0) ${shine - 10}%, rgba(255,255,255,1) ${shine}%, rgba(255,255,255,0) ${shine + 10}%), `;
  const clip: React.CSSProperties = { backgroundImage: glint + base, WebkitBackgroundClip: 'text', backgroundClip: 'text', color: 'transparent' };
  return (
    <span style={{ fontWeight: 600, fontSize: size, letterSpacing: '-0.04em', ...clip }}>
      ticket<span style={{ opacity: 0.5 }}>gy</span>
    </span>
  );
};

/* Titular lateral que cambia de frase */
export const Caption: React.FC<{ lines: { at: number; kicker: string; text: string }[] }> = ({ lines }) => {
  const f = useCurrentFrame();
  return (
    <div style={{ position: 'absolute', left: 120, top: 0, bottom: 0, width: 620, display: 'flex', alignItems: 'center' }}>
      {lines.map((l, i) => {
        const next = lines[i + 1]?.at ?? Infinity;
        const inP = prog(f, i ? l.at + 10 : l.at, 20);
        const outP = Number.isFinite(next) ? prog(f, next, 10) : 0;
        if (f < l.at || f > next + 10) return null;
        return (
          <div key={i} style={{ position: 'absolute', opacity: inP * (1 - outP), transform: `translateY(${(1 - inP) * 30 - outP * 20}px)` }}>
            <div style={{ fontSize: 22, color: C.muted, letterSpacing: '0.16em', textTransform: 'uppercase', marginBottom: 22 }}>{l.kicker}</div>
            <div style={{ fontSize: 76, fontWeight: 500, letterSpacing: '-0.045em', lineHeight: 1.04 }}>{l.text}</div>
          </div>
        );
      })}
    </div>
  );
};

export const Dot: React.FC<{ color: string; size?: number }> = ({ color, size = 12 }) => (
  <span style={{ width: size, height: size, borderRadius: '50%', background: color, display: 'inline-block', flex: 'none' }} />
);

export const Chip: React.FC<{ children: React.ReactNode; tone?: 'line' | 'late' | 'warn' | 'metal'; style?: React.CSSProperties }> = ({ children, tone = 'line', style }) => {
  const tones: Record<string, React.CSSProperties> = {
    line: { border: `1px solid ${C.line}`, color: C.muted },
    late: { background: C.critica, color: '#fff', fontWeight: 600 },
    warn: { border: '1px solid rgba(232,192,98,.35)', color: '#e8c062' },
    metal: { background: C.metal, color: '#0d0e10', fontWeight: 500 },
  };
  return <span style={{ fontSize: 17, padding: '5px 12px', borderRadius: 8, whiteSpace: 'nowrap', ...tones[tone], ...style }}>{children}</span>;
};
