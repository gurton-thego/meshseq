# Changelog

meshseq follows "pre-1.0 may change": until 1.0, changes that break existing strings are allowed but are listed here.
At 1.0, codec revision 4 is frozen; after that, new features arrive only as extension blocks that older decoders skip.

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
