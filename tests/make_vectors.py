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
            if v.get("level") is not None and v["level"] < M.FULL_LEVEL:
                e["level"] = v["level"]  # extension 3; left out at full level
            voices.append(e)
    plan = M.drum_plan(song)
    drums = None
    if plan:
        P, pats, masks, order, softs = plan
        by_kit = lambda h: {M.KIT[k]: sorted(s for s in h[k] if s < P) for k in range(8) if any(s < P for s in h[k])}
        drums = {"bars": song["drums"]["bars"], "pattern_steps": P,
                 "patterns": [by_kit(h) for h in pats],
                 # extension 4: which of each pattern's hits are soft (only bits on real hits count)
                 "soft": [by_kit([[s for s in sh[k] if s in h[k]] for k in range(8)]) for h, sh in zip(pats, softs)],
                 "order": "".join(LETTERS[x] for x in order),
                 "hits": [list(h) for h in M.drum_events(song, L)]}
        if song["drums"].get("level") is not None and song["drums"]["level"] < M.FULL_LEVEL:
            drums["level"] = song["drums"]["level"]
    out = {"revision": payload[0] >> 4, "grid": song["spq"], "bpm": song["bpm"], "bar_steps": M.bar_steps(song),
           "length_steps": L, "voices": voices, "drums": drums}
    if song.get("loop"):
        out["loop"] = True  # header bit 7; left out when the sequence plays once
    if M.lead_of(song):
        out["pickup"] = song["pickup"]  # extension 5: steps before the first bar line; left out without one
    return out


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

# header bit 7: the 7/8 case marked to repeat until stopped
s = M.decode_song(M.b91decode("MoRuVqxj00tc8jXj[CIAnBB8A")); s["loop"] = True
V.append(vec("loop flag", "the 7/8 case with header bit 7 set: it should repeat until stopped. Same length as the 7/8 case; "
             "a player that ignores the bit plays it once", build(s)))

# extension 5: a pickup. "we wish you a merry christmas" opens on the last beat of a 3/4 bar: written against the bars
# (the musical song) and stored from where it starts. The drums, a 1-bar waltz pattern, are rotated to match
m = M.empty_song(); m["bar"] = 12; m["pickup"] = 4
m["parts"][0]["notes"] = [[8, 4, 62], [12, 4, 67], [16, 2, 67], [18, 2, 69], [20, 2, 67], [22, 2, 66], [24, 4, 64], [28, 4, 64], [32, 4, 64]]
m["drums"]["bars"] = 1; m["drums"]["hits"][0] = [0]; m["drums"]["hits"][2] = [4, 8]
PICKUP = M.stored_of(m)
V.append(vec("extension 5: pickup", "a 3/4 tune that starts on beat 3: a 4-step pickup before the first bar line. Everything (the notes, the "
             "drums, which were written as kick on beat 1 and hats on 2 and 3) is stored from where the music starts, so the "
             "first stored drum step is the hat on beat 3. Players play it the same with or without the extension; an editor "
             "uses it to put the bar lines in the right place", build(PICKUP)))
# a pickup with a drum running order: each slot is stored as the end of its pattern and the start of the next
m2 = M.empty_song(); m2["pickup"] = 4
m2["parts"][0]["notes"] = [[12, 4, 67], [16, 16, 72], [32, 8, 69], [40, 8, 71], [48, 16, 72]]
m2["drums"]["bars"] = 1; m2["drums"]["hits"][0] = [0, 8]; m2["drums"]["hits"][2] = [0, 4, 8, 12]
m2["drums"]["extra"] = [[[0], [4, 8, 12, 14], [], [], [], [], [], [15]]]; m2["drums"]["extraSoft"] = [M.empty_hits()]; m2["drums"]["order"] = [0, 0, 0, 1]
V.append(vec("extensions 1 and 5 together", "a 4/4 tune with a 1-beat pickup over an AAAB running order written against the bars (B a fill). "
             "Stored from the pickup, the slots become A-end+A-start, A-end+A-start, A-end+B-start and B-end+A-start: three patterns, "
             "running order ABCD becoming A A B C", build(M.stored_of(m2))))

# extension 3: levels. voice 2 at level 10 (-10 dB), voice 3 at level 5 (-20 dB), the drums at level 12 (-6 dB)
s = M.empty_song(); s["parts"].append(M.empty_voice(2))
s["parts"][0]["notes"] = [[i * 4, 4, [72, 76, 79, 76][i % 4]] for i in range(16)]
s["parts"][1]["notes"] = [[i * 8, 8, [48, 43][i % 2]] for i in range(8)]; s["parts"][1]["level"] = 10
s["parts"][2]["notes"] = [[0, 32, 64], [32, 32, 67]]; s["parts"][2]["level"] = 5
s["drums"]["bars"] = 1; s["drums"]["hits"][0] = [0, 8]; s["drums"]["hits"][1] = [4, 12]; s["drums"]["level"] = 12
V.append(vec("extension 3: levels", "voice 2 at level 10 (-10 dB), voice 3 at level 5 (-20 dB), drums at level 12 (-6 dB); voice 1 is at full "
             "level, so it isn't listed. A player without extension 3 plays everything at full level", build(s)))
LEVELS = s
# extension 4: soft hits. a 1-bar groove with soft ghost hats between full ones
s = M.empty_song(); s["parts"][0]["notes"] = [[0, 8, 72], [8, 8, 67]]
s["drums"]["bars"] = 1; s["drums"]["hits"][0] = [0, 8]; s["drums"]["hits"][1] = [4, 12]; s["drums"]["hits"][2] = list(range(0, 16, 2))
s["drums"]["soft"][2] = [2, 6, 10, 14]; s["drums"]["soft"][1] = [12]
V.append(vec("extension 4: soft hits", "closed hats on every 8th, the off-beat ones soft, and the second snare soft. Hits list each soft one with a 1. "
             "A player without extension 4 plays them all full", build(s)))
# soft hits in an arrangement: pattern B is a fill whose first half is soft
s = M.empty_song(); s["parts"][0]["notes"] = [[0, 64, 72]]
s["drums"]["bars"] = 1; s["drums"]["hits"][0] = [0, 8]; s["drums"]["hits"][2] = list(range(0, 16, 2))
s["drums"]["extra"] = [[[0], list(range(0, 16, 2)), [], [], [], [], [], []]]
s["drums"]["extraSoft"] = [[[], [0, 2, 4, 6], [], [], [], [], [], []]]; s["drums"]["order"] = [0, 0, 0, 1]
s["drums"]["level"] = 13
ARR_SOFT = s
V.append(vec("extensions 1, 3 and 4 together", "an AAAB arrangement where pattern B's snare roll starts soft, and the drums at level 13 (-4 dB)", build(s)))
# blocks may come in any order: the same payload with its extension blocks reversed
def blocks_reversed(song):
    b = M.encode_song(song)[0]
    for i in range(3, len(b)):  # find where the blocks start: they parse to exactly the end
        j, bl = i, []
        try:
            while j < len(b):
                n, j2 = b[j + 1], j + 2  # [type][length varint][data]
                if n & 0x80:
                    n, j2 = (n & 0x7F) | (b[j + 2] << 7), j + 3
                if j2 + n > len(b):
                    raise ValueError
                bl.append(b[j:j2 + n]); j = j2 + n
        except (ValueError, IndexError):
            continue
        if j == len(b) and len(bl) >= 2 and all(x[0] in (1, 2, 3, 4) for x in bl):
            out = b[:i] + b"".join(reversed(bl))
            if M.decode_song(out) == M.decode_song(b):
                return out
    raise SystemExit("couldn't reorder the blocks")
V.append(vec("extension blocks in another order", "the previous case with its blocks written 4, 3, 1: the soft hits name pattern B before the arrangement "
             "block defines it. Decoders apply soft hits once every block is read, so this must decode exactly like the previous case",
             hexs=blocks_reversed(ARR_SOFT).hex()))

# the demo page's demos, as they are today
page = open(os.path.join(HERE, "..", "site", "index.html"), encoding="utf-8").read()
import re
for m in re.finditer(r'"([a-z ]+)": \(\) => decode(?:Bytes|Ed)\(parsePayload\(([\'"])(.+?)\2\)\)', page):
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
                "MIDI pitch] (ties already joined), and every drum hit over the whole length as [step, kit sound 0-7, soft 0/1] following the running "
                "order, which of each pattern's hits are soft, loop: true when header bit 7 asks for repeating, and any levels (0-14, in 2 dB steps below full; full is left out). Vectors with expect.error must be rejected; the label only says why. Made by tests/make_vectors.py; checked by "
                "tests/check_vectors.py and tests/check-vectors.js.",
       "kit": M.KIT, "vectors": V}
text = json.dumps(out, indent=1, ensure_ascii=False)
# keep lists of numbers on one line, and each note or hit as one [a, b, c]: much easier to read
text = re.sub(r"\[\s*(-?\d+(?:,\s*-?\d+)*)\s*\]", lambda m: "[" + ", ".join(x.strip() for x in m.group(1).split(",")) + "]", text)
text = re.sub(r"\[\s*((?:\[[^\[\]]*\],?\s*)+)\]", lambda m: "[" + ", ".join(x.strip().rstrip(",") for x in re.findall(r"\[[^\[\]]*\],?", m.group(1))) + "]", text)
# written only when run directly: check_vectors.py imports this file for expected(), and must check against the
# vectors as committed, not regenerate them from the code under test first
if __name__ == "__main__":
    with open(os.path.join(HERE, "..", "test-vectors.json"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    print(len(V), "vectors written")
