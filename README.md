# meshseq

**Single-packet musical sequences over LoRa (MeshCore).**

> **1.0: the format is stable.** Codec revision 4 is frozen: a string that plays today plays the same in every later release.
> Anything new arrives as an extension block that older players skip. Changes are listed in [CHANGELOG.md](CHANGELOG.md).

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

*Disclaimer: I do not have a developer or coding background. While all decisions are human-made, code is created with chatbot assistance.*

The full format is in [SPEC.md](SPEC.md). In short:

| level | plays | for |
|---|---|---|
| **full** (gold standard) | every voice, the drum running order, with the reference synth (recommended) or a General MIDI synth | apps |
| **basic** | voices 1 and 2 and the main drum pattern | small devices, simple synths |
| **minimal** | voice 1 as beeps | buzzer-only hardware |

Every level should offer looping. Extensions (the drum arrangement, voices 3–10, levels, soft drum hits, the pickup, voice groups, the message, swing, glide and the fast arp) are blocks a decoder can skip by their length, and skipping them still sounds right: older or smaller players fall back to voices 1–2, the main pattern, full level and full hits, play a voice group's chords as separate voices, play straight time, start every note cleanly and play a fast arp's chords held. A sequence that doesn't use an extension pays nothing for it.

**What full support takes:** basE91 decoding (about 30 lines) and parsing everything (about 150 lines) are small. The only real work is sound:
- **Recommended: run [`site/sq1-player.js`](site/sq1-player.js), unchanged.** It has no dependencies and is the reference sound, so a song sounds the same in your app as in the editor and in every other app that uses it. Native apps: bundle [`site/sq1-embed.html`](site/sq1-embed.html) and sq1-player.js together, load the page in a hidden web view, and call `sq1.play("sq1:…")` and `sq1.stop()` (see [Native apps](#native-apps-the-drop-in-player-page) below); it works offline. In a web page, load a pinned copy, so your app keeps the player it was tested with:

  ```html
  <script src="https://cdn.jsdelivr.net/gh/gurton-thego/meshseq@v1.0.0/site/sq1-player.js"></script>
  ```

  Every release tag has one (`@v1.0.0`; `.min.js` in place of `.js` for a minified copy). `SQ1.VERSION` says which is running. The copy on meshseq.mxdash.net is always the latest and changes without notice.
- **Native, no web view:** turn the song into a MIDI file (about 50 lines) and use the platform's MIDI playback.
- **Please don't port `meshseq.py render` as an app's synth.** It's a small renderer for Python tools: its drums match the reference, but its instruments are simple chip-style waveforms, so a port sounds different from everything else.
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

## Native apps: the drop-in player page

[`site/sq1-embed.html`](site/sq1-embed.html) wraps sq1-player.js for a hidden web view: decoding, headroom, looping and stopping are done for you. Copy it and `sq1-player.js` (from the same release) into your app's assets, side by side.

- `sq1.play(text, {loop})` plays an `sq1:` string, or the first sequence in a chat message. It loops when the sequence's loop bit is set, unless `loop: true` or `false` says otherwise. It returns a JSON string at once: `{"ok":true,"seconds":12.5,"loops":true,"message":"hi"}`, or `{"ok":false,"error":"…"}`.
- `sq1.playDatagram(base64)` plays a 0x0180 channel datagram's data (the result adds the sender's `name`). `sq1.info(text)` reports without playing. `sq1.stop()` stops.
- Events come back as JSON strings: `ready` (with the player's `version`), `playing`, `ended` (a song that doesn't loop, once it has rung out), `stopped` and `error`. They go to an Android `SQ1Bridge` interface's `onEvent`, a Flutter `SQ1Bridge` channel, an iOS `sq1` message handler, React Native's `onMessage`, or an iframe's parent, whichever exists.

Android (Kotlin):

```kotlin
val web = WebView(context).apply {
    settings.javaScriptEnabled = true
    settings.mediaPlaybackRequiresUserGesture = false   // let it play without a tap inside the web view
    settings.allowFileAccess = true                     // file:///android_asset/ pages loading their own script
    addJavascriptInterface(object {
        @JavascriptInterface fun onEvent(json: String) { /* {"event":"ended"} etc. */ }
    }, "SQ1Bridge")
    loadUrl("file:///android_asset/sq1/sq1-embed.html")   // after the page fires "ready"
}
web.evaluateJavascript("sq1.play(${JSONObject.quote(text)})") { result -> /* the JSON result, as a JS string */ }
web.evaluateJavascript("sq1.stop()", null)
```

iOS (Swift):

```swift
let config = WKWebViewConfiguration()
config.mediaTypesRequiringUserActionForPlayback = []
config.userContentController.add(handler, name: "sq1")   // handler: a WKScriptMessageHandler; message.body is the JSON
let web = WKWebView(frame: .zero, configuration: config)
let page = Bundle.main.url(forResource: "sq1-embed", withExtension: "html", subdirectory: "sq1")!
web.loadFileURL(page, allowingReadAccessTo: page.deletingLastPathComponent())
web.callAsyncJavaScript("return sq1.play(text)", arguments: ["text": text], in: nil, in: .page) { result in }
```

The web view doesn't need to be on screen, but keep a reference to it while it plays.

## In this repo

| path | what it is |
|---|---|
| [`SPEC.md`](SPEC.md) | the format |
| [`test-vectors.json`](test-vectors.json) | strings and exactly what they must decode to |
| [`site/`](site) | the demo page: `index.html` (editor and preview; exports .mid and .wav), `sq1-player.js` (reference decoder and synth), `sq1-embed.html` (the drop-in player page for apps), the share image. This folder is what gets deployed. |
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
python3 tools/meshseq.py render "sq1:..." -o out.wav    # to a WAV (reference drums, chip-style instruments; no dependencies)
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

**Experiments are welcome too.** The format is frozen, but it has room to grow: extension block types 128–254 are free for anyone to try a new idea in, with no need to ask. Every player skips a block type it doesn't know, so an experiment never breaks anyone's playback. Two experiments can pick the same number, so a player that reads one should check its data looks right. If an experiment proves itself, open an issue and it can get a permanent number below 128. The "Extension blocks" section of [SPEC.md](SPEC.md#extension-blocks-if-bit-4-is-set) has the details, and I'd love to see what people come up with.

## License

MIT, see [LICENSE](LICENSE).
