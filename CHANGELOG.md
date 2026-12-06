# Changelog

meshseq follows "pre-1.0 may change": until 1.0, changes that break existing strings are allowed but are listed here.
At 1.0, codec revision 4 is frozen; after that, new features arrive only as extension blocks that older decoders skip.

## 0.8.1 (2026-12-06)

The format is unchanged: every sequence encodes and decodes exactly as in 0.8.0, and the test vectors are the same.

- Docs: the datagram's permanent data type is described as open; the envelope's last byte is called the format
  byte. `meshseq-datagram.py listen` listens on 0xFFFF only (`--data-type` for another).
- Player: busy songs no longer stutter partway through on phones. Each note's synthesized waveform was shared across
  every note, which kept finished notes connected in the audio graph in Chromium-based browsers, so the work grew the
  longer a song played (about nine times over by a minute in). Each note now gets its own waveform, and finished notes
  and metronome clicks are disconnected. The sound is unchanged.
- Player: playback renders ahead, like the editor: `SQ1.play` renders each pass a second at a time in an
  `OfflineAudioContext`, about 1.5 s before it plays, and plays it as finished audio (a stem per voice and one for the
  drums). The opening of a pass, and any chunk the device couldn't render in time, are synthesized live.
  `SQ1.play(ctx, song, out, when, { live: true })` synthesizes everything live, as before. Start a looping pass a
  couple of seconds early (the README's example now does).
- Player: drum hits set their starting pitch and level outright, not only from the moment they start. A hit that
  started partway through one of the audio engine's 128-sample blocks could otherwise run at the default (a kick at
  440 Hz, a gain of 1) for up to 3 ms.
- Editor: playback renders ahead. Notes and drum hits are rendered a second at a time, off the real-time audio path,
  and played back as finished audio (a stem per voice and one for the drums, so mute, solo and levels still act at
  once). Very busy songs (six voices of 16ths, 32nds at 240 bpm) no longer hiccup on phones. The first moments of a
  song are still synthesized live, so it starts at once.
- Editor: on iPhone, after the phone was locked or another app took the audio, playback could run with no sound until
  the page was reloaded. A context left idle while the page was hidden is now replaced at the next play.
- Editor: the rhythm presets are on. 21 rhythms on the drums track, each two bars with a one-bar fill: rock, 16 beat,
  disco, funk, ballad, country, march, reggae, bossa nova, samba, rhumba, beguine, cha-cha and tango in 4/4; shuffle,
  swing and slow rock on a triplet grid; waltz and jazz waltz in 3/4, a 6/8 ballad and a 2/4 polka. Rhythms that don't
  fit the song's time or grid are greyed out with the reason.
- Editor: an end marker on the bar strip, beside the start marker. Dragged past the last note it adds silence at the
  end (a trailing rest in voice 1 and silent drum slots), for an even loop; it never cuts anything off.
- Editor: an overview strip above the timeline shows the whole song, with a box for what's in view; click or drag it
  to move along. On a phone it shows on the drums tab too.
- Editor: duplicate copies the selection over the stretch right after it instead of pushing everything later along;
  ctrl+d (cmd+d) does it from the keyboard.
- Editor: double-click (or double-tap) a lettered block on the drums' pattern strip to select that slot.
- Editor: in Firefox-based browsers that draw the scrollbar over the page (Floorp, Firefox on Linux and macOS), the
  timeline's scrollbar no longer covers the crash row.
- Editor: the encoded sequence is one box again: the `sq1:` text is what a sender copies however the song travels (an
  app that plays sq1 sends one too long for a text message as a datagram). A line under it says where it can go: any
  app (green), only apps that play sq1 (amber), or nowhere (red). The datagram's hex and the sender name move to a
  folded "for developers" section.
- Editor: the count reads as one phrase: the number sits level with the line that finishes it ("105 characters left",
  "63 datagram bytes left"), and the line under it says of what ("of 130", "⚠ over the 130 text limit" in amber).

## 0.8.0 (2026-12-04)

No changes to the codec: every 0.7 string decodes and plays as before.

- Datagrams travel inside an envelope laid out like MCO Advanced's: sender name length, sender name, `0x44` (the
  format byte: sq1, revision 4), then the sq1 bytes. Data type 0xFFFF while testing. The size limit
  covers the envelope, so the song's room depends on the name (158 bytes for "bob", 149 for 12 characters). The
  editor takes a sender name below the hex view (else assumes 12 characters); meshseq.py gains `--name` and
  `wrap_datagram` / `unwrap_datagram`; meshseq-datagram.py sends under the node's name and shows the sender's.
- Editor: the encoded sequence shows both forms as tabs, text message and channel datagram, each with a lamp for
  whether it fits; copy takes the tab showing (the datagram's bytes copy as hex).
- Editor: trim start, trim end and crop to selection. They follow the selection's scope: with all tracks they cut the
  whole song, and what's left keeps its place in the bar (a part bar left at the start becomes a pickup); with one voice
  or the drums they clear that track outside the cursor or selection and move nothing.
- Editor: a "follow" switch in the transport: off, the timeline stays put while playing.
- Editor: with loop on, play starts at the cursor when it's inside the bar range (it always started at the range's first
  bar); the readout counts bar.beat while playing, and on a phone it keeps its width so undo and redo hold still.
- Editor: clean up also removes an empty voice 1, so notes left in voice 2 alone move up to voice 1.
- Editor: a new blob: asleep at rest (snoring when the mouse is over it), singing while playing; it faces the other way on
  the shared-link card.
- Spec: a "datagram form" section: the sq1 bytes unchanged in a MeshCore channel datagram, and when to send which form. The editor counts datagram bytes (amber) once a sequence is
  too long for a text message but still fits a datagram; meshseq.py gains `--datagram` to fit an import to 163 bytes.
- `tools/meshseq-datagram.py`: sends a sequence as a channel datagram (data type 0xFFFF) through a companion radio, and
  listens for sq1 datagrams and `sq1:` text, printing each with a link that plays it. For over-the-air tests.
- The datagram limit is 163 bytes, not the firmware's 165: meshcore_py refuses more than 163.
- Editor (hidden until the patterns are finished): rhythm presets on the drums track, like an old home organ's rhythm buttons (rock, disco, bossa nova,
  waltz, swing and more), with an optional fill-in every 4 or 8 bars. A rhythm fills the whole song, or the drums'
  selection; a song with no notes yet takes the rhythm's time and grid. Drum slots read "lo blk" and "hi blk".
- Kit slots 5 and 6 are now "low block" and "high block", and MIDI export writes them as GM 77 and 76 (low and
  high wood block) instead of 45 and 50 (toms), closer to how they sound here. Editor, player and Python tool alike;
  the bytes are unchanged. Test vectors regenerated for the new names.
- Editor: on load the preview bar glows green and offers a paste button that reads the clipboard and plays.
- Editor: wider, easier-to-grab scrollbars on desktop.
- Editor: any voice but voice 1 can be removed, and a "clean up" button next to + voice removes the voices that
  have no notes. On a phone, undo and redo sit in the bottom bar on every tab.
- Editor: the bytes lane moved up, between the notes and the drums, as a sunken strip of square-cornered hex blocks
  marked with the edited voice's colour.
- Editor: space plays and stops from anywhere except a text box: a focused button, menu, checkbox or number box no
  longer takes it. Light mode is two steps softer, keeping pure white for text.
- The editor's MIDI import picks the grid: it tries each one and starts on the coarsest that keeps every note in place
  (a file with 32nd notes no longer loses half of them on a 16th grid). A grid menu next to the track pickers shows
  what each grid would merge or shift and what it costs in characters. The import options fold to one line, or close
  when you're done with the file.
- Fixed: importing a long piece on a fine grid could silently fail (the editor kept what it had, though the import bar
  said it worked): the editor cut the piece at its 4096-step limit partway through a bar, which left the drums no way
  to fit. Long pieces are now cut at the last whole bar that fits; the grid menu says "too long: the last N bars don't
  fit" instead of counting them as merged notes, and the automatic pick prefers grids that hold the whole piece. An
  import the editor refuses now says why, in red.
- The import's voice menus name each part by its track name (when the file has several tracks) and its instrument,
  with the channel only where two would read the same (and a track named after its instrument shown once), instead
  of track and channel numbers. The import options are laid out as labelled rows (grid, voices, drums), each voice's
  menu edged in its colour.
- Fixed: play could take a minute or more to start on a long imported piece (the headroom measurement rendered it in one
  go). It now measures in slices and starts after the first, a fraction of a second; a louder slice later glides the
  level down.
- meshseq.py: `--grid auto` is the new default and picks the grid the same way (same file and picks, same grid as the
  editor), printing what coarser grids would merge or shift. `--grid 4` and other numbers still force a grid.
- meshseq.py cuts imported drums the way the editor does since 0.7.0 (written out as they play, then the patterns and
  running order that give the shortest text), so the same file and picks give the same bytes from both again; often a
  few characters shorter. Cutting bars to fit the limit re-cuts the drums too.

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
