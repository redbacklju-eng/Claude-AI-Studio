#!/usr/bin/env node
// Word-level transcript: mp4 in, JSON [{ text, startMs, endMs }] out.
// Uses the shared whisper-cli, ffmpeg and model listed in installation/paths.json.
//
// Usage: node installation/scripts/transcribe.mjs <input.mp4> <output.words.json> [--lang ko]
//   --lang defaults to "ko"; pass "en" (or "auto") for other languages.

import {execFileSync} from 'node:child_process';
import {mkdtempSync, readFileSync, rmSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const installDir = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const paths = JSON.parse(readFileSync(join(installDir, 'paths.json'), 'utf8'));
const local = (p) => (p.startsWith('/') ? p : join(installDir, p));

const args = process.argv.slice(2);
const langIdx = args.indexOf('--lang');
const lang = langIdx >= 0 ? args.splice(langIdx, 2)[1] : 'ko';
const [input, output] = args;
if (!input || !output) {
  console.error('Usage: node installation/scripts/transcribe.mjs <input.mp4> <output.words.json> [--lang ko]');
  process.exit(1);
}

const tmp = mkdtempSync(join(tmpdir(), 'transcribe-'));
try {
  const wav = join(tmp, 'audio.wav');
  execFileSync(paths.ffmpeg, ['-v', 'error', '-y', '-i', input, '-vn', '-ar', '16000', '-ac', '1', '-c:a', 'pcm_s16le', wav]);

  // DTW token times are far closer to the spoken onsets than the segment offsets
  // (Korean test: mean error 71ms vs 395ms). The preset must match the large-v3 model; DTW needs -nfa.
  const prefix = join(tmp, 'out');
  execFileSync(
    paths.whisper,
    ['-m', local(paths.model), '-f', wav, '-l', lang, '-ml', '1', '-sow', '-dtw', 'large.v3', '-nfa', '-ojf', '-of', prefix, '--no-prints'],
    {stdio: ['ignore', 'ignore', 'ignore']},
  );

  const {transcription} = JSON.parse(readFileSync(`${prefix}.json`, 'utf8'));
  // Whisper emits standalone punctuation as words; keep only items with a letter or digit.
  const words = transcription
    .map((w) => {
      const dtw = (w.tokens ?? []).filter((t) => !t.text.startsWith('[_') && t.t_dtw >= 0);
      const startMs = dtw.length ? dtw[0].t_dtw * 10 : w.offsets.from;
      return {text: w.text.trim(), startMs, endMs: Math.max(w.offsets.to, startMs + 40)};
    })
    .filter((w) => /[\p{L}\p{N}]/u.test(w.text));
  // A word ends no later than the next one starts (whisper pads sentence-final words).
  for (let i = 0; i < words.length - 1; i++) {
    words[i].endMs = Math.max(words[i].startMs + 40, Math.min(words[i].endMs, words[i + 1].startMs));
  }

  writeFileSync(output, JSON.stringify(words, null, 2) + '\n');
  console.log(`${words.length} words -> ${output}`);
} finally {
  rmSync(tmp, {recursive: true, force: true});
}
