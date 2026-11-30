# Changelog

meshseq follows "pre-1.0 may change": until 1.0, changes that break existing strings are allowed but are listed here.
At 1.0, codec revision 4 is frozen; after that, new features arrive only as extension blocks that older decoders skip.

## 0.4.0 (first public version)

- Codec revision 4: header with tempo, grid and an optional bar length; up to two core voices with repeats and ties; a looping
  drum pattern of 1–4 bars; extension blocks.
- Extension 1, drum arrangement: up to 7 more patterns and a running order.
- Extension 2, more voices: voices 3–10.
- Text form `sq1:` + basE91, with cleanup of phone-keyboard punctuation before decoding.
- Reference player `site/sq1-player.js` (decoder, encoder, 128-instrument synth), the demo page, `tools/meshseq.py`,
  and `test-vectors.json`.
- Revisions 1–3 were private, pre-release layouts and are not supported.
