#!/usr/bin/env python3
"""Regenerates test-vectors.json from the reference decoder in tools/meshseq.py.

Each vector is an sq1: string (or raw bytes as hex) and what a decoder must make of it.
Run this after any change to the codec, then run check_vectors.py and check-vectors.js:
both reference decoders must agree with the file.
"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import meshseq as M

LETTERS = "ABCDEFGH"


def expected(song, payload):
    L = M.song_length(song)
    voices = []
    for k, v in enumerate(song["parts"]):
        if v["notes"] or v.get("end"):
            e = {"voice": k + 1, "instrument": v["voice"], "lowest": v["base"],
                 "notes": [list(n) for n in sorted(v["notes"])]}
            if v.get("end") and v["end"] > M.last_note_end(v["notes"]):
                e["ends_at"] = v["end"]  # a trailing rest
            voices.append(e)
    plan = M.drum_plan(song)
    drums = None
    if plan:
        P, pats, masks, order = plan
        drums = {"bars": song["drums"]["bars"], "pattern_steps": P,
                 "patterns": [{M.KIT[k]: sorted(s for s in h[k] if s < P) for k in range(8) if h[k] and any(s < P for s in h[k])} for h in pats],
                 "order": "".join(LETTERS[x] for x in order),
                 "hits": [list(h) for h in M.drum_events(song, L)]}
    return {"revision": payload[0] >> 4, "grid": song["spq"], "bpm": song["bpm"], "bar_steps": M.bar_steps(song),
            "length_steps": L, "voices": voices, "drums": drums}


def vec(name, note, text=None, hexs=None, error=None):
    payload = M.b91decode(M.clean_text(text)[4:]) if text else bytes.fromhex(hexs)
    v = {"name": name, "note": note}
    if text: v["text"] = text
    else: v["hex"] = hexs
    if error:
        try:
            M.decode_song(payload)
        except ValueError:
            v["expect"] = {"error": error}
            return v
        raise SystemExit(f"{name}: expected an error, but it decoded")
    v["hex"] = payload.hex()
    v["expect"] = expected(M.decode_song(payload), payload)
    return v


CORE = 'sq1:*t8"zcpZQh1X81[S.J_o,xURd)c@c#YqemzKyC;ClB;7?B'
V = [
    vec("core: 4/4, two voices, drums", "voices 1 and 2 with short repeats, a 1-bar drum pattern", CORE),
    vec("core: 7/8", "the bar-length byte (14 steps on a 16th grid), a 1-bar drum pattern", "sq1:MoRuVqxj00tc8jXj[CIAnBB8A"),
    vec("extension 1: drum arrangement in 3/4", "three 1-bar patterns, order AAAB x4 then C (C is silent); a long repeat in voice 1",
        "sq1:*t0C`qb*xtZ.wn#2}JOKK2bcQAXL7F:CCt`AY4CAEARA)A\"ClBI"),
    vec("extension 1: empty main pattern", "drum mask 0; all hits are in patterns B and C. A player without extension 1 plays no drums",
        "sq1:*t,B$A.F{W$AB8UqEA;vIA|L$A"),
    vec("unknown extension block", "the 7/8 case plus a type 9 block of 3 bytes: it must be skipped, and play exactly like the 7/8 case",
        "sq1:Mo2vVqxj00tc8jXj[CIAnBB8c)$AqIA"),
    vec("extension 2: more voices", "voices 1-4. A player without extension 2 plays voices 1 and 2 only", 'sq1:*t#BM5|9v*us_MfTfZa"sBTq(a{A,A'),
    vec("phone-mangled text", "the first case with curly quotes, a line break and a zero-width space, as a phone or chat app might deliver it. "
        "Decoders clean the text first (see the spec's Text form) and must decode it exactly like the first case",
        CORE.replace('"', "“").replace("1X81", "1X81\n").replace("ClB", "Cl​B")),
]


def build(song):
    b, _ = M.encode_song(song)
    return M.to_text(b)


# a 32nd-note grid: a fast run and a half note, a 1-bar hat pattern
s = M.empty_song(); s["spq"] = 8; s["bpm"] = 140
s["parts"][0]["notes"] = [[i, 1, 60 + (i % 12)] for i in range(24)] + [[24, 16, 72]]
s["drums"]["bars"] = 1; s["drums"]["hits"][2] = list(range(0, 32, 4))
V.append(vec("32nd-note grid", "grid 8: twenty-four 32nds and a half note (the longest single event on this grid)", build(s)))
# ties and a trailing rest: a 3-bar note (split into 16-step events plus ties), then silence to the end of bar 5
s = M.empty_song(); s["parts"][0]["notes"] = [[0, 48, 64], [52, 2, 67]]; s["parts"][0]["end"] = 80
V.append(vec("ties and a trailing rest", "a 48-step note written as three 16-step events (one note, two ties), a short note, then rest to step 80. "
             "The voice, and so the sequence, is 80 steps long", build(s)))
# long repeats: a 4-bar phrase looped 30 times
s = M.empty_song(); s["drums"]["bars"] = 1; s["drums"]["hits"][0] = [0, 8]; s["drums"]["hits"][2] = list(range(0, 16, 2))
ph = [[0, 4, 72], [4, 4, 74], [8, 4, 76], [12, 4, 79], [16, 4, 77], [20, 4, 76], [24, 4, 74], [28, 4, 72], [32, 4, 71], [36, 4, 72], [40, 4, 74], [44, 4, 76], [48, 8, 72], [56, 8, 67]]
s["parts"][0]["notes"] = [[a + k * 64, l, p] for k in range(30) for a, l, p in ph]
V.append(vec("long repeat", "a 14-note, 4-bar phrase played 30 times: 120 bars from a few dozen bytes. A repeat may copy events it is itself producing", build(s)))

# the demo page's demos, as they are today
page = open(os.path.join(HERE, "..", "site", "index.html"), encoding="utf-8").read()
import re
for m in re.finditer(r'"([a-z ]+)": \(\) => decodeBytes\(parsePayload\(([\'"])(.+?)\2\)\)', page):
    V.append(vec(f"demo: {m.group(1)}", "one of the demo page's demos", m.group(3).replace("\\\"", "\"")))

# strings a decoder must reject (the message wording is up to the decoder)
core = M.b91decode(CORE[4:])
bad = lambda b: b.hex()
V += [
    vec("reject: cut off", "the first case missing its last bytes", hexs=bad(core[:-5]), error="cut off"),
    vec("reject: older revision", "header revision 3: pre-release layouts aren't part of the format", hexs=bad(bytes([0x34]) + core[1:]), error="unknown revision"),
    vec("reject: newer revision", "header revision 5: a newer codec this decoder doesn't know", hexs=bad(bytes([0x54]) + core[1:]), error="newer revision"),
    vec("reject: grid 0", "grid steps per quarter note can't be 0", hexs=bad(bytes([0x40]) + core[1:]), error="grid 0"),
    vec("reject: range above MIDI", "voice 1's lowest note is 100, so its top note would be above 127", hexs=bad(core[:3] + bytes([100]) + core[4:]), error="pitch range"),
    vec("reject: repeat before the start", "voice 1 begins with a repeat, which has nothing to copy", hexs="4450013c5102f001", error="repeat before start"),
    vec("reject: bar length 0", "the bar-length flag is set but the byte is 0", hexs="44500900", error="bar length 0"),
]

out = {"about": "Test vectors for sq1 codec revision 4. Each vector gives an sq1: text (or raw payload bytes as hex) and what a decoder must "
                "produce: tempo, grid, steps per bar, the sequence length in grid steps, every voice's notes as [start step, length in steps, "
                "MIDI pitch] (ties already joined), and every drum hit over the whole length as [step, kit sound 0-7] following the running "
                "order. Vectors with expect.error must be rejected; the label only says why. Made by tests/make_vectors.py; checked by "
                "tests/check_vectors.py and tests/check-vectors.js.",
       "kit": M.KIT, "vectors": V}
text = json.dumps(out, indent=1, ensure_ascii=False)
# keep lists of numbers on one line, and each note or hit as one [a, b, c]: much easier to read
text = re.sub(r"\[\s*(-?\d+(?:,\s*-?\d+)*)\s*\]", lambda m: "[" + ", ".join(x.strip() for x in m.group(1).split(",")) + "]", text)
text = re.sub(r"\[\s*((?:\[[^\[\]]*\],?\s*)+)\]", lambda m: "[" + ", ".join(x.strip().rstrip(",") for x in re.findall(r"\[[^\[\]]*\],?", m.group(1))) + "]", text)
with open(os.path.join(HERE, "..", "test-vectors.json"), "w", encoding="utf-8") as f:
    f.write(text + "\n")
print(len(V), "vectors written")
