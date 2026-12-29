# Changelog

Since 1.0, codec revision 4 is frozen: a string that decodes today decodes the same in every later release, and new
features arrive only as extension blocks that older decoders skip. Before 1.0, changes that broke existing strings were
allowed, and are listed below.

## 1.1.1 (2026-12-29)

The Python synth now sounds like the editor, and a clap bug is fixed. The format, the test vectors and the player's API
are unchanged.

sq1-player.js and the editor
- Some claps were cut short: at certain moments in a song, a rounding error made a clap's tail start at 15% of its
  level. Every clap now rings out in full, in playback and in .wav exports.
- `SQ1.VERSION` is 1.1.1; pin the player with `@v1.1.1`.

meshseq.py
- `render` now sounds like the editor: it plays sq1-player.js's 128 instruments, in place of 16 simple waveforms. It
  runs at 44100 Hz (was 22050; `--rate` changes it), and notes and cymbals at the end ring out in full.
- `render_audio` returns an `array` of floats instead of a list, and takes a `should_stop` function to end a long
  render early.

## 1.1.0 (2026-12-28)

Vibrato, imports of game music and tracker files, live recording, saved tunes, and a lot of accessibility work in the
editor. Codec revision 4 is unchanged: every string and datagram 1.0.0 reads, 1.1.0 reads the same, and players from 1.0
play 1.1 strings sans vibrato. The reference synth's instruments, drums and levels are unchanged too; a port of it needs
only vibrato added.

Format
- Vibrato, extension type 11: per-voice vibrato depth, rate and delay. When used, it replaces the instrument's native
  vibrato. It uses 4 bytes for the first voice or chord group, and 2 bytes for each additional one. sq1-player.js,
  meshseq.py and the editor read, write and play it; MIDI export assigns it to the modulation wheel.
- Six new test vectors. The 55 from 1.0 are unchanged, except that the "traveler" demo now has vibrato.
- The README and spec no longer tie sq1 to LoRa or to one app: the format is the same in any message. The spec lists
  message budgets for MeshCore channels, direct messages and rooms, and for Meshtastic.

sq1-player.js
- Plays vibrato. `SQ1.VIB_DEPTHS` lists the depths, and a decoded part has `vib` when its voice uses it.
- `SQ1.VERSION` is 1.1.0; pin the player with `@v1.1.0`.

Editor: imports (experimental)
- Import reads game music and tracker files as well as .mid. Tempo, bars, drums, and which notes belong to which
  instrument are partly guessed, so some songs need fixing by hand afterwards. Vibrato in the file comes in as a steady
  note.
  - .vgm and .vgz (logs of a sound chip): SN76489, YM2612, YM2151, YM2203, YM2608, YM2610 and YM2610B, YM2413, YM3526,
    Y8950, YM3812, YMF262, YMF278B, AY-3-8910, Konami SCC, K054539 and K053260, NES (with the Famicom Disk System), Game
    Boy, HuC6280, OKI MSM6258 and MSM6295, YMZ280B, Namco C140, C219 and C352, SegaPCM, Sega MultiPCM, Ricoh RF5C68 and
    RF5C164, Capcom QSound, Seta X1-010 and Irem GA20.
  - .nsf and .nsfe (NES), with DPCM samples and FDS, MMC5, Namco 163, VRC6, VRC7 and Sunsoft 5B sound. The import panel
    adds a track picker.
  - .gbs (Game Boy), with the same track picker.
  - .spc (SNES).
  - .mod, .s3m, .xm and .it (trackers), AdLib .s3m files included.
- For chip logs the import works out the tempo, time signature, downbeat and swing, follows small tempo changes, turns
  fast arpeggios into chord lanes with the chip arp, and leaves out a channel that only echoes another.
- The patch panel lists every sound in the file and where it went. Any of them can move to another drum lane, be split
  between two lanes by pitch or length, become notes for the voices, or be left out. Clicking a name lights up its
  notes.
- Levels: each part's level comes from how loud its notes are against the loudest part.
- Drums: the patterns are picked to cover the whole song, with kicks and snares counting double against closed hi-hats,
  and the pattern length (1, 2 or 4 bars) is the one that matches the most of the song. This behavior is added to .mid
  import as well. A file imported in 1.0 can come out with different patterns.

Editor: playing and writing
- Recording: "record" (or shift+r) in the keys drawer (or new drums drawer) plays the sequence from the cursor's bar
  after a count-in and writes what's played on the keys or pads into the track being edited. Shift-click on a drum pad
  produces a soft hit. The take runs until stopped, or loops 1, 2, 4 or 8 bars and adds notes each time around. "Snap
  to" sets a while-recording quantize value. Record takes can run at 100%, 75%, or 50% speed. Drum pads record live, or
  add and remove hits at the cursor. Recording and pads are available in the mobile version, in the notes and drums
  tabs, respectively.
- Vibrato: settings for depth, rate and delay in a voice's parameters.
- Tap tempo: "tap" button (or shift+t) sets the tempo from three or more taps (each tap is considered a quarter note).
- Scale: marks a selected scale's notes on the roll and keys (11 scales, any root). Toggling "new notes" under "force
  into scale" pushes newly drawn notes into notes within the selected scale, and turns off keys outside it. "apply to
  selected" moves the selected notes to the nearest ones in the scale. Scale information is not carried in the sq1: text
  string.
- Quantize: snaps the selected notes' beginnings, ends or both to a selected coarser grid.
- Tunes: a library of saved sequences, saved in-browser ("tunes" button or ctrl+s). "back up" writes them all to one
  text file, and "load" adds the tunes from a text file to the browser's existing saved sequences.
- Message budget: a menu picks what a sequence has to fit: MeshCore channel (130, default), direct message (156) or room
  (150), Meshtastic (200), or a number of your own. The user's selection or custom value persists in the browser memory.
- Rhythm presets have a default tempo. This is applied only when a preset is selected in an otherwise empty composition.

Editor: smaller changes
- A second play button floats in the corner while the one at the top is scrolled out of view.
- "all tracks to full" brings every track's level to maximum, and the "all voices" picker assigns the same instrument to
  all voices.
- "to voice 1" is now a swap menu: any two voices can trade places.
- "boost selected" in the drums' settings turns the selection's soft hits into full ones.
- Right-clicking a drum cell cycles the states in reverse: off, soft, full, off.
- Muted voices, and those left out by a solo, show their notes hollow and dimmer on the piano roll. Mute and solo stay
  with their track when voices move, and through undo.
- An edit stopped by a limit says so: the status line turns red and the button flashes with the reason.
- Trimming or cropping toggles looping off and resets the begin/end points back to encompass the entire composition.
- Arp, glide, swing and the message no longer say how many bytes they cost. All changes to the sequence's byte count are
  shown in the change feed beside the total count.
- Triplet grids are named 1/8t, 1/16t and 1/32t, a bar that is both 3/4 and 6/8 is named "3/4 · 6/8", and "let it hold
  chords" is now "enable chords".
- The names of held notes under an arp's run are readable in every theme. The piano roll's selection strip is now styled
  with a texture to differentiate it from the track overview.
- "+" is now above "−" in the key drawer's octave shifter.
- The header fits on two lines.

Editor: accessibility
- Keyboard: the drum grid can be filled in from the keyboard, the piano roll and the drums are both in the tab order,
  and skip links lead to each. Space ticks a focused checkbox instead of playing. Hover blurbs also show on keyboard
  focus.
- "letter keys" in the list of all commands turns off the single-letter shortcuts, for voice control or a screen reader.
- Screen readers hear the position on the roll and each drum cell, and the results of recording, tapping, saving and the
  message budget.
- Contrast: all text reaches WCAG AA (4.5:1) in the light theme, and the borders of controls 3:1 in both themes. The
  page follows the system's "more contrast" setting and Windows High Contrast (forced colors).
- Nothing depends on color alone: toggles show on and off by shape, scale notes carry dots, vibrato a wavy line, and the
  open tune is marked in words.
- Motion and sound: with reduced motion the metronome lamp dims gently instead of going still. The recording count-in is
  a large beat number as well as an audible click.

meshseq.py
- `--vibrato`, with `--vibrato-depth`, `--vibrato-rate` and `--vibrato-delay`. Decoding, MIDI export and `render` handle
  it too. Game music and tracker files import only in the editor.
- Drum patterns are picked as the editor's import picks them, and `--split` takes as the bass the lowest part that plays
  enough to be a line. The same imported MIDI file can produce a different string than 1.0 did.
- Triplet grids are named 1/8t, 1/16t and 1/32t in its messages.

## 1.0.0 (2026-12-10)

The format is final. Codec revision 4 is frozen, `sq1:` is the permanent prefix, and 0x0180 datagrams are unchanged
from 0.11.0: every string and datagram that 0.11.0 reads, 1.0.0 reads the same. The reference synth's recipes and
levels are unchanged from 0.11.0, so a port of them still matches. What's new is in the editor, meshseq.py's drums and
a drop-in player page for apps.

Format
- Frozen: revision 4 as in 0.11.0, with no changes to the bytes. SPEC.md, sq1-player.js and meshseq.py drop
  "experimental".
- `SQ1.VERSION` and meshseq.py's `__version__` say 1.0.0; pin the player with `@v1.0.0`.

Editor
- The header links to the GitHub repository ("source, spec and releases on github"), and the "experimental" line now
  says the format is stable.
- Clicking an empty spot on the piano roll adds a note one grid step long; dragging still makes it longer. Right-click
  (a long press on a phone) adds a note as long as the last one drawn, resized or entered from the keyboard.
- With several notes selected, dragging one of them moves them all, and dragging one's end changes every length by
  the same amount. The selection moves with them.
- Step 0 can be clicked: the start and end markers grab only from the top of the bar strip, and clicking one without
  dragging sets the cursor there.
- The recipient settings (the message and loop for recipient) open as a card under their button, like the swing card.
  With the card closed, a message and the loop show as small badges on the button, so the transport stays one line.
- A one-voice sequence opens with just voice 1, not an empty voice 2.
- The swing slider shows just its percentage, at a fixed width, so it doesn't jitter while you drag it.
- A line above the voice and clean up buttons.
- 15 more rhythms, 36 in all: reggaeton, techno, electro, baltimore club, boogie, drum n bass, ebm, freestyle, motorik,
  punk, 3rd wave and surf in 4/4; house (swing 60 on 16ths) and new jack swing (swing on 16ths); and trap on a 1/16
  triplet grid. The menu lists them A to Z within each time and feel.

meshseq.py
- `render` plays the drums with the reference synth's recipes, worked out sample by sample, so they sound the same as
  in sq1-player.js (the clap had come out close to a snare).

Player
- `site/sq1-embed.html`: a drop-in player page for apps. Bundled beside sq1-player.js and loaded in a hidden web view,
  it plays an `sq1:` string, a chat message or a datagram from one call (`sq1.play`, `sq1.playDatagram`, `sq1.stop`),
  with headroom and looping handled, works offline, and reports back through Android, iOS, Flutter or React Native
  bridges. The README has Android and iOS code.

Docs
- README and SPEC.md point every app at sq1-player.js, in a hidden web view for native apps, and say not to port
  meshseq.py's renderer as an app's synth.
- README: says the format is stable, and invites experiments in extension block types 128-254.

## 0.11.0 (2026-12-08)

A hardening release before 1.0, decoders refuse more of what only damage or a
mistake produces, players get hard limits, and datagrams carry a send time. Every string the editor or meshseq.py has
written still decodes the same, unless it breaks a new rule below (an empty sequence, or one over 10 minutes).
Also: two new demos, a WAV renderer in meshseq.py, track reordering, bottom-note import and pinned player URLs.

### Format
- Datagrams: a 4-byte send time (Unix seconds, little-endian) now follows the format byte. MeshCore drops a packet it
  has recently seen, and channel encryption is deterministic, so without it the same song sent twice by the same name
  vanished the second time. The song's room shrinks by 4 bytes (154 for "bob"). **0.10 datagrams don't read as 0.11
  ones, nor the reverse;** text is unchanged.
- Datagram envelopes: a canonical name length, at most 64 bytes; a format byte whose revision differs from the body's
  is damage; another format's byte means "not sq1" (show a placeholder). Names are shown cleaned like a message, cut to
  32 characters. Receivers take only 0x0180: 0xFFFF is no longer accepted.
- Text: must be canonical basE91 (the bytes encode back to the same text), so a stray full stop or a cut-off copy fails
  instead of quietly changing the bytes. `sq1:` is the permanent prefix.
- Chat messages: a sequence starts with `sq1:` at the message start or after whitespace and runs to the next
  whitespace; one that doesn't decode is tried once more without a trailing `. , ) ! ? : "`.
- Decoders reject: bytes after a core-only sequence, a known block type twice, more than 7 extra drum patterns, a
  sequence with nothing to play, and one longer than 10 minutes.
- Fast arp: steps under 10 ms play as 10.
- Loops: a pass under 1 second isn't looped, even with the loop bit; encoders don't set it on one.
- Message: U+FEFF is dropped and "trimmed" is defined (JS and Python disagreed on a leading U+FEFF).

### Player (sq1-player.js)
- `SQ1.VERSION` ("0.11.0"). Apps should load a pinned copy of a release from jsDelivr
  (`cdn.jsdelivr.net/gh/gurton-thego/meshseq@v0.11.0/site/sq1-player.js`); the README shows how.
- New: `SQ1.textBytes`, `SQ1.findSequences`, `SQ1.wrapDatagram`, `SQ1.unwrapDatagram`, `SQ1.cleanName`,
  `SQ1.loops`, `SQ1.passSeconds`, `SQ1.stopAll`, `SQ1.MAX_SECONDS`, `SQ1.DATAGRAM_TYPE`.
- `SQ1.peakOf` and `SQ1.fit` render in slices, as the editor does, instead of the whole song at once.
- With a pickup and swing, a looping song no longer drifts a fraction of a step each pass.
- `SQ1.stop` disconnects the whole output chain; a failed render falls back to live synthesis for 10 s, not for good.
- `encodeSong` checks the grid (1-15) and each voice's lowest note (0-99).

### Editor
- Demos: party line and tiptoe join traveler, special effect and ringtone; rave cave retires.
- A dashed line under voice 1, "buzzers play only this voice": a buzzer-only player plays voice 1 alone, so the
  melody belongs there.
- Move a voice: ▲ ▼ and "to voice 1" in the row's settings. Everything about the voice goes with it.
- MIDI import: "bottom note" beside top note and chords, for a bass line taken from chords (the lowest note
  sounding, so inversions keep their bass).
- No double-tap-to-zoom on phones (fast taps on drums, keys and buttons were zooming); pinch zoom still works.
- "loop for recipient" is greyed out (and not written) under a second; the output line warns over 10 minutes and when
  there's nothing to send; pasted text must be canonical.
- MIDI export: before a repeated pitch in a gliding voice, the note-off now comes first, so the repeat isn't cut off;
  after a fast arp stretch wider than 24 semitones, the pitch bend returns to centre. MIDI import refuses a cut-off
  file and skips a tempo of 0.

### meshseq.py and meshseq-datagram.py
- `render`: a WAV of the song from a small chip-style synth in plain Python (standard library only), every voice and
  the drums, with levels, soft hits, voice groups, swing, glide and the fast arp; `render_audio` and `write_wav` for
  apps that call it directly. For clients that can play a WAV but not run sq1-player.js, like terminal apps.
- `--bottom VOICE…` (bottom note on import, byte for byte as the editor); `__version__`.
- The same decoder rules, datagram layout, chat-token rule and MIDI fixes, byte for byte with the player and editor.
  `text_bytes`, `find_sequences`, `clean_name`, `pass_seconds`, `loops`. Encoding refuses a song over 10 minutes and
  drops the loop bit under a second. `meshseq-datagram.py` finds `sq1:` tokens properly in channel texts and shows
  each datagram's send time.
- Removed `examples.json` (stray test output) and a duplicate `to_text`.

### Spec
- The rules above, plus: the swing wording (pairs run from the first bar line), the channel text budget (160 bytes
  less `Name: `), "only the text form travels" (either form does), the player's real size, a note that the text form
  also works over Meshtastic.

### Tests
- 55 vectors: rejections for each new rule, the 10-minute boundary, the fast arp floor, and the new demos. Both
  checkers read text canonically.

## 0.10.1 (2026-12-08)

- Editor: .wav export follows loop for recipient. A sequence that doesn't loop plays once and its last notes ring
  out; only one that loops plays twice through and fades. (0.10.0 always looped and faded.)

## 0.10.0 (2026-12-08)

One last format addition before the freeze: fast arps (type 10). It's backward compatible: a player that doesn't know
type 10 plays the chords held, and every existing string plays exactly as before. The editor's other arps (up, down,
up·down) aren't a format change at all: the text carries them as plain notes.

### Format
- Extension type 10, fast arp: per voice group, a voice in it and a step time in ms (0: 20 ms, 50 a second). The
  group's held notes cycle in one voice, lowest first, a step at a time, like a tracker's arpeggio; a stretch starts
  over wherever a note starts or what's held changes. Without it: the chords play held. 4 bytes for one group.

### Player (sq1-player.js)
- Decodes type 10 into a part's `fast` and plays it as one note per stretch whose pitch jumps at each step, without a
  new attack. New: `SQ1.heldSegments`, `SQ1.playParts`, `SQ1.FAST_MS`.

### Editor
- Arp: a voice or chord lane can arpeggiate (up, down, up·down; 1/4 to 1/32T; 1-3 octaves). The held notes stay in
  the editor to edit; the text carries the run as one plain voice, so every player plays it exactly. A chord lane with
  an arp takes one voice instead of one per note, and is often shorter than the held chords. The piano roll draws the
  run over the held notes.
- Chip, on a chord lane, is the fast arp (type 10), with a speed of 10-120 ms a step. .wav export includes it; .mid
  export writes it as one note per chord with pitch bend steps (range ±24), so GM synths step without re-attacking.
- Glide is greyed out on a chip lane (it doesn't apply there), and encoders leave fast arp voices out of the glide
  block, in JS and meshseq.py alike.
- Voice settings are tighter: glide sits beside level. The message field uses the mono font of the other fields, and says "40 characters max." when empty.

### meshseq.py
- Reads and writes type 10; `--fast-arp VOICE…` (chord voices, see `--chords`) and `--fast-ms`; MIDI export writes
  it as the editor does (pitch bend steps), byte for byte.

### Tests
- Two vectors for type 10 (46 in all); vectors give a fast arp group's held stretches as `fast_arp`.

## 0.9.1 (2026-12-07)

sq1 datagrams get their own data type. The sq1 format is unchanged: every string encodes and decodes exactly as in
0.9.0, and the test vectors are the same.

- Datagrams are now sent as data type 0x0180, registered to meshseq in MeshCore's number allocations
  (docs/number_allocations.md), in place of the development value 0xFFFF. The envelope is unchanged.
- `meshseq-datagram.py` sends 0x0180 and listens for both 0x0180 and 0xFFFF, so it still hears 0.9.0 senders.
  `meshseq.py` shows the datagram under 0x0180.
- Docs: SPEC.md, the README and the editor's format notes name 0x0180.

## 0.9.0 (2026-12-07)

Four new extension blocks (types 6-9: voice groups, a message, swing and glide) and an editor reworked around them.
Every 0.8 string decodes and plays exactly as before.

### Format
- Extension type 6, voice groups: a 2-byte voice mask per group marks voices that make one chord part. A player that
  reads it counts a group as one part in the mix and plays each of its voices at 1/√(voices), so a chord sits about
  level with a single note; MIDI export puts the group on one channel. Without it: the voices play separately.
- Extension type 7, a message: a line of up to 40 characters (UTF-8, emoji included) that travels with the song.
  Decoders and encoders clean it the same way (line breaks become spaces; control characters and direction overrides
  are dropped). Players show it as plain text; it changes nothing that plays.
- Extension type 8, swing: one byte, 1-100, and an optional second byte for 16ths (8ths otherwise). The second 8th (or
  16th) of each pair comes late by up to a third of it (100: a triplet feel), notes and drum hits alike, counted from
  the bar lines; finer notes in between move in proportion. Nothing on a triplet grid. Without it: straight time.
- Extension type 9, glide: a 2-byte voice mask. In a gliding voice, a note that starts as the one before it ends (or
  overlaps it) slides in from that note's pitch, over about 80 ms for a semitone up to 160 ms for an octave; after a
  rest, or at the same pitch, a note starts cleanly. Voice groups glide per voice. Without it: every note starts
  cleanly.
- Chord parts spread over voices in pitch order (top note to the highest voice, and so on down), so the lines never
  cross. The editor and meshseq.py do it identically.

### Player (sq1-player.js)
- Decodes types 6-9 into `song.groups`, `song.message`, `song.swing` (and `song.swing16`) and a part's `glide`, and
  plays the mix, swing and glide, live and rendered ahead.
- New exports: `SQ1.mixOf`, `SQ1.spreadChords`, `SQ1.cleanMessage`, `SQ1.MESSAGE_MAX`, `SQ1.swungStep`,
  `SQ1.swingUnit` and `SQ1.glideFroms`.

### Editor
- Chord lanes: a voice's "chords…" menu lets it hold chords, or groups another voice into it. A chord lane is one row
  and one piano-roll lane, stored as a voice group (as many voices as notes sound at once, 10 in all). Ungroup splits
  it back into voices, saving the group's 4 bytes; split off takes one line out into a voice of its own. The phone's
  keyboard view sends a chord lane to the piano roll.
- MIDI import can keep a track's chords: a "top note / chords" choice beside each voice (top note by default). The
  imported voices are listed as a grid: number, track, top note or chords.
- Settings reorganised. Each track row has ⋯ for its level and glide (and, for the voice being edited, transpose,
  chords and clear) and ✕ to remove voices 2-10; a folded row shows what isn't at its default as chips. Swing sits beside
  tempo, grid and time, its controls in a panel that drops down from it (straight to triplet, stops at light, medium
  and triplet, on 8ths or 16ths). A recipient button (an envelope with a small figure) opens a drawer with loop for
  recipient and the message; folded, they show as chips. Settings that add bytes say how many. On a phone both are
  part of the song tab.
- The preview and a shared link's card show the message.
- The character count has a change feed (a switch beside it; on a phone, tap the count): the count as + or − against
  the limit, and the last few edits with what each changed in characters and what each was, red for more and green
  for fewer. On a phone, each change pops up above the count.
- On a desktop the track rows scroll in a column as tall as the timeline, so ten voices don't stretch the page.
- Export .wav, beside export .mid: the song as the editor plays it, twice through and fading out a beat into the third
  pass (mono, 16-bit, 44.1 kHz), for sharing anywhere audio goes.
- The shuffle, swing, slow rock and jazz waltz rhythms are on the 16th grid with 8th swing at 100 (exactly their
  triplet timing), so they fit straight-grid songs; choosing one swings the song. A rhythm's header can say `· swing`,
  `· swing 60` or `· swing 60 16ths`.

### meshseq.py
- `--chords` keeps chosen voices' chords on MIDI import (the same bytes as the editor), `--message`, `--swing` (with
  `--swing16`) and `--glide` for encode; decode and info show all of them. MIDI export swings and turns portamento on
  for gliding voices, the same as the editor's.

### Fixes
- The editor misread MIDI files with a SysEx message (a "GM reset", say, which many files open with): every event
  after it came in at the wrong time, so imports picked the wrong grid, shifted notes and could differ from
  meshseq.py. Both now read such files the same way.
- Importing with a drum arrangement could be refused ("more than 8 different patterns however they're cut") when the
  song's length wasn't a whole number of pattern slots. When no cut keeps the length, the drums now take the one that
  adds the least silence. meshseq.py does the same (it used to keep the uncut arrangement quietly).
- Typing a message and then clicking a note made one undo step of both.
- A very narrow note no longer throws a drawing error.

### Extension type numbers
- Types 0x80-0xFE are for experiments: anyone may use them without asking, and decoders skip them like any unknown
  type. One that proves itself gets a number below 0x80. 0xFF is reserved for longer type numbers later.

### Spec clarifications (from a clean-room decoder)
A decoder written from SPEC.md and the test vectors alone passed every vector and agreed with ours on thousands of
random songs; where it had to guess, the spec now says:
- An arrangement block may have K = 0 extra patterns: a running order of the main pattern alone, which is how drums
  go on longer than the voices. Encoders already wrote it; the spec said K started at 1.
- Short or overlong blocks follow one rule for every type: an empty known block is skipped, data that stops partway
  through a pattern, voice or soft-hit group is rejected, and a leftover partial unit is ignored.
- A tie with no note sounding lengthens the silence, like a rest.
- The instrument byte's top bit is ignored; a count's second byte with its top bit set is rejected (counts go to
  16383). Both decoders now reject it.
- The text cleanup names its exact characters (U+02BA, a double prime some keyboards produce, was missing from the
  spec's list); the Python and JavaScript decoders now drop exactly the same 34.
- Invalid UTF-8 in a message becomes one U+FFFD per maximal invalid sequence.
- Encoders no longer set a glide bit for a voice with no notes (decoders ignored it).

### Tests and docs
- Test vectors: two for type 6, two for type 7, four for type 8, two for type 9, and six edge cases from the
  clean-room run: K = 0, a tie with nothing sounding, an empty known block, the instrument byte's top bit, an
  oversized count and an experimental block (44 in all). The "unknown extension block" vector now uses type 99, since
  type 9 is glide. The vectors file and the spec say how to compare them: which fields are left out, and swing timings
  within 1e-9.
- The spec covers types 6-9. The datagram form credits MCO Advanced's envelope as adopted as is, with a link to its
  spec; the editor, README and tools say the same.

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
