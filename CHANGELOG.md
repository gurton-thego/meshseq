# Changelog

meshseq follows "pre-1.0 may change": until 1.0, changes that break existing strings are allowed but are listed here.
At 1.0, codec revision 4 is frozen; after that, new features arrive only as extension blocks that older decoders skip.

## 0.7.0

Nothing breaks: every 0.6.0 string decodes and plays the same.
- Extension 5, pickup: for tunes that start partway into a bar. One byte says how many steps come before the first
  bar line (3 bytes in all, only when used). Everything is stored from where the music starts, so playback doesn't
  change; editors and MIDI export use it to put the bars in the right place. `storedOf` / `musicalOf` (and
  meshseq.py's `stored_of` / `musical_of`) convert between bar-aligned songs and stored ones.
- The editor: a ▼ start marker on the bar strip sets the pickup; the bar before it is bar 0. MIDI import sets it for
  files whose music starts partway into the first bar, and MIDI export starts the music that far into the first bar.
- The editor: the pitch range follows the notes (the range dropdown is gone; an empty voice shows the whole keyboard,
  narrowing to 29 semitones as notes go in); the song settings' transpose moves the whole voice, and ▲ ▼ ◀ ▶ in the
  selection bar move the selected stretch in pitch or time; play and listen buttons show ▶ / ■; share links open with an empty editor;
  the preview box has a clear button; clear all and loading a demo also clear an imported file's track pickers.
- Test vectors: two pickup vectors (`pickup` in their expectations).
- Tests: `check_vectors.py` no longer rewrites `test-vectors.json` before checking (it imported `make_vectors.py`,
  which regenerated the file from the code under test, so the Python check couldn't fail). Run `make_vectors.py` to
  regenerate on purpose.
- Reference synth, headroom: a song is measured before it plays (rendered silently, faster than real time) and turned
  down by one fixed gain just enough that its loudest moment stays below the soft clip. Fast runs on ringing instruments
  (vibraphone, pianos) piled up past it and crackled; traveler spent 1.5% of its samples in the clip, now 0%. Never a
  boost and never a compressor. `sq1-player.js`: `await SQ1.fit(out, song)` before `play` (also `SQ1.headroom`,
  `SQ1.peakOf`).
- The editor, redesigned as a small workstation: a one-row transport (play, position, tempo, grid, time, metronome,
  loop range, loop for recipient, characters left, demos, import, clear all); track rows on the left (instrument,
  solo, mute, level, transpose) in place of the voice tabs and mixer; the timeline on the right with the drums under
  the notes on the same timeline; rounded-square keys, lamp toggles, line icons and a mono typeface; themed scrollbars.
- The editor's drums are written as they play and the patterns and running order are worked out from them (whichever
  cut of 1–4 bars gives the shortest text), so there's no pattern or running-order editing any more. The letters strip
  above the drums shows the result and is the drums' selection strip (copy, cut, paste, delete, duplicate, ◀ ▶).
  "All tracks" selections take the drums along. Rave cave's demo text got 15 characters shorter.
- The editor: duplicate works on the selection; a keys drawer (drums | keys, or k) enters notes at the cursor in the
  piano roll, played from the screen or the computer keyboard; the separate keyboard view is now the phone's.
- The editor on phones: a bottom bar (play, position, characters left, copy) over four tabs (notes, drums, tracks,
  song); the keyboard first in the notes tab, with voice chips; the preview as one row.
- The preview: a share link floats it over the dimmed editor, with "or start a blank project"; on a desktop its
  other controls appear once something's pasted, so the hint fits.

## 0.6.0

Nothing breaks: every 0.5.0 string decodes and plays the same.
- Header bit 7 (was reserved) is the loop flag: the sequence should repeat until stopped. Costs nothing; players that
  ignore it play the sequence once, and players may cap it. meshseq.py: `--loop`. The editor: "loop for recipient".
  That was the last spare header bit; anything new from here on is an extension block.
- Reference synth, clicks fixed:
  - In Firefox-based browsers, instruments whose tone brightens and then darkens quickly at the start of a note (the
    pianos, harp, guitars, basses, trumpet and others) clicked, because Firefox moves a filter in steps. Those quick, unresonant
    sweeps are now a fade between two fixed filters, which is smooth everywhere and sounds the same. Slow or resonant
    sweeps still move the filter.
  - Each voice starts at its own point in the waveform, so voices playing the same note at once no longer double up and
    click on sharp attacks.
- The editor: "show other voices" shows the other voices faded behind the one being edited, for building chords across
  voices; the mixer's channel dots light up as each channel plays; the preview box has a clear button; clear all and
  loading a demo also clear an imported file's track pickers; the "how a sequence is packed" section covers extensions
  3 and 4 and the loop flag. New rave cave and special effect demos.
- Test vectors: a loop-flag vector (`loop: true` in its expectation); the demo vectors follow the new demos.

## 0.5.0

Nothing breaks: every 0.4.0 string decodes and plays the same.
- Extension 3, levels: a voice or the drums can play 2–30 dB below full (1 byte per part turned down, plus 2 for the block).
- Extension 4, soft drum hits: any hit can play 10 dB softer. Ghost notes and fills that build up; players without it play every hit full.
- Decoders apply soft hits after reading every block, so blocks may come in any order (a new test vector checks this).
- The editor: a level row in the mixer; drum steps cycle off → full → soft. MIDI export writes soft hits at velocity 71 and levels as
  CC7; MIDI import turns velocity into soft hits and levels (the composer and meshseq.py agree).
- Test vectors: drum hits are now `[step, sound, soft]`, voices and drums list a `level` when turned down, patterns list their
  soft hits; four new vectors.

## 0.4.0 (first public version)

- Codec revision 4: header with tempo, grid and an optional bar length; up to two core voices with repeats and ties; a looping
  drum pattern of 1–4 bars; extension blocks.
- Extension 1, drum arrangement: up to 7 more patterns and a running order.
- Extension 2, more voices: voices 3–10.
- Text form `sq1:` + basE91, with cleanup of phone-keyboard punctuation before decoding.
- Reference player `site/sq1-player.js` (decoder, encoder, 128-instrument synth), the demo page, `tools/meshseq.py`,
  and `test-vectors.json`.
- Revisions 1–3 were private, pre-release layouts and are not supported.
