import React from 'react';
import { AbsoluteFill, Composition, Sequence } from 'remotion';
import { Carbon, Scene } from './ui';
import { Chat, Dashboard, Incident, Intro, Outro, Problem, Tech } from './scenes';

const SCENES: [React.FC, number][] = [
  [Intro, 100],
  [Problem, 120],
  [Chat, 360],
  [Tech, 230],
  [Incident, 130],
  [Dashboard, 160],
  [Outro, 120],
];
const OVERLAP = 10; // fundido cruzado entre escenas
const TOTAL = SCENES.reduce((a, [, d]) => a + d, 0) - OVERLAP * (SCENES.length - 1);

const Promo: React.FC = () => {
  let from = 0;
  return (
    <AbsoluteFill>
      <Carbon />
      {SCENES.map(([S, dur], i) => {
        const seq = (
          <Sequence key={i} from={from} durationInFrames={dur}>
            <Scene dur={dur}><S /></Scene>
          </Sequence>
        );
        from += dur - OVERLAP;
        return seq;
      })}
    </AbsoluteFill>
  );
};

export const RemotionRoot: React.FC = () => (
  <Composition id="Promo" component={Promo} durationInFrames={TOTAL} fps={30} width={1920} height={1080} />
);
