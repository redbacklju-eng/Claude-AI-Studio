// Sound kit by role (BRAND.md). Sounds are picked per scene from what the moment does, not fixed per motion:
// a scene names the role plus a variant `n`, so the same beat type can sound different across a video and never
// repeats back to back. Which sounds each role holds is decided per video by installation/scripts/sfx-pick.sh
// (from the whole SFX library, ranked by earshot against brand/sfx-roles.json), and written to ./sfx-picks.ts.
import React from 'react';
import {Audio, Sequence, staticFile} from 'remotion';
import {FPS} from './theme';
import {SFX_PICKS} from './sfx-picks';

export type SfxRole = keyof typeof SFX_PICKS;

// file, playback volume, and the time of the audible peak (the sound is placed so the peak lands on the beat)
type Snd = {readonly file: string; readonly vol: number; readonly apex?: number};
export const SFX_ROLES: Record<SfxRole, readonly Snd[]> = SFX_PICKS;

export const Sfx: React.FC<{at: number; role: SfxRole; n?: number; gain?: number}> = ({at, role, n = 0, gain = 1}) => {
  const pool = (SFX_ROLES as Record<string, readonly Snd[] | undefined>)[role];
  if (!pool || !pool.length) return null;
  const s = pool[n % pool.length];
  return (
    <Sequence from={Math.max(0, at - Math.round((s.apex ?? 0) * FPS))} durationInFrames={45}>
      <Audio src={staticFile(`sfx/${s.file}`)} volume={s.vol * gain} />
    </Sequence>
  );
};
