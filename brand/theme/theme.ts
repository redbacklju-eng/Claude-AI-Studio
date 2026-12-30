import {continueRender, delayRender, staticFile} from 'remotion';

// Brand basics (BRAND.md). Values the brand sheet has not decided yet are left empty on purpose:
// fill them in during step 3 ("브랜드 시트 만들기"), never guess them.
export const FPS = 30;

// Point colour: decided in the brand sheet. Empty until then.
export const POINT = '';

// Fonts available in public/ (installation/fonts, all OFL). The brand sheet picks one; until then FONT is empty
// and text falls back to the system sans-serif.
export const FONTS = {
  wanted: 'Wanted Sans',
  pretendard: 'Pretendard',
  suit: 'SUIT',
};
export const FONT_CHOICE = ''; // e.g. FONTS.wanted, set in the brand sheet
export const FONT = FONT_CHOICE ? `"${FONT_CHOICE}", sans-serif` : 'sans-serif';

const fontHandle = delayRender('fonts');
Promise.all(
  [
    [FONTS.wanted, 'WantedSansVariable.woff2'],
    [FONTS.pretendard, 'PretendardVariable.woff2'],
    [FONTS.suit, 'SUIT-Variable.woff2'],
  ].map(([family, file]) =>
    new FontFace(family, `url(${staticFile(file)})`, {weight: '100 900'}).load().then((f) => document.fonts.add(f)),
  ),
).then(() => continueRender(fontHandle));

// Ending hold: an element still on screen at the film's last frame never plays its exit.
export const HOLD = Number.MAX_SAFE_INTEGER;

// Source-time timeline: a list of [start, end] seconds cut from the take
export type Seg = [number, number];
export const segLengths = (segs: Seg[]) => segs.map(([a, b]) => Math.round((b - a) * FPS));
export const totalFrames = (segs: Seg[]) => segLengths(segs).reduce((a, b) => a + b, 0);
export const at = (segs: Seg[], t: number) => {
  let acc = 0;
  for (const [a, b] of segs) {
    const len = Math.round((b - a) * FPS);
    if (t >= a - 0.001 && t <= b + 0.001) return acc + Math.round((t - a) * FPS);
    acc += len;
  }
  throw new Error(`source time ${t}s is outside the cut`);
};
