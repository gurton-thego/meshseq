# meshseq

**Single-packet musical sequences over LoRa (MeshCore).**

> **Experimental, pre-1.0.** The format (codec revision 4) is close to final but may still change before 1.0.
> Breaking changes before then are listed in [CHANGELOG.md](CHANGELOG.md). At 1.0, revision 4 freezes and anything new arrives as an extension.

meshseq fits a short piece of music (melody, bass, harmony and a drum loop) into one ordinary MeshCore text message:

```
sq1:#fKAyc7W0pXd1Em&+"uJPY"
```

That's the ringtone demo: 27 characters. Paste it into the preview box at **https://meshseq.mxdash.net** to hear it, or compose your own there.

## What's in a sequence

- Tempo (40–295 bpm), a grid from 8th notes to 32nd triplets, and any time signature that fits the grid.
- Up to 10 voices, each a single line (one note at a time) with its own General MIDI instrument and a 29-semitone range.
- Up to 8 drum patterns of 1–4 bars on an 8-sound kit, with a running order (A A A B …) that loops.
- Repeats are coded, so a long but repetitive piece stays small: 120 bars of a looping phrase fit in under 40 characters.
- Swing on 8ths or 16ths (straight to a triplet feel), voices that glide from note to note where one runs into the next, and chords cycled very fast in one voice, like a tracker's arpeggio.
- A line of text that travels with it ("happy birthday · bob 🎂", up to 40 characters).
- No per-note velocity (a voice or the drums can be turned down as a whole, and drum hits can be soft), no pitch bend beyond glide, no polyphony within a voice (chords take several voices, marked as one part). Decoding is exact: what was encoded is what plays, nothing is generated or guessed. Converting from MIDI is where it's lossy.

A sequence travels two ways, carrying the same bytes:
- **As text:** `sq1:` followed by the bytes in basE91, which works in any MeshCore client, channel, direct message or room. The default budget is 130 characters.
- **As a channel datagram:** the same bytes in a MeshCore group data packet, after the sender's name (in the envelope MCO Advanced uses for its formats, MCOimg and others) and the send time. Clients that don't play sq1 never show a string of gibberish.

The editor shows how much of a message a sequence uses, and lets you go far past it while composing.

## For app developers

The full format is in [SPEC.md](SPEC.md). In short:

| level | plays | for |
|---|---|---|
| **full** (the target) | every voice, the drum running order, with the reference synth or a General MIDI synth | apps |
| **basic** | voices 1 and 2 and the main drum pattern | small devices, simple synths |
| **minimal** | voice 1 as beeps | buzzer-only hardware |

Every level should offer looping. Extensions (the drum arrangement, voices 3–10, levels, soft drum hits, the pickup, voice groups, the message, swing, glide and the fast arp) are blocks a decoder can skip by their length, and skipping them still sounds right: older or smaller players fall back to voices 1–2, the main pattern, full level and full hits, play a voice group's chords as separate voices, play straight time, start every note cleanly and play a fast arp's chords held. A sequence that doesn't use an extension pays nothing for it.

**What full support takes:** basE91 decoding (about 30 lines) and parsing everything (about 150 lines) are small. The only real work is sound:
- **If your app can host a web view,** run [`site/sq1-player.js`](site/sq1-player.js) in it, unchanged. It has no dependencies and is the reference sound. Load a pinned copy, so your app keeps the player it was tested with:

  ```html
  <script src="https://cdn.jsdelivr.net/gh/gurton-thego/meshseq@v0.11.0/site/sq1-player.js"></script>
  ```

  Every release tag has one (`@v0.11.0`; `.min.js` in place of `.js` for a minified copy). `SQ1.VERSION` says which is running. The copy on meshseq.mxdash.net is always the latest and changes without notice.
- **Native, no web view:** turn the song into a MIDI file (about 50 lines) and use the platform's MIDI playback.
- **Zero code:** turn a message into a link that opens the demo page with it ready to play, `https://meshseq.mxdash.net/#sq1.` + the payload bytes in base64url. See SPEC.md for the details.

**Sending and receiving:** play sq1 datagrams ([MCO Advanced's envelope](https://github.com/HDDen/meshcore-open/blob/HEAD/docs/CHANNEL_APP_DATA.md), adopted as is, with format byte `0x44`, then a 4-byte send time; data type `0x0180`, registered to meshseq) and recognise `sq1:` text in messages, so both forms play. `SQ1.findSequences` and `SQ1.unwrapDatagram` in sq1-player.js do the reading. Send a datagram on channels where that suits, and text everywhere else. The "Datagram form" section of SPEC.md has the details.

**Test vectors:** [`test-vectors.json`](test-vectors.json) lists strings with every expected note, drum hit and length, plus strings a decoder must reject. If you're writing a decoder, please try building it from SPEC.md and the vectors before reading the reference code. Anywhere you have to guess, or get a different answer, is a gap in the spec, and an issue about it is very welcome.

Using the reference player in a web page:

```js
const song = SQ1.decodeText('sq1:#fKAyc7W0pXd1Em&+"uJPY"');
const ctx = new AudioContext();            // create or resume it from a tap or click
const out = SQ1.output(ctx);
await SQ1.fit(out, song);                  // turns a loud song down just enough that it won't distort
let end = SQ1.play(ctx, song, out);        // one pass; returns when it ends
// to loop: start the next pass exactly at `end`, scheduled a couple of seconds early so its opening is rendered ahead
const timer = setInterval(() => { if (ctx.currentTime > end - 2) end = SQ1.play(ctx, song, out, end); }, 100);
// to stop: clearInterval(timer); SQ1.stop(out);
```

## In this repo

| path | what it is |
|---|---|
| [`SPEC.md`](SPEC.md) | the format |
| [`test-vectors.json`](test-vectors.json) | strings and exactly what they must decode to |
| [`site/`](site) | the demo page: `index.html` (editor and preview; exports .mid and .wav), `sq1-player.js` (reference decoder and synth), the share image. This folder is what gets deployed. |
| [`tools/meshseq.py`](tools/meshseq.py) | command-line encoder and decoder, MIDI in and out, WAV rendering, Python 3.8+ standard library only |
| [`tools/meshseq-datagram.py`](tools/meshseq-datagram.py) | sends and listens for sq1 channel datagrams through a companion radio, for over-the-air tests (needs `pip install meshcore`) |
| [`tests/`](tests) | `check_vectors.py` and `check-vectors.js` check both reference decoders against the vectors; `make_vectors.py` rebuilds them |

## Command line

```
python3 tools/meshseq.py info song.mid                  # list tracks and channels
python3 tools/meshseq.py encode song.mid                # MIDI to an sq1: string that fits one message
python3 tools/meshseq.py encode song.mid --split --patterns 8 --no-truncate   # every track, a full drum arrangement
python3 tools/meshseq.py encode song.mid --split --chords 3       # voice 3 keeps its chords, as a voice group
python3 tools/meshseq.py encode song.mid --swing 50 --glide 2 --message "for bob"   # swing, voice 2 glides, and a line of text
python3 tools/meshseq.py encode song.mid --split --chords 3 --fast-arp 3          # voice 3's chords cycled fast, a tracker arpeggio
python3 tools/meshseq.py encode song.mid --datagram --name bob   # fit a channel datagram sent by "bob" instead, and print its bytes
python3 tools/meshseq.py decode "sq1:..." -o out.mid    # back to MIDI
python3 tools/meshseq.py render "sq1:..." -o out.wav    # to a WAV, with a small chip-style synth (no dependencies)
```

## Tests

```
python3 tests/check_vectors.py
node tests/check-vectors.js
```

Both should report every vector passing.

## Contributing

Issues are the best way in, especially:
- strings that decode wrong, play wrong, or break the editor (paste the string),
- places where SPEC.md is unclear or doesn't match the reference code,
- what arrives at the other end when a string goes through a particular MeshCore client.

## License

MIT, see [LICENSE](LICENSE).
