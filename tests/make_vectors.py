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
            if M.swing_of(song) and v["notes"]:
                e["swung_starts"] = [M.swung_step(song, n[0]) for n in sorted(v["notes"])]  # extension 8: in steps
            if v.get("glide"):
                e["glide"] = True  # extension 9, with the pitch each note slides in from (null: starts cleanly)
                e["glides_from"] = M.glide_froms(dict(v, notes=sorted(v["notes"])))
            if v.get("vib"):
                e["vibrato"] = v["vib"]  # extension 11: cents each way, Hz, and ms before it starts (just depth 0: none at all)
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
    if song.get("groups"):
        out["groups"] = [[k + 1 for k in ks] for ks in song["groups"]]  # extension 6: voice numbers, from 1
    if song.get("message"):
        out["message"] = song["message"]  # extension 7, as cleaned (see clean_message)
    if song.get("swing"):
        out["swing"] = song["swing"]  # extension 8: 1-100 as stored (no effect on a triplet grid)
        if song.get("swing16"):
            out["swing16"] = True  # 16ths swing, not 8ths
    fast = [{"group": ks[0] + 1, "ms": song["parts"][ks[0]]["fast"],
             "held": M.held_segments([n for k in ks for n in song["parts"][k]["notes"]])}
            for ks in song.get("groups") or [] if song["parts"][ks[0]].get("fast")]
    if fast:
        out["fast_arp"] = fast  # extension 10: per group, ms per step and each held stretch as [start, length, pitches low to high]
    return out


def vec(name, note, text=None, hexs=None, error=None):
    v = {"name": name, "note": note}
    if text: v["text"] = text
    else: v["hex"] = hexs
    if error:
        try:
            M.decode_song(M.text_bytes(text) if text else bytes.fromhex(hexs))
        except ValueError:
            v["expect"] = {"error": error}
            return v
        raise SystemExit(f"{name}: expected an error, but it decoded")
    payload = M.text_bytes(text) if text else bytes.fromhex(hexs)
    v["hex"] = payload.hex()
    v["expect"] = expected(M.decode_song(payload), payload)
    return v


CORE = 'sq1:*t8"zcpZQh1X81[S.J_o,xURd)c@c#YqemzKyC;ClB;7?B'
C78 = "sq1:MoRuVqxj00tc8jXj[CIAnBB8A"  # the 7/8 core case
V = [
    vec("core: 4/4, two voices, drums", "voices 1 and 2 with short repeats, a 1-bar drum pattern", CORE),
    vec("core: 7/8", "the bar-length byte (14 steps on a 16th grid), a 1-bar drum pattern", "sq1:MoRuVqxj00tc8jXj[CIAnBB8A"),
    vec("extension 1: drum arrangement in 3/4", "three 1-bar patterns, order AAAB x4 then C (C is silent); a long repeat in voice 1",
        "sq1:*t0C`qb*xtZ.wn#2}JOKK2bcQAXL7F:CCt`AY4CAEARA)A\"ClBI"),
    vec("extension 1: empty main pattern", "drum mask 0; all hits are in patterns B and C. A player without extension 1 plays no drums",
        "sq1:*t,B$A.F{W$AB8UqEA;vIA|L$A"),
    vec("unknown extension block", "the 7/8 case plus a type 99 block of 3 bytes: it must be skipped, and play exactly like the 7/8 case",
        "sq1:Mo2vVqxj00tc8jXj[CIAnBB8U<$AqIA"),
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
# extension 6: voice groups. a melody, a bass, and a chord part spread over voices 3-5 the way the editor and meshseq.py
# spread one (spread_chords): C major, D minor, a G7 that needs a fourth note (voice 6), then C again
s = M.empty_song()
s["parts"][0]["notes"] = [[0, 8, 76], [8, 8, 77], [16, 8, 79], [24, 8, 76]]
s["parts"][1]["notes"] = [[0, 8, 48], [8, 8, 50], [16, 8, 43], [24, 8, 48]]
s["parts"].append(dict(M.empty_voice(2), voice=4, notes=[[0, 8, 60], [0, 8, 64], [0, 8, 67], [8, 8, 62], [8, 8, 65], [8, 8, 69],
                                                       [16, 8, 59], [16, 8, 62], [16, 8, 65], [16, 8, 67], [24, 8, 60], [24, 8, 64], [24, 8, 67]],
                       chords=True, level=12))
s["drums"]["bars"] = 1; s["drums"]["hits"][0] = [0, 8]; s["drums"]["hits"][1] = [4, 12]
GROUPS = M.split_chords(s)
V.append(vec("extension 6: voice groups", "voices 3, 4, 5 and 6 are one chord part (an electric piano at level 12), spread over voices by the "
             "rule in the spec. A player without extension 6 plays them as four voices; one with it counts them as one part in the mix "
             "and plays each at 1/2 of its level (1/sqrt of 4 voices)", build(GROUPS)))
g2 = dict(GROUPS, groups=GROUPS["groups"] + [[5, 0]])
V.append(vec("extension 6: a group that doesn't count", "the previous case plus a second group naming voices 1 and 6. Voice 6 is already in the "
             "first group, so it's dropped from the second, which then has one voice and is ignored: decodes exactly like the previous case",
             build(g2)))
# extension 7: a message. the 7/8 case with a line of text, emoji and all
s = M.decode_song(M.b91decode("MoRuVqxj00tc8jXj[CIAnBB8A")); s["message"] = "happy birthday · bob 🎂"
V.append(vec("extension 7: message", "the 7/8 case with a message, \"happy birthday · bob 🎂\" (UTF-8, 25 bytes). A player without "
             "extension 7 plays the same and shows nothing", build(s)))
# a message stored as written by a careless encoder: a line break, a direction override and more than 40 characters.
# decoders clean it the same way: the line break becomes a space, the override goes, and it's cut to 40 characters
raw = M.b91decode("MoRuVqxj00tc8jXj[CIAnBB8A")
raw = raw[:2] + bytes([raw[2] | 16]) + raw[3:]
txt = "line one\nline two \u202eflipped, and then a good deal more than forty characters".encode("utf-8")
V.append(vec("extension 7: a message that needs cleaning", "the 7/8 case with a message holding a line break, a right-to-left "
             "override (U+202E) and 79 characters. Decoders clean it (see the spec): \"line one line two flipped, and then a go\"",
             hexs=(raw + bytes([7] + M.varint(len(txt))) + txt).hex()))
# extension 8: swing. a 4/4 line on the 1/16 grid at swing 50: every odd step comes a sixth of a step late
s = M.empty_song()
s["parts"][0]["notes"] = [[0, 1, 72], [1, 1, 74], [2, 2, 76], [5, 1, 77], [6, 1, 79], [7, 3, 81], [12, 4, 84]]
s["parts"][1]["notes"] = [[0, 2, 48], [3, 1, 48], [4, 4, 55], [9, 2, 52], [12, 4, 48]]
s["drums"]["bars"] = 1; s["drums"]["hits"][0] = [0, 8]; s["drums"]["hits"][1] = [4, 12]; s["drums"]["hits"][2] = list(range(16))
s["swing"] = 50
SWING = s
V.append(vec("extension 8: swing", "a 1/16 grid at swing 50, swinging 8ths: the second 8th of each pair (step 2 of every 4) comes 50/300 of an "
             "8th (1/3 of a step) late, and the 16ths between move in proportion (step 1 by 1/6, step 3 by 1/6), notes and hits alike. "
             "swung_starts gives each note's start in steps", build(s)))
s = dict(SWING, swing16=True)
V.append(vec("extension 8: 16th swing", "the previous case swinging 16ths (a second byte, 1): the odd steps come 50/300 of a step late; "
             "the even steps stay put", build(s)))
s = dict(SWING, pickup=3, parts=[dict(v, notes=[[n[0] + 3, n[1], n[2]] for n in v["notes"]]) for v in SWING["parts"]])
s["parts"][0]["notes"] = [[0, 1, 67], [1, 1, 69], [2, 1, 71]] + s["parts"][0]["notes"]
s["drums"] = dict(SWING["drums"]); s["drums"]["hits"] = [[], [], [], [], [], [], [], []]
V.append(vec("extension 8: swing with a pickup", "the previous case after a 3-step pickup (extension 5). Pairs count from the bar lines, so "
             "the pickup's steps 0, 1, 2 sit at bar positions 13, 14, 15 (the second half of beat 4): stored step 1, an off-beat 8th, is the late one, and step 3 (the first downbeat) is on time", build(s)))
s = M.empty_song(); s["spq"] = 3; s["swing"] = 70
s["parts"][0]["notes"] = [[0, 1, 72], [1, 1, 74], [2, 1, 76], [3, 3, 77], [6, 2, 76], [8, 1, 74], [9, 3, 72]]
V.append(vec("extension 8: swing on a triplet grid", "a triplet-grid sequence with swing 70 stored: it decodes, but swing does nothing on a "
             "triplet grid, so there are no swung starts", build(s)))
# extension 9: glide. a bass line on voice 2 that glides: legato notes slide in, notes after a rest start cleanly, and a
# repeated pitch doesn't slide
s = M.empty_song()
s["parts"][0]["notes"] = [[0, 4, 72], [4, 4, 76], [8, 4, 79], [12, 4, 76]]
s["parts"][1]["notes"] = [[0, 4, 36], [4, 2, 43], [6, 2, 41], [10, 2, 36], [12, 2, 36], [14, 2, 39]]
s["parts"][1]["glide"] = True; s["parts"][1]["voice"] = 38
GLIDE = s
V.append(vec("extension 9: glide", "voice 2 glides (a 4-byte block with voice mask 0x0002). glides_from gives the pitch each note slides in from: "
             "43 and 41 run straight on from the note before; 36 at step 10 follows a rest, so it starts cleanly; 36 at step 12 repeats "
             "the pitch, so nothing slides; 39 slides from 36", build(s)))
s = dict(GROUPS, parts=[dict(v, glide=True) if k in GROUPS["groups"][0] else v for k, v in enumerate(GROUPS["parts"])])
V.append(vec("extension 9: glide on a voice group", "the voice-groups case with the chord part gliding: each voice of the group glides on "
             "its own line (mask 0x003c)", build(s)))

# extension 10: fast arp. a chord part cycled very fast; a stretch starts over where a note starts (the struck-again
# A minor) or the held notes change (C lets go of the F chord halfway)
s = M.empty_song(); s["parts"][1]["notes"] = []
s["parts"][0]["notes"] = [[0, 8, 72], [8, 8, 76], [16, 16, 79], [32, 16, 77], [48, 16, 76]]
s["parts"][1] = {"base": 48, "voice": 80, "chords": True, "fast": 20, "notes":
                 [[0, 16, 60], [0, 16, 64], [0, 16, 67], [16, 8, 57], [16, 8, 60], [16, 8, 64], [24, 8, 57], [24, 8, 60], [24, 8, 64],
                  [32, 16, 53], [32, 16, 57], [32, 8, 60], [48, 16, 55], [48, 16, 59], [48, 16, 62]]}
FAST = M.split_chords(s)
V.append(vec("extension 10: fast arp", "voices 2-4 are a voice group cycled through its held notes a step every 20 ms (a 4-byte block: the group's "
             "voice 2, then 20). held gives each stretch a player cycles, lowest note first: the A minor struck again at step 24 starts a new "
             "stretch, and the F chord's C letting go at step 40 leaves F and A. Without the extension: the chords play held", build(FAST)))
fb = M.b91decode(M.clean_text(build(FAST))[4:])
assert fb[-4:] == bytes([10, 2, 1, 20])
V.append(vec("extension 10: default speed, and a voice outside a group", "the previous case with the block's speed byte 0 (which means 20 ms) "
             "and a second entry naming voice 1, which isn't in a group, so it's ignored", hexs=(fb[:-4] + bytes([10, 4, 1, 0, 0, 50])).hex()))

# extension 11: vibrato
s = M.empty_song()
s["parts"][0]["notes"] = [[0, 4, 72], [4, 2, 74], [6, 2, 76], [8, 8, 79]]
s["parts"][0]["vib"] = {"depth": 30, "rate": 5.5, "delay": 300}
s["parts"][1]["notes"] = [[0, 8, 48], [8, 8, 43]]; s["parts"][1]["voice"] = 73; s["parts"][1]["vib"] = {"depth": 0}
VIB = s
V.append(vec("extension 11: vibrato", "voice 1 has vibrato 30 cents deep each way at 5.5 Hz, from 300 ms into each note, so only its longer notes have it; voice 2, a "
             "flute, has depth 0: no vibrato, not even the instrument's own. Without the extension: the same notes, with the instruments' own vibrato", build(s)))
vb = M.b91decode(M.clean_text(build(VIB))[4:])
assert vb[-6:] == bytes([11, 4, 0x06, 0x55, 0x10, 0x00])
V.append(vec("extension 11: entries to ignore", "voice 1 gets the first entry (every nibble at its top: 750 ms, 10.5 Hz, 300 cents); a second entry for "
             "voice 1, entries for voice 3 (not there) and part 15, and a leftover byte are ignored. Voice 2's depth 0 makes its delay and rate mean nothing",
             hexs=(vb[:-6] + bytes([11, 11, 0x0F, 0xFF, 0x06, 0x55, 0x26, 0x55, 0xF6, 0x55, 0x16, 0x50, 0x01])).hex()))
s = dict(GROUPS, parts=[dict(v, vib={"depth": 15, "rate": 6, "delay": 0}) if k in GROUPS["groups"][0] else v for k, v in enumerate(GROUPS["parts"])])
V.append(vec("extension 11: vibrato on a voice group", "the voice-groups case with vibrato on the chord part: one entry, naming the group's "
             "lowest voice, covers all four", build(s)))
gb = M.b91decode(M.clean_text(build(s))[4:])
assert gb[-4:] == bytes([11, 2, 0x20, 0x63])
V.append(vec("extension 11: named by another voice of the group", "the previous case with the entry naming voice 5: any voice of a group stands for all of it",
             hexs=(gb[:-2] + bytes([0x40, 0x63])).hex()))
s = dict(FAST, parts=[dict(v, vib={"depth": 50, "rate": 7, "delay": 100}) if k in FAST["groups"][0] else v for k, v in enumerate(FAST["parts"])])
V.append(vec("extension 11: vibrato on a fast arp", "the fast arp case with vibrato on top: it runs through the whole stretch", build(s)))

# edge cases a clean-room decoder found the spec quiet on (see the spec's notes on malformed blocks and ties)
s = M.empty_song()
s["parts"][0]["notes"] = [[0, 2, 72], [2, 2, 76], [4, 4, 79]]
s["drums"]["bars"] = 1; s["drums"]["hits"][0] = [0, 8]; s["drums"]["hits"][2] = [0, 4, 8, 12]; s["drums"]["order"] = [0, 0, 0, 0]
K0 = build(s)
assert "01" in M.b91decode(M.clean_text(K0)[4:]).hex()
V.append(vec("extension 1: no extra patterns", "a type 1 block with K = 0: only the main pattern, and a running order of 4 slots. The voice "
             "ends at step 8, but the drums play 4 bars, so the sequence is 64 steps long (without the extension: 16)", K0))
b7 = bytearray(M.b91decode(M.clean_text("sq1:MoRuVqxj00tc8jXj[CIAnBB8A")[4:])); b7[2] |= 16
V.append(vec("an experimental block", "the 7/8 case plus a type 0x80 block (the experimental range, 0x80-0xFE) of 4 bytes: "
             "skipped like any unknown type, so it plays exactly like the 7/8 case", hexs=bytes(b7).hex() + "800474657374"))
V.append(vec("a tie with no note sounding", "voice 1: a rest, then a tie, then a note. A tie with nothing sounding lengthens the "
             "silence, like a rest; encoders never write one, but decoders must read it",
             hexs="4450013c000303fb0b"))
V.append(vec("an empty known block", "the 7/8 case plus a type 1 block of length 0: a known block with no data is skipped, "
             "like an unknown one", hexs=M.b91decode(M.clean_text("sq1:MoRuVqxj00tc8jXj[CIAnBB8A")[4:]).hex()[:4]
             + "%02x" % (M.b91decode(M.clean_text("sq1:MoRuVqxj00tc8jXj[CIAnBB8A")[4:])[2] | 16)
             + M.b91decode(M.clean_text("sq1:MoRuVqxj00tc8jXj[CIAnBB8A")[4:]).hex()[6:] + "0100"))
V.append(vec("an instrument byte with its top bit set", "voice 1's instrument byte is 0x85: bit 7 is reserved and ignored, "
             "so it reads as instrument 5", hexs="445001" + "3c85" + "01" + "0b"))
V.append(vec("reject: a count over 16383", "voice 1's count is 0x81 0x80: a second count byte has its top bit clear (counts go to "
             "16383), so this is damage", hexs="445001" + "3c00" + "8180" + "08" * 10, error="damaged count"))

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
    vec("reject: bytes after the end", "the 7/8 case (no extensions) with one byte more: a core-only sequence ends after its drums",
        hexs=(M.text_bytes(C78) + bytes([0x41])).hex(), error="trailing bytes"),
    vec("reject: a text with a character too many", "the 7/8 case's text with a full stop after it: the bytes it decodes to don't encode back to "
        "the same text (not canonical), so it isn't the 7/8 case. In a chat message, the token rule tries it again without the full stop",
        text=C78 + ".", error="not canonical"),
    vec("reject: a block twice", "the 7/8 case with extension bit set and two swing blocks: each known type appears at most once",
        hexs=(bytes([0x44, M.text_bytes(C78)[1], M.text_bytes(C78)[2] | 16]) + M.text_bytes(C78)[3:] + bytes([8, 1, 50, 8, 1, 50])).hex(), error="repeated block"),
    vec("reject: two vibrato blocks", "the vibrato case with its type 11 block twice", hexs=(vb + vb[-6:]).hex(), error="block repeated"),
    vec("reject: 8 extra drum patterns", "a drum arrangement whose K is 8: at most 7 extra patterns", 
        hexs=(bytes([0x44, M.text_bytes(C78)[1], M.text_bytes(C78)[2] | 16]) + M.text_bytes(C78)[3:] + bytes([1, 1, 8])).hex(), error="K over 7"),
    vec("reject: nothing to play", "a header with no parts: a sequence of length 0", hexs="445000", error="empty"),
    vec("reject: over 10 minutes", "one whole note at 40 bpm on a 16th grid (6 s), repeated 100 times more by one long repeat: 101 notes, 606 s",
        hexs="4400013c00040ff1c400", error="over 10 minutes"),
]
V.append(vec("accept: exactly 10 minutes", "the previous case one note shorter: 100 whole notes at 40 bpm, 600 s, the longest a sequence may be",
             hexs="4400013c00040ff1c200"))
fb2 = bytearray(fb[:-4] + bytes([10, 2, 1, 5]))
V.append(vec("extension 10: a speed under 10 ms", "the fast arp case with a speed byte of 5: anything under 10 ms plays as 10", hexs=bytes(fb2).hex()))

out = {"about": "Test vectors for sq1 codec revision 4. Each vector gives an sq1: text (or raw payload bytes as hex) and what a decoder must "
                "produce: tempo, grid, steps per bar, the sequence length in grid steps, every voice's notes as [start step, length in steps, "
                "MIDI pitch] (ties already joined), and every drum hit over the whole length as [step, kit sound 0-7, soft 0/1] following the running "
                "order, which of each pattern's hits are soft, loop: true when header bit 7 asks for repeating, any levels (0-14, in 2 dB steps below full; full is left out), and any voice groups (voice numbers, from 1), and any message (as cleaned). swung_starts (extension 8: each note's start in steps, with swing; decimals, so compare within 1e-9) and glides_from (extension 9: the pitch each note slides in from, or null), and fast_arp (extension 10: per group, its first voice, ms per step, and held: each stretch the player cycles, as [start step, length, pitches low to high]), and vibrato (extension 11: cents each way, Hz, and ms before it starts). A voice is listed when it has notes or a trailing rest (ends_at); patterns lists the patterns the running order plays; fields that are empty or at their default are left out. Vectors with expect.error must be rejected; the label only says why. A text is read canonically (see SPEC.md, Text form): its bytes must encode back to the same text. Made by tests/make_vectors.py; checked by "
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
