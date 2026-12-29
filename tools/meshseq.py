#!/usr/bin/env python3
"""
meshseq - little sequences that fit in one short message.

Up to ten voices (one note at a time each, chords from voice groups) and
drums with a running order, encoded as "sq1:" text or sent as a datagram.
Lossy when converting from MIDI, exact after that: decoding plays back what
was encoded and nothing is generated or guessed. SPEC.md is the full
reference; this summary covers the core and the first extensions.

Codec revision 4, frozen at 1.0: later releases add only extension blocks that older decoders skip.

Standard library only (Python 3.8+).

SENDING
  As text (default): "sq1:" followed by the payload in basE91. Works in any
  app that can send text (MeshCore, Meshtastic, others).
  As a MeshCore channel datagram: the payload bytes in a MeshCore group data packet:
  sender name length (varuint), sender name, 0x44 (the format byte: sq1,
  revision 4) (the envelope MCO Advanced uses), then the send time (4 bytes,
  Unix seconds, little-endian), then the payload; 163 bytes in all. Clients that don't play sq1 never show basE91. Data type
  0x0180, registered to meshseq in MeshCore's number allocations.
  --datagram fits that size for a sender name (--name, else 12 characters).

PAYLOAD (sq1, codec revision 4)
  Core: header, voices, drums. Extensions: optional blocks after the drums
  that a player may skip.
  Header, 3 bytes:
    byte 0  high nibble = codec revision (4); low nibble = grid steps per
            quarter note (4 = 16th-note grid)
    byte 1  tempo, BPM - 40          (40-295 BPM)
    byte 2  parts: bit 0 voice 1, bit 1 voice 2, bit 2 drums,
            bit 3 a bar-length byte follows the header,
            bit 4 extension blocks follow the drums,
            bits 5-6 drum pattern length in bars minus 1 (1-4 bars),
            bit 7 loop: the sequence is meant to repeat until stopped (players
            may cap it); 0 plays once unless the listener asks to loop
  Bar length, only if bit 3 is set: 1 byte, grid steps per bar (1-255).
    Otherwise a bar is 4 beats (4 * grid steps per quarter). On a 16th grid
    12 is 3/4 (or 6/8), 14 is 7/8, 20 is 5/4. Only the length is stored.
  Each voice that's present, voice 1 first:
    byte    lowest note of its 29-semitone range (MIDI note number)
    byte    General MIDI instrument 0-127 (bit 7 is 0)
    n, the number of event bytes that follow: 1 byte if under 128, else
            2 bytes (n & 0x7F | 0x80, then n >> 7)
    n bytes of events:
      bits 7-3  code   0      rest
                       1-29   lowest note + 0..28 semitones
                       30     repeat (2 bytes, below)
                       31     tie: keep the previous note going
      bits 2-0  length index into DUR_STEPS, in grid steps:
                0:1 1:2 2:3 3:4 4:6 5:8 6:12 7:16
                (on a 16th grid: 16th, 8th, dotted 8th, quarter,
                 dotted quarter, half, dotted half, whole)
      repeat, x = count - 2, y = distance - 1 (in events):
        short, 2 bytes (count 2-17, distance 1-64):
              30<<3 | x>>1,  (x & 1)<<6 | y          (second byte < 0x80)
        long, 3 bytes (count 2-513, distance 1-512):
              30<<3 | x>>6,  0x80 | (x & 63)<<1 | y>>8,  y & 0xFF
        The decoder copies `count` events one at a time from `distance`
        events back, so a repeat may overlap the events it is producing.
  Drums, if present:
    byte    sound mask, bit k = kit sound k is used
    then for each sound in the mask, lowest first: ceil(P/8) bytes, where
    P = drum bars * steps per bar. Step s is bit s%8 of byte s//8.
    The sound mask may be 0 when only an arrangement's patterns have hits.
    Without an arrangement the pattern loops for the length of the sequence.
  Extensions, only if bit 4 is set: blocks to the end of the payload, each
    byte    type
    1-2     data length n (same form as a voice's count)
    n bytes of data. A player skips any type it doesn't know.
  Extension type 1, drum arrangement:
    byte    K, extra patterns (0-7; more is damage)
    K patterns, each a sound mask and bitmaps exactly like the main one
    then to the end of the block, the running order, one byte per run:
            pattern (0 = main, 1-K extra) << 5 | (run length - 1), runs 1-32.
    The order plays one pattern per slot and loops for the length of the
    sequence. A player without this extension loops the main pattern.
  Extension type 2, more voices:
    byte    mask, bit k = voice k + 3 is present (voices 3-10)
    then each present voice, lowest first, laid out exactly like a core
    voice. A player without this extension plays voices 1 and 2.
    MIDI export puts voice n on channel n (voice 10 on channel 11).
  Extension type 3, levels: one byte per part below full level,
    part << 4 | level. part 0-9 = voice 1-10, 15 = the drums; level 0-14
    in 2 dB steps below full (0 = -30 dB); 15 (full) is never written.
    A player without this extension plays everything at full level.
  Extension type 4, soft drum hits: groups to the end of the block, each
    byte    pattern (0 = main, 1-7 as in type 1)
    then a sound mask and bitmaps like a pattern's; a set bit makes that
    hit soft (10 dB down). Bits on empty steps are ignored. Applied after
    every block is read: blocks may come in any order. A player without
    this extension plays every hit full.
  Extension type 5, pickup: 1 byte, the grid steps before the first bar
    line (1 to a bar minus 1), for a tune that starts partway into a bar.
    Everything is stored from where the music starts, so playback ignores
    it; editors and MIDI export use it to put the bar lines in place.
    stored_of / musical_of convert between bar-aligned and stored songs.
  Extension types 6-11: voice groups, message, swing, glide, fast arp,
    vibrato (see SPEC.md). Each known type appears at most once.
  Decoders refuse bytes after a core-only sequence, a sequence with nothing
  to play, and one over MAX_SECONDS (10 minutes).
  Kit: 0 kick, 1 snare, 2 closed hat, 3 open hat, 4 clap, 5 low block,
       6 high block, 7 crash. The blocks are short, synthetic tones a fifth
       apart, for woodblock, rim, clave or cowbell parts; MIDI export writes
       them as GM 77 and 76 (low and high wood block). Toms on import land
       on them too.
  Velocity isn't stored per note: notes play at 127 times their voice's
  level, drum hits full or soft, times the drums' level.
  Length of the sequence: its longest part, either a voice (including
  trailing rests) or one pass of the drums (the pattern, or with an
  arrangement, pattern length * slots in the running order).

TEXT FORM
  "sq1:" + basE91(payload), standard basE91 alphabet
  (A-Z a-z 0-9 !#$%&()*+,./:;<=>?@[]^_`{|}~").

LOSSY CONVERSION RULES (MIDI to sq1)
  1. Voice 1 comes from the tracks/channels picked with -t/-c (default: every
     channel except drums); voice 2 from --t2/--c2 (default: none); drums
     from MIDI channel 10. With --split, one voice per track instead (up to
     10): the busiest track in the upper half by pitch is voice 1, the lowest
     track is voice 2, then the rest in file order, each with the track's own
     program change. The web composer imports this way by default.
  2. Note starts and ends snap to the grid (halves round up).
  3. Skyline, per voice: at each onset keep the highest note; a lower note
     that starts while a higher note is still sounding is dropped.
  4. Short gaps (< --min-rest steps) are absorbed into the previous note.
  5. Leading silence shared by all parts is removed in whole bars.
     The bar comes from the file's first time signature if it lands on the
     grid (--no-meter for 4 beats, --bar to set it).
  6. Each voice gets the 29-semitone range covering most of its notes;
     notes outside it move by whole octaves into it.
  7. Drums: hits snap to the grid and map to the 8-sound kit, then the song
     is cut into 1- to 4-bar windows. With --patterns 1 (default) the most
     common window becomes the loop. With up to 8, the most common windows
     become patterns and each window plays the nearest one (fewest hits
     different) in a running order.
  7b. Music that starts partway into its first bar (after whole bars of
     leading silence come off) gets a pickup (extension 5).
  8. Velocity: a drum hit under 0.6 x the file's loudest drum velocity
     comes in soft; each voice's average velocity (the drums': their full
     hits') against the loudest sets its level. Controllers, pitch bend
     and later program changes are dropped.
  9. If the result doesn't fit the text limit, whole bars are cut from the end.

USAGE
  py meshseq.py info song.mid
  py meshseq.py encode song.mid [more.mid ...] [options]
  py meshseq.py decode "sq1:..." -o out.mid      (or hex, or a .bin file)
"""

import argparse
import array
import cmath
import copy
import fractions
import functools
import itertools
import math
import operator
import os
import re
import struct
import time
from collections import Counter
from dataclasses import dataclass

__version__ = "1.1.1"  # this release; sq1-player.js has the same as SQ1.VERSION
REV = 4
EXT_ARRANGE = 1     # extension block type: drum arrangement
MAXPATS = 8         # drum patterns in an arrangement, the main one included
EXT_VOICES = 2      # extension block type: more voices (3-10)
MAXVOICES = 10
MAXEVENTS = 65535  # per voice, after repeats: far beyond any one message
EXT_LEVELS = 3      # extension block type: part levels
EXT_SOFT = 4        # extension block type: soft drum hits
EXT_PICKUP = 5      # extension block type: pickup (steps before the first bar line)
EXT_GROUPS = 6      # extension block type: voice groups (voices that make one chord part)
EXT_MESSAGE = 7     # extension block type: a message (a line of text that travels with the song)
EXT_SWING = 8       # extension block type: swing (the second step of each pair comes late)
EXT_GLIDE = 9       # extension block type: glide (voices that slide from note to note)
GLIDE_SEC, GLIDE_PER, GLIDE_MAX = 0.072, 0.008, 0.16  # a glide takes GLIDE_SEC + GLIDE_PER per semitone, at most GLIDE_MAX or half the note
EXT_FAST = 10       # extension block type: fast arp (a voice group cycled through its held notes, like a tracker's arpeggio)
FAST_MS = 20        # fast arp: the step time when the block says 0 (50 steps a second, a tracker's PAL tick)
FAST_MIN = 10       # fast arp: the shortest step; 1-9 ms play as 10
EXT_VIB = 11        # extension block type: vibrato (2 bytes per voice: voice << 4 | delay, rate << 4 | depth)
VIB_DEPTHS = [0, 5, 10, 15, 20, 30, 40, 50, 60, 75, 100, 125, 150, 200, 250, 300]  # cents each way
VIB_RATE0, VIB_RATE_STEP = 3, 0.5  # vibrato rate: 3 to 10.5 Hz
VIB_DELAY_STEP, VIB_RISE = 50, 200  # ms: the delay's steps, and the longest time the vibrato takes to grow to full depth
EXT_LAST = 11       # the highest extension type this revision defines: each of 1..EXT_LAST may appear once
MAX_SECONDS = 600   # decoders refuse a sequence longer than this (10 minutes)
MIN_LOOP_SECONDS = 1  # players don't loop a pass shorter than this; encoders don't set the loop bit on one
MIDI_BEND_RANGE = 24  # a fast arp's pitch bend range in exported MIDI, in semitones
MIDI_GLIDE_TIME = 8  # portamento time (controller 5) in exported MIDI; synths read it differently, this is short on most
MESSAGE_MAX = 40    # characters (code points) a message keeps
FULL_LEVEL = 15     # levels 0-15; each step below full is 2 dB quieter
SOFT_GAIN = 10 ** (-10 / 20)  # soft drum hits play 10 dB below full


def level_gain(L):
    return 1.0 if L is None or L >= FULL_LEVEL else 10 ** (-(FULL_LEVEL - max(0, L)) * 2 / 20)
# lowest note and instrument a new voice 3-10 starts with (matches the web composer)
EXTRA_VOICES = [(60, 4), (48, 89), (60, 11), (60, 73), (48, 48), (60, 56), (28, 33), (48, 24)]
HEADER_LEN = 3
PREFIX = "sq1:"
DEFAULT_VOICE = 81   # GM sawtooth lead
DEFAULT_VOICE2 = 38  # GM synth bass 1
DUR_STEPS = [1, 2, 3, 4, 6, 8, 12, 16]
DUR_NAMES_16 = ["1/16", "1/8", "1/8.", "1/4", "1/4.", "1/2", "1/2.", "1/1"]
DUR_NAMES_32 = ["1/32", "1/16", "1/16.", "1/8", "1/8.", "1/4", "1/4.", "1/2"]
SPAN = 29          # pitch codes 1..29
REP = 30
TIE = 31
SHORT_DIST = 64    # short repeat: 2 bytes, 2-17 events from 1-64 back
SHORT_REP = 17
MAXDIST = 512      # long repeat: 3 bytes, 2-513 events from 1-512 back
MAXREP = 513
MAXBYTES = 16383   # a voice's byte count is 1 byte under 128, else 2
KIT = ["kick", "snare", "closed hat", "open hat", "clap", "low block", "high block", "crash"]
KIT_GM = [36, 38, 42, 46, 39, 77, 76, 49]
# General MIDI drum notes -> kit sound. Unlisted notes are dropped.
GM_TO_KIT = {
    35: 0, 36: 0,                                  # kicks
    37: 1, 38: 1, 40: 1,                           # side stick, snares
    42: 2, 44: 2, 51: 2, 59: 2, 54: 2, 69: 2, 70: 2,  # closed/pedal hat, rides, shakers
    46: 3, 53: 3,                                  # open hat, ride bell
    39: 4,                                         # clap
    41: 5, 43: 5, 45: 5, 47: 5, 61: 5, 64: 5, 66: 5, 68: 5, 77: 5,  # low toms, low hand percussion, low block
    48: 6, 50: 6, 56: 6, 60: 6, 62: 6, 63: 6, 65: 6, 67: 6, 75: 6, 76: 6,  # high toms, cowbell, high hand perc, claves, high block
    49: 7, 52: 7, 55: 7, 57: 7,                    # crashes, china, splash
}
DEFAULT_TEXT_LIMIT = 130  # characters in a MeshCore channel message, prefix included
DATAGRAM_MAX = 163  # bytes in a MeshCore channel datagram that every tool sends (firmware 165, meshcore_py 163)
DATAGRAM_TYPE = 0x0180  # registered to meshseq (MeshCore docs/number_allocations.md)
SQ1_FORMAT_BYTE = 0x44  # the envelope's format byte: sq1, revision 4
DEFAULT_NAME_BYTES = 12  # the sender name length the size estimate assumes when it isn't given
NAME_MAX_BYTES = 64  # an envelope's sender name longer than this (UTF-8 bytes) is damage
NAME_MAX = 32        # a sender name is shown cleaned and cut to this many characters (code points)
TIME_BYTES = 4       # the send time after the format byte: Unix seconds, little-endian (0: unknown)


def _varuint(n):
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        out.append(b | (0x80 if n else 0))
        if not n:
            return bytes(out)


def datagram_budget(name_bytes=DEFAULT_NAME_BYTES):
    """Bytes left for the sq1 payload in a datagram, once the envelope holds a name of that many UTF-8 bytes."""
    return DATAGRAM_MAX - len(_varuint(name_bytes)) - name_bytes - 1 - TIME_BYTES


def clean_name(t):
    """A sender name as players show it: cleaned like a message (no control characters or direction overrides,
    whitespace to single spaces, trimmed) and cut to NAME_MAX characters. The player's cleanName."""
    s = re.sub(" {2,}", " ", _MSG_DROP.sub("", _MSG_SPACE.sub(" ", str(t or "")))).strip()
    return s[:NAME_MAX].strip()


def wrap_datagram(payload, name="", when=None):
    """The datagram's application data: the envelope (sender name, format byte), the send time (Unix seconds,
    now if not given) and the sq1 payload. The time makes every send unique: MeshCore drops a packet it has seen."""
    n = clean_name(name).encode("utf-8")
    t = int(time.time() if when is None else when) & 0xFFFFFFFF
    return _varuint(len(n)) + n + bytes([SQ1_FORMAT_BYTE]) + t.to_bytes(TIME_BYTES, "little") + bytes(payload)


def unwrap_datagram(data):
    """(sender name, send time, sq1 payload) from a datagram's application data. None when the envelope's format byte
    isn't sq1's (another app's format: show a placeholder). Raises ValueError for a damaged one. The player's
    unwrapDatagram."""
    data = bytes(data)
    if not data:
        raise ValueError("an empty datagram")
    n, i = data[0] & 0x7F, 1
    if data[0] & 0x80:
        if len(data) < 2 or data[1] & 0x80 or not data[1]:
            raise ValueError("the datagram's name length is damaged")
        n |= data[1] << 7
        i = 2
    if n > NAME_MAX_BYTES:
        raise ValueError("the datagram's sender name is too long, so it may be damaged")
    if i + n >= len(data):
        raise ValueError("the datagram is cut off")
    fmt = data[i + n]
    if fmt >> 4 != SQ1_FORMAT_BYTE >> 4:
        return None
    body = data[i + n + 1 + TIME_BYTES:]
    if len(data) < i + n + 1 + TIME_BYTES or not body:
        raise ValueError("the datagram is cut off")
    if body[0] >> 4 != fmt & 0x0F:
        raise ValueError("the datagram's format byte and its sequence name different revisions, so it may be damaged")
    when = int.from_bytes(data[i + n + 1:i + n + 1 + TIME_BYTES], "little")
    return clean_name(data[i:i + n].decode("utf-8", "replace")), when, body
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def rnd(x):
    """Round half up, matching JavaScript's Math.round in the web composer."""
    return int(math.floor(x + 0.5))


def note_name(p):
    return f"{NOTE_NAMES[p % 12]}{p // 12 - 1}"


# ------------------------------------------------------------------ basE91

B91 = ("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
       "!#$%&()*+,./:;<=>?@[]^_`{|}~\"")
B91_DEC = {c: i for i, c in enumerate(B91)}


def b91encode(data):
    b = n = 0
    out = []
    for byte in data:
        b |= byte << n
        n += 8
        if n > 13:
            v = b & 8191
            if v > 88:
                b >>= 13
                n -= 13
            else:
                v = b & 16383
                b >>= 14
                n -= 14
            out.append(B91[v % 91])
            out.append(B91[v // 91])
    if n:
        out.append(B91[b % 91])
        if n > 7 or b > 90:
            out.append(B91[b // 91])
    return "".join(out)


def b91decode(text):
    v = -1
    b = n = 0
    out = bytearray()
    for ch in text:
        if ch not in B91_DEC:
            raise ValueError(f"'{ch}' isn't a basE91 character")
        c = B91_DEC[ch]
        if v < 0:
            v = c
        else:
            v += c * 91
            b |= v << n
            n += 13 if (v & 8191) > 88 else 14
            while n > 7:
                out.append(b & 255)
                b >>= 8
                n -= 8
            v = -1
    if v >= 0:
        out.append((b | v << n) & 255)
    return bytes(out)


def to_text(payload):
    return PREFIX + b91encode(payload)


# ---------------------------------------------------------------- MIDI read

@dataclass
class SrcNote:
    start: int
    end: int
    pitch: int
    channel: int
    track: int
    velocity: int


@dataclass
class MidiFile:
    division: int
    tempos: list      # (tick, microseconds per quarter)
    timesigs: list    # (tick, numerator, denominator as a power of 2)
    names: dict       # track index -> name
    programs: dict    # (track, channel) -> first program change
    notes: list       # SrcNote
    ntracks: int


def _read_vlq(data, i):
    val = 0
    for _ in range(4):  # a MIDI variable-length number is at most 4 bytes
        if i >= len(data):
            raise ValueError("the MIDI file is cut off partway through")
        b = data[i]
        i += 1
        val = (val << 7) | (b & 0x7F)
        if not b & 0x80:
            return val, i
    raise ValueError("the MIDI file has a damaged length or time value")


def parse_midi(path):
    """Notes, tempos, track names, time signatures and programs from a MIDI file; ValueError if it's damaged."""
    try:
        return _parse_midi(path)
    except IndexError:
        raise ValueError("the MIDI file is cut off partway through")


def _parse_midi(path):
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"MThd":
        raise ValueError("not a standard MIDI file")
    hlen = struct.unpack(">I", data[4:8])[0]
    _fmt, ntrks, division = struct.unpack(">HHH", data[8:14])
    if division & 0x8000:
        raise ValueError("SMPTE time division isn't supported")

    i = 8 + hlen
    notes, tempos, names, timesigs, programs = [], [], {}, [], {}
    for t in range(ntrks):
        while i + 8 <= len(data) and data[i:i + 4] != b"MTrk":
            i += 8 + struct.unpack(">I", data[i + 4:i + 8])[0]
        if i + 8 > len(data):
            break
        tlen = struct.unpack(">I", data[i + 4:i + 8])[0]
        j, end = i + 8, min(i + 8 + tlen, len(data))
        i = end

        tick, status, active = 0, None, {}
        while j < end:
            delta, j = _read_vlq(data, j)
            tick += delta
            b = data[j]
            if b == 0xFF:  # meta
                mtype = data[j + 1]
                mlen, j = _read_vlq(data, j + 2)
                payload = data[j:j + mlen]
                j += mlen
                if mtype == 0x51 and mlen == 3 and int.from_bytes(payload, "big"):  # (a tempo of 0 is damage: skipped)
                    tempos.append((tick, int.from_bytes(payload, "big")))
                elif mtype == 0x58 and mlen >= 2:
                    timesigs.append((tick, payload[0], payload[1]))
                elif mtype == 0x03:
                    names[t] = payload.decode("latin-1").strip()
                elif mtype == 0x2F:
                    break
                continue
            if b in (0xF0, 0xF7):  # sysex
                slen, j = _read_vlq(data, j + 1)
                j += slen
                continue
            if b & 0x80:
                status = b
                j += 1
            elif status is None:
                raise ValueError(f"track {t}: data byte without status")
            kind, ch = status & 0xF0, status & 0x0F
            n = 1 if kind in (0xC0, 0xD0) else 2
            d = data[j:j + n]
            j += n
            if kind == 0xC0:
                programs.setdefault((t, ch), d[0] & 0x7F)
            if kind == 0x90 and d[1] > 0:
                active.setdefault((ch, d[0]), []).append((tick, d[1]))
            elif kind == 0x80 or (kind == 0x90 and d[1] == 0):
                stack = active.get((ch, d[0]))
                if stack:
                    s, v = stack.pop(0)
                    notes.append(SrcNote(s, tick, d[0], ch, t, v))
        for (ch, p), stack in active.items():  # notes never released
            for s, v in stack:
                notes.append(SrcNote(s, tick, p, ch, t, v))
    tempos.sort()
    timesigs.sort()
    return MidiFile(division, tempos, timesigs, names, programs, notes, ntrks)




# ---------------------------------------------------------------- the song
# A song is a plain dict, the same shape the web composer uses:
#   {"spq": 4, "bpm": 120,
#    "parts": [{"base": 60, "voice": 81, "notes": [[start, length, pitch], ...], "end": 0}, {...}],
#    "drums": {"bars": 2, "hits": [[step, ...] x 8]}}
# Steps are grid steps from the start; "end" (optional) keeps a trailing rest.

def empty_voice(k):
    if k >= 2:
        base, voice = EXTRA_VOICES[(k - 2) % 8]
        return {"base": base, "voice": voice, "notes": [], "end": 0}
    return {"base": 60, "voice": DEFAULT_VOICE, "notes": [], "end": 0} if k == 0 else \
           {"base": 31, "voice": DEFAULT_VOICE2, "notes": [], "end": 0}


def empty_hits():
    return [[] for _ in range(8)]


def empty_song():
    """bar: steps per bar, 0 = 4 beats. drums: hits is the main pattern, extra more patterns,
    order the running order of pattern indices (0 = main; empty = loop the main one)."""
    return {"spq": 4, "bpm": 120, "bar": 0, "parts": [empty_voice(0), empty_voice(1)],
            "drums": {"bars": 2, "hits": empty_hits(), "extra": [], "order": [], "soft": empty_hits(), "extraSoft": []}}


def last_note_end(notes):
    return max((s + l for s, l, p in notes), default=0)


def voice_length(v):
    return max(last_note_end(v["notes"]), v.get("end", 0) or 0)


def bar_steps(song):
    return song.get("bar") or 4 * song["spq"]


def meter_of(bar, spq):
    """(numerator, power-of-2 denominator) for a bar of `bar` grid steps, or None if no time signature fits."""
    for dd in range(2, 6):
        nn = bar * (1 << dd) / (4 * spq)
        if nn == int(nn) and 1 <= nn <= 255:
            return int(nn), dd
    return None


def meter_name(song):
    m = meter_of(bar_steps(song), song["spq"])
    return f"{m[0]}/{1 << m[1]}" if m else f"{bar_steps(song)} steps"


def bar_from_timesig(nn, dd, spq):
    """Grid steps per bar for a MIDI time signature, or 0 if it doesn't land on the grid."""
    steps = nn * 4 * spq / (1 << dd)
    return int(steps) if steps == int(steps) and 1 <= steps <= 255 else 0


def pat_steps(song):
    return song["drums"]["bars"] * bar_steps(song)


def hits_mask(hits, P):
    mask = 0
    for k, h in enumerate(hits):
        if any(s < P for s in h):
            mask |= 1 << k
    return mask


def drum_mask(song):
    return hits_mask(song["drums"]["hits"], pat_steps(song))


def drum_plan(song):
    """The drums as they play: (P, patterns in use with the main one first, their masks, running order).
    Unused patterns are dropped and the rest renumbered. None when no pattern has a hit."""
    d, P = song["drums"], pat_steps(song)
    extra = d.get("extra") or []
    order = [x for x in (d.get("order") or []) if x == 0 or 0 < x <= len(extra) and x < MAXPATS] or [0]
    used = sorted(set(x for x in order if x))
    pats = [d["hits"]] + [extra[x - 1] for x in used]
    xs = d.get("extraSoft") or []
    softs = [d.get("soft") or empty_hits()] + [xs[x - 1] if x - 1 < len(xs) else empty_hits() for x in used]
    order = [used.index(x) + 1 if x else 0 for x in order]
    masks = [hits_mask(h, P) for h in pats]
    if not any(masks):
        return None
    return P, pats, masks, order, softs


def drum_length(song):
    plan = drum_plan(song)
    return plan[0] * len(plan[3]) if plan else 0


def song_length(song):
    """As long as the longest part: a voice (with any trailing rest) or one pass of the drum running order."""
    return max([drum_length(song)] + [voice_length(p) for p in song["parts"]])


# ---- the drums as written: every hit at its own step, nothing repeating. The web composer edits drums this way and
# works out the patterns and running order from them, whichever way gives the shortest text; an import does the same
# here, so the composer and meshseq.py give the same bytes for the same file and picks.
MAX_STEPS = 4096  # the composer's limit on a composition's length, in grid steps


def drum_flat(song, total=None):
    """Every drum hit as written, over `total` steps (default: one pass of the running order): {"hits", "soft"},
    one list of steps per kit sound."""
    hits, soft = empty_hits(), empty_hits()
    for st, k, sf in drum_events(song, drum_length(song) if total is None else total):
        hits[k].append(st)
        if sf:
            soft[k].append(st)
    return {"hits": hits, "soft": soft}


def flat_end(f):
    return max((st + 1 for h in f["hits"] for st in h), default=0)


def derive_drums(song, f):
    """The drums `f` (see drum_flat) cut into equal slots of 1 to 4 bars, one pattern per different slot, the slots
    in order: they play exactly as written, with silent slots for as long as the voices go on. Of the cuts that don't
    make the sequence longer and need at most MAXPATS patterns, the one with the shortest payload wins (the shorter
    slot on a tie). If none keeps the length, the one that adds the least silence (to the end of its last slot) wins,
    as in the editor. None when no cut fits at all."""
    d0 = song["drums"]

    def make(bars, pats, order):
        d = {"bars": bars, "hits": pats[0][0], "soft": pats[0][1], "extra": [p[0] for p in pats[1:]],
             "extraSoft": [p[1] for p in pats[1:]], "order": order}
        if d0.get("level") is not None:
            d["level"] = d0["level"]
        return d

    end = flat_end(f)
    if not end:
        return make(d0.get("bars") or 2, [(empty_hits(), empty_hits())], [])
    bar = bar_steps(song)
    v_end = max([0] + [voice_length(v) for v in song["parts"]])
    total = max(v_end, end)
    longest = max(v_end, -(-total // bar) * bar)
    hs, ss = [set(h) for h in f["hits"]], [set(h) for h in f["soft"]]
    best = None
    for bars in range(1, 5):
        P = bars * bar
        n = -(-total // P)
        over = max(0, max(v_end, n * P) - longest)
        if n * P > MAX_STEPS:
            continue
        keys, pats, order = {}, [], []
        for i in range(n):
            hits = [[st for st in range(P) if i * P + st in hs[k]] for k in range(8)]
            soft = [[st for st in hits[k] if i * P + st in ss[k]] for k in range(8)]
            key = (tuple(map(tuple, hits)), tuple(map(tuple, soft)))
            if key not in keys:
                keys[key] = len(pats)
                pats.append((hits, soft))
            order.append(keys[key])
        if len(pats) > MAXPATS:
            continue
        d = make(bars, pats, order)
        try:
            size = len(encode_song(stored_of({**song, "drums": d}))[0])
        except ValueError:
            continue
        if best is None or (over, size) < (best[0], best[1]):
            best = (over, size, d)
    return best[2] if best else None


def literalize(song):
    """The drums written out the way they play (a looping pattern or running order, for the whole sequence), then
    cut again by derive_drums. Plays the same; often shorter."""
    d = derive_drums(song, drum_flat(song, song_length(song)))
    if d:
        song["drums"] = d
    return song


def lead_of(song):
    """Steps of the first bar before the music starts, for a song with a pickup (extension 5); 0 without one."""
    q, bar = int(song.get("pickup") or 0), bar_steps(song)
    return bar - q if 0 < q < bar else 0


def stored_of(m):
    """A pickup only says where the bar lines fall: the bytes start at the sequence's first step either way. Editors
    (and MIDI import) work on a "musical" song that starts at the first bar line; this turns it into the song to
    encode. Notes move back by the lead; drum patterns, written against the bars, are re-cut to start at the lead:
    each running-order slot becomes the end of its pattern followed by the start of the next (the same as
    storedOf in sq1-player.js, so both give the same bytes)."""
    lead = lead_of(m)
    if not lead:
        return m
    s = copy.deepcopy(m)
    d, P = s["drums"], pat_steps(s)
    for v in s["parts"]:
        v["notes"] = [[n[0] - lead, n[1], n[2]] for n in v["notes"] if n[0] >= lead]
        if v.get("end"):
            v["end"] = max(0, v["end"] - lead)
    pats = [d["hits"]] + list(d.get("extra") or [])
    softs = [d.get("soft") or empty_hits()] + list(d.get("extraSoft") or [])
    order = [x if x < len(pats) else 0 for x in d.get("order") or []] or [0]

    def piece(src, a, b):
        h = empty_hits()
        for k in range(8):
            h[k] += [st - lead for st in (src[a] if a < len(src) else empty_hits())[k] if lead <= st < P]
            h[k] += [st + P - lead for st in (src[b] if b < len(src) else empty_hits())[k] if st < lead]
        return h

    keys, out_p, out_s, out_order = {}, [], [], []
    for i, a in enumerate(order):
        b = order[(i + 1) % len(order)]
        if (a, b) not in keys:
            keys[(a, b)] = len(out_p)
            out_p.append(piece(pats, a, b))
            out_s.append(piece(softs, a, b))
        out_order.append(keys[(a, b)])
    if len(out_p) > MAXPATS:
        raise ValueError(f"with a pickup, this running order needs {len(out_p)} drum patterns, more than the {MAXPATS} a sequence can hold")
    d["hits"], d["soft"], d["extra"], d["extraSoft"] = out_p[0], out_s[0], out_p[1:], out_s[1:]
    d["order"] = out_order if d.get("order") else []
    return s


def musical_of(x):
    """The other way: a decoded song with a pickup, notes moved forward by the lead and the drums read back in
    bar-aligned windows."""
    lead = lead_of(x)
    if not lead:
        return x
    m = copy.deepcopy(x)
    d, P, period = m["drums"], pat_steps(m), drum_length(x)
    for v in m["parts"]:
        v["notes"] = [[n[0] + lead, n[1], n[2]] for n in v["notes"]]
        if v.get("end"):
            v["end"] += lead
    if period:
        slots = period // P
        win = [(empty_hits(), empty_hits()) for _ in range(slots)]
        for st, k, soft in drum_events(x, period):
            t = (st + lead) % period
            w = win[t // P]
            w[0][k].append(t % P)
            if soft:
                w[1][k].append(t % P)
        keys, pats, order = {}, [], []
        for h, sf in win:
            key = repr([sorted(a) for a in h]) + repr([sorted(a) for a in sf])
            if key not in keys:
                keys[key] = len(pats)
                pats.append(([sorted(a) for a in h], [sorted(a) for a in sf]))
            order.append(keys[key])
        d["hits"], d["soft"] = pats[0]
        d["extra"], d["extraSoft"] = [p[0] for p in pats[1:]], [p[1] for p in pats[1:]]
        d["order"] = order if slots > 1 else []
    return m


def drum_events(song, total):
    """Every drum hit in the first `total` steps, as (step, sound, soft): soft is 1 for a soft hit, else 0."""
    plan = drum_plan(song)
    out = []
    if not plan:
        return out
    P, pats, _, order, softs = plan
    soft_sets = [[set(x) for x in h] for h in softs]
    slot = t0 = 0
    while t0 < total:
        j = order[slot % len(order)]
        for k, steps in enumerate(pats[j]):
            out += [(t0 + s, k, 1 if s in soft_sets[j][k] else 0) for s in steps if s < P and t0 + s < total]
        slot += 1
        t0 += P
    return sorted(out)


def varint(n):
    return [n] if n < 128 else [0x80 | (n & 0x7F), n >> 7]


def split_steps(n):
    out = []
    while n > 0:
        d = max(x for x in DUR_STEPS if x <= n)
        out.append(d)
        n -= d
    return out


# ------------------------------------------------------------ encode/decode

def voice_events(v):
    """[(byte, steps, start, kind)] for one voice, before repeats are found."""
    ev = []
    cur = 0

    def rest(to):
        nonlocal cur
        for d in split_steps(to - cur):
            ev.append((DUR_STEPS.index(d), d, cur, "rest"))
            cur += d

    for s, l, p in sorted(v["notes"]):
        if s > cur:
            rest(s)
        t = s
        # a pitch outside the voice's range is moved into it by octaves; never let it collide with the repeat or tie codes
        pcode = fold(p, v["base"]) - v["base"] + 1
        for i, d in enumerate(split_steps(l)):
            code = TIE if i else pcode
            ev.append(((code << 3) | DUR_STEPS.index(d), d, t, "tie" if i else "note"))
            t += d
        cur = s + l
    if (v.get("end", 0) or 0) > cur:
        rest(v["end"])
    return ev


def repeat_bytes(L, D):
    x, y = L - 2, D - 1
    if L <= SHORT_REP and D <= SHORT_DIST:
        return [(REP << 3) | (x >> 1), ((x & 1) << 6) | y]
    return [(REP << 3) | (x >> 6), 0x80 | ((x & 63) << 1) | (y >> 8), y & 0xFF]


def pack_voice(ev):
    """Greedy repeat search, identical to the web composer's: at each event take the longest
    earlier match (ties go to the nearest); use it if it covers more events than it costs
    (2 bytes for a short repeat, 3 for a long one)."""
    out, toks = [], []
    i = 0
    while i < len(ev):
        best_l = best_d = 0
        for D in range(1, min(MAXDIST, i) + 1):
            L = 0
            while L < MAXREP and i + L < len(ev) and ev[i - D + L][0] == ev[i + L][0]:
                L += 1
            if L > best_l:
                best_l, best_d = L, D
                if L == MAXREP:
                    break
        if best_l > (2 if best_l <= SHORT_REP and best_d <= SHORT_DIST else 3):
            b = repeat_bytes(best_l, best_d)
            out += b
            toks.append(("repeat", b, best_l, best_d))
            i += best_l
        else:
            out.append(ev[i][0])
            toks.append((ev[i][3], [ev[i][0]], 1, 0))
            i += 1
    return out, toks


def pattern_bytes(hits, mask, P):
    out = bytearray([mask])
    for k, h in enumerate(hits):
        if mask & (1 << k):
            bm = bytearray((P + 7) // 8)
            for s in h:
                if s < P:
                    bm[s >> 3] |= 1 << (s & 7)
            out += bm
    return out


def plain_order(plan, voices):
    """The shortest running order that plays the same (see the web composer's plainOrder):
    None when a plain loop of the main pattern does."""
    P, pats, masks, o, softs = plan
    n = len(o)
    if voices >= P * n:
        for p in range(1, n):
            if n % p == 0 and all(x == o[i % p] for i, x in enumerate(o)):
                o = o[:p]
                break
    if o == [0]:
        return None
    used = sorted(set(x for x in o if x))
    return ([pats[0]] + [pats[x] for x in used], [masks[0]] + [masks[x] for x in used],
            [used.index(x) + 1 if x else 0 for x in o], [softs[0]] + [softs[x] for x in used])


def soft_bytes(index, hits, soft, P):
    """A soft-hits group for one pattern; only steps that are hits count. Empty when it has no soft hits."""
    sets = [set(s for s in h if s < P) for h in hits]
    marked = [[s for s in steps if s < P and s in sets[k]] for k, steps in enumerate(soft)]
    mask = hits_mask(marked, P)
    return bytes([index]) + pattern_bytes(marked, mask, P) if mask else b""


_MSG_SPACE = re.compile("[\t\n\r\v\f\u2028\u2029]")
_MSG_DROP = re.compile("[\u0000-\u001f\u007f-\u009f\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]")


def swing_unit(song):
    """Swing (type 8): how many grid steps the swung 8th (or, with swing16, 16th) is, or 0 where swing does nothing
    (no swing, a triplet grid, or a grid coarser than what swings)."""
    spq = song["spq"]
    d = 4 if song.get("swing16") else 2
    return spq // d if song.get("swing", 0) > 0 and spq % 3 and spq % d == 0 else 0


def swing_of(song):
    """How late the second 8th (or 16th) of each pair comes, in steps: up to a third of it (the pair splits 2 to 1)."""
    u = swing_unit(song)
    return u * min(song["swing"], 100) / 300 if u else 0


def swung_step(song, st, lead=None):
    """A stored step's time, in steps: with swing, the second 8th (or 16th) of each pair, counted from the bar lines
    (so a pickup counts from where its bar would begin), comes late, and the steps between move in proportion. The
    player's swungStep does the same, with the same arithmetic."""
    u = swing_unit(song)
    if not u:
        return st
    sh = swing_of(song)
    lead = lead_of(song) if lead is None else lead
    x = ((st + lead) % (2 * u) + 2 * u) % (2 * u)
    return st + (x * (u + sh) / u if x <= u else u + sh + (x - u) * (u - sh) / u) - x


def held_segments(notes):
    """Fast arp (type 10): notes ([s, l, p]) cut into stretches where the same pitches are held, as [s, l, pitches
    lowest first]; a stretch starts over wherever a note starts. The player's heldSegments does the same."""
    ev = sorted([(n[0], 1, n[2]) for n in notes] + [(n[0] + n[1], -1, n[2]) for n in notes], key=lambda e: e[0])
    held, segs, i = {}, [], 0
    while i < len(ev):
        t, struck = ev[i][0], False
        while i < len(ev) and ev[i][0] == t:
            _, d, p = ev[i]
            held[p] = held.get(p, 0) + d
            struck = struck or d > 0
            i += 1
        cur = sorted(p for p, c in held.items() if c > 0)
        if segs and not struck and segs[-1][1] == cur:
            continue
        segs.append((t, cur))
    return [[t, segs[j + 1][0] - t, cur] for j, (t, cur) in enumerate(segs[:-1]) if cur]


def play_parts(song):
    """The parts as they play: a fast arp group (type 10) becomes its first voice playing one note per held stretch,
    [s, l, lowest, (ms, semitones above it)], and its other voices go quiet. The player's playParts does the same."""
    fast = [ks for ks in song.get("groups") or [] if song["parts"][ks[0]].get("fast")]
    if not fast:
        return song["parts"]
    parts = list(song["parts"])
    for ks in fast:
        v0 = {key: val for key, val in song["parts"][ks[0]].items() if key != "glide"}
        segs = held_segments([n for k in ks for n in song["parts"][k]["notes"]])
        parts[ks[0]] = dict(v0, notes=[[s, l, c[0], (v0["fast"], [p - c[0] for p in c])] for s, l, c in segs])
        for k in ks[1:]:
            parts[k] = dict(song["parts"][k], notes=[])
    return parts


def vib_bytes(k, vib):
    """Vibrato (type 11) for voice index k as its 2 bytes. vib is {"depth": cents each way, "rate": Hz, "delay": ms};
    depth 0 is no vibrato at all, not even the instrument's own. The player's vibBytes does the same."""
    d = min(range(16), key=lambda i: (abs(VIB_DEPTHS[i] - vib["depth"]), i))
    nib = lambda x: max(0, min(15, rnd(x)))
    return [k << 4 | nib(vib["delay"] / VIB_DELAY_STEP), nib((vib["rate"] - VIB_RATE0) / VIB_RATE_STEP) << 4 | d] if d else [k << 4, 0]


def vib_of(a, b):
    """The vibrato 2 bytes of a type 11 block give."""
    if not b & 15:
        return {"depth": 0}
    return {"depth": VIB_DEPTHS[b & 15], "rate": VIB_RATE0 + VIB_RATE_STEP * (b >> 4), "delay": VIB_DELAY_STEP * (a & 15)}


def glide_froms(v):
    """Glide (type 9): for each of a voice's notes in time order, the pitch it slides in from, or None. In a voice that
    glides, a note slides from the one before it when that one ends as it starts, or later (legato), at another pitch;
    after a rest a note starts cleanly. The slide takes GLIDE_SEC + GLIDE_PER a semitone (at most GLIDE_MAX, or half the note). The player's glideFroms does the same."""
    if not v.get("glide"):
        return [None] * len(v["notes"])
    ns = v["notes"]
    return [ns[i - 1][2] if i and ns[i - 1][0] + ns[i - 1][1] >= n[0] and ns[i - 1][2] != n[2] else None
            for i, n in enumerate(ns)]


def clean_message(t):
    """A message as every sq1 tool keeps it (the editor's cleanMessage does the same): line breaks and tabs become
    spaces, other control characters and direction overrides are dropped, runs of spaces become one, and it's trimmed
    and cut to MESSAGE_MAX characters (code points)."""
    s = re.sub(" {2,}", " ", _MSG_DROP.sub("", _MSG_SPACE.sub(" ", str(t or "")))).strip()
    return s[:MESSAGE_MAX].strip()


SPREAD_NEW = 1000  # the cost of starting a new voice when spreading chords: more than any move, so only when a note must


def spread_chords(notes):
    """A chord part's notes ([s, l, p] each), spread over one-note-at-a-time voices: a list of note lists.

    Notes that start together are a chord: its notes go to the voices free by then in pitch order (top note to the
    highest voice, and so on down), so the lines never cross, each line moving as little as it can in that order. A note
    no voice can take (none free, or the line would span more than 29 semitones) starts a new voice. A note under a
    same-pitch note that starts later is cut short there. The editor's spreadChords does exactly the same, so both give
    the same bytes.
    """
    ns = sorted(([n[0], n[1], n[2]] for n in notes), key=lambda n: (n[0], -n[2]))
    held = {}
    for n in ns:
        m = held.get(n[2])
        if m is not None and m[0] + m[1] > n[0]:
            m[1] = n[0] - m[0]
        held[n[2]] = n
    live = [n for n in ns if n[1] > 0]
    lines = []  # [notes, end, last, lo, hi]
    a = 0
    while a < len(live):
        b = a
        while b < len(live) and live[b][0] == live[a][0]:
            b += 1
        G, s, a = live[a:b], live[a][0], b  # a chord, highest first
        free = sorted((i for i, v in enumerate(lines) if v[1] <= s), key=lambda i: (-lines[i][2], i))
        n, m = len(G), len(free)

        def fits(i, j):
            v = lines[free[j]]
            return max(v[4], G[i][2]) - min(v[3], G[i][2]) <= 28

        def move(i, j):
            return abs(G[i][2] - lines[free[j]][2])

        inf = float("inf")  # the cheapest in-order match of the chord's notes to the free voices (both highest first)
        C = [[(0 if j else i * SPREAD_NEW) for j in range(m + 1)] for i in range(n + 1)]
        for i in range(1, n + 1):
            for j in range(1, m + 1):
                take = C[i - 1][j - 1] + move(i - 1, j - 1) if fits(i - 1, j - 1) else inf
                C[i][j] = min(take, C[i][j - 1], C[i - 1][j] + SPREAD_NEW)
        to = [-1] * n
        i, j = n, m
        while i > 0:  # ties: leave the lower voice free, then take, then a new voice
            if j > 0 and C[i][j] == C[i][j - 1]:
                j -= 1
            elif j > 0 and fits(i - 1, j - 1) and C[i][j] == C[i - 1][j - 1] + move(i - 1, j - 1):
                to[i - 1] = free[j - 1]
                i, j = i - 1, j - 1
            else:
                i -= 1
        for k, x in enumerate(G):
            if to[k] < 0:
                lines.append([[], 0, x[2], x[2], x[2]])
                to[k] = len(lines) - 1
            v = lines[to[k]]
            v[0].append(x)
            v[1], v[2], v[3], v[4] = x[0] + x[1], x[2], min(v[3], x[2]), max(v[4], x[2])
    return [v[0] for v in lines]


def encode_song(song):
    """Returns (payload bytes, truncated flag)."""
    spq = song["spq"]
    if not 1 <= spq <= 15:
        raise ValueError("grid steps per quarter must be 1-15")
    for v in song["parts"]:
        if v["notes"] and not 0 <= v["base"] <= 128 - SPAN:
            raise ValueError("a voice's lowest note must be 0-99")
    packed = [pack_voice(voice_events(v)) for v in song["parts"]]
    bar = max(1, min(255, rnd(bar_steps(song))))
    plan = drum_plan(song)
    arr = plan and plain_order(plan, max(voice_length(v) for v in song["parts"]))
    parts = extra = 0
    for k, v in enumerate(song["parts"][:MAXVOICES]):
        if voice_events(v):
            if k < 2:
                parts |= 1 << k
            else:
                extra |= 1 << (k - 2)
    if bar != 4 * spq:
        parts |= 8
    if plan:
        parts |= 4 | ((max(1, min(4, song["drums"]["bars"])) - 1) << 5)
    levels = []
    for k, v in enumerate(song["parts"][:MAXVOICES]):
        L = v.get("level")
        if voice_events(v) and L is not None and L < FULL_LEVEL:
            levels.append((k << 4) | max(0, min(14, L)))
    dl = song["drums"].get("level")
    if plan and dl is not None and dl < FULL_LEVEL:
        levels.append((15 << 4) | max(0, min(14, dl)))
    soft_data = b""
    if plan:
        pats_w, softs_w = (arr[0], arr[3]) if arr else ([plan[1][0]], [plan[4][0]])
        for j, h in enumerate(pats_w):
            soft_data += soft_bytes(j, h, softs_w[j], plan[0])
    pickup = int(song.get("pickup") or 0)
    has_pickup = 0 < pickup < bar_steps(song)
    # voice groups: each a mask of the voices in it that have notes; a group needs two
    group_data, fast_data, fast_voices = [], [], set()
    for ks in song.get("groups") or []:
        m = n = 0
        for k in ks:
            if k < min(MAXVOICES, len(song["parts"])) and voice_events(song["parts"][k]) and not m & (1 << k):
                m |= 1 << k
                n += 1
        if n >= 2:
            group_data += [m & 0xFF, m >> 8]
            # fast arp (type 10): the group's lowest voice and the step time in ms
            f = next((song["parts"][k].get("fast") for k in ks if k < len(song["parts"]) and song["parts"][k].get("fast")), None)
            if f:
                fast_data += [(m & -m).bit_length() - 1, max(FAST_MIN, min(255, rnd(f)))]
                fast_voices.update(k for k in range(MAXVOICES) if m & (1 << k))
    # vibrato (type 11): 2 bytes per voice; a group takes one entry, on its lowest voice
    vib_data, vib_sets = [], [[k for k in range(MAXVOICES) if (group_data[i] | group_data[i + 1] << 8) & (1 << k)] for i in range(0, len(group_data), 2)]
    in_sets = {k for ks in vib_sets for k in ks}
    vib_sets += [[k] for k, v in enumerate(song["parts"]) if k not in in_sets and k < MAXVOICES and voice_events(v) and v["notes"]]
    for ks in sorted(vib_sets):
        vib = next((song["parts"][k]["vib"] for k in ks if song["parts"][k].get("vib")), None)
        if vib:
            vib_data += vib_bytes(ks[0], vib)
    msg_data = list(clean_message(song.get("message")).encode("utf-8"))  # a message (type 7)
    swing = max(0, min(100, rnd(song.get("swing") or 0)))  # swing (type 8)
    glide_mask = 0  # glide (type 9): the voices that slide from note to note
    for k, v in enumerate(song["parts"]):
        if v.get("glide") and k not in fast_voices and k < MAXVOICES and voice_events(v) and v["notes"]:  # not in a fast arp
            glide_mask |= 1 << k
    if arr or extra or levels or soft_data or has_pickup or group_data or msg_data or swing or glide_mask or fast_data or vib_data:
        parts |= 16
    if song.get("loop"):
        parts |= 128
    out = bytearray([(REV << 4) | spq, max(40, min(295, rnd(song["bpm"]))) - 40, parts])
    if parts & 8:
        out.append(bar)
    truncated = False

    def voice_bytes(k):
        nonlocal truncated
        v = song["parts"][k]
        b, toks = packed[k]
        while len(b) > MAXBYTES:
            t = toks.pop()
            del b[len(b) - len(t[1]):]
            truncated = True
        if not 0 <= v["voice"] <= 127:
            raise ValueError("instruments are General MIDI numbers, 0-127")
        return bytes([v["base"], v["voice"] & 0x7F] + varint(len(b))) + bytes(b)

    for k in (0, 1):
        if parts & (1 << k):
            out += voice_bytes(k)
    if plan:
        P = plan[0]
        out += pattern_bytes(plan[1][0], plan[2][0], P)
    if arr:
        pats, masks, order, _ = arr
        data = bytearray([len(pats) - 1])
        for j in range(1, len(pats)):
            data += pattern_bytes(pats[j], masks[j], P)
        i = 0
        while i < len(order):
            run = 1
            while run < 32 and i + run < len(order) and order[i + run] == order[i]:
                run += 1
            data.append((order[i] << 5) | (run - 1))
            i += run
        out += bytes([EXT_ARRANGE] + varint(len(data))) + data
    if extra:
        data = bytearray([extra])
        for k in range(2, MAXVOICES):
            if extra & (1 << (k - 2)):
                data += voice_bytes(k)
        out += bytes([EXT_VOICES] + varint(len(data))) + data
    if levels:
        out += bytes([EXT_LEVELS] + varint(len(levels)) + levels)
    if soft_data:
        out += bytes([EXT_SOFT] + varint(len(soft_data))) + soft_data
    if has_pickup:
        out += bytes([EXT_PICKUP, 1, pickup])
    if group_data:
        out += bytes([EXT_GROUPS] + varint(len(group_data)) + group_data)
    if msg_data:
        out += bytes([EXT_MESSAGE] + varint(len(msg_data)) + msg_data)
    if swing:  # 8th swing unless it says 16ths
        out += bytes([EXT_SWING, 2, swing, 1] if song.get("swing16") else [EXT_SWING, 1, swing])
    if glide_mask:
        out += bytes([EXT_GLIDE, 2, glide_mask & 0xFF, glide_mask >> 8])
    if fast_data:
        out += bytes([EXT_FAST] + varint(len(fast_data)) + fast_data)
    if vib_data:
        out += bytes([EXT_VIB, len(vib_data)] + vib_data)
    return bytes(out), truncated


def decode_song(b, own=False):
    """A song from payload bytes. Strict about what only damage or a mistake produces: bytes after a core-only
    sequence, a known block twice, more than 7 extra patterns, nothing to play, or more than MAX_SECONDS of it. own
    (reading back our own work in progress) skips the last two. The player's decodeBytes does the same."""
    if len(b) < HEADER_LEN:
        raise ValueError("that's too short to be a sequence")
    rev, spq = b[0] >> 4, b[0] & 0x0F
    if spq == 0:
        raise ValueError("the header's grid value is 0")
    if rev > REV:
        raise ValueError(f"this sequence uses codec revision {rev}; this script reads revisions up to {REV}")
    if rev < REV:
        raise ValueError("this isn't an sq1 sequence this script can read (its header names an unknown revision), so it may be damaged")
    song = empty_song()
    song["spq"], song["bpm"] = spq, b[1] + 40
    song["drums"]["bars"] = ((b[2] >> 5) & 3) + 1
    if b[2] & 128:
        song["loop"] = True
    i = 3
    limit = len(b)

    def need(n):
        if i + n > limit:
            raise ValueError("this sequence is cut off partway through")

    if b[2] & 8:
        need(1)
        if not b[3]:
            raise ValueError("the header's bar length is 0")
        song["bar"] = b[3]
        i += 1

    def read_voice(v):
        nonlocal i
        need(3)
        v["base"], v["voice"], n = b[i], b[i + 1] & 0x7F, b[i + 2]
        if v["base"] > 128 - SPAN:
            raise ValueError("this sequence has a pitch range above the highest MIDI note, so it may be damaged")
        i += 3
        if n & 0x80:
            need(1)
            if b[i] & 0x80:
                raise ValueError(DAMAGED_COUNT)
            n = (n & 0x7F) | (b[i] << 7)
            i += 1
        need(n)
        ev = []
        j = 0
        while j < n:
            x = b[i + j]
            code, d = x >> 3, x & 7
            if code == REP:
                if j + 1 >= n:
                    raise ValueError("this sequence ends in the middle of a repeat")
                y = b[i + j + 1]
                j += 1
                if y & 0x80:
                    if j + 1 >= n:
                        raise ValueError("this sequence ends in the middle of a repeat")
                    z = b[i + j + 1]
                    j += 1
                    L, D = ((d << 6) | ((y >> 1) & 63)) + 2, (((y & 1) << 8) | z) + 1
                else:
                    L, D = ((d << 1) | ((y >> 6) & 1)) + 2, (y & 63) + 1
                frm = len(ev) - D
                if frm < 0:
                    raise ValueError("a repeat points before the start of its voice")
                for q in range(L):
                    ev.append(ev[frm + q])
            else:
                ev.append((code, DUR_STEPS[d]))
            if len(ev) > MAXEVENTS:
                raise ValueError("this sequence is far too long to play (over 65,535 events in one voice)")
            j += 1
        i += n
        cur, last = 0, False
        for code, steps in ev:
            if code == TIE:
                if last:
                    s, l, p = v["notes"][-1]
                    v["notes"][-1] = [s, l + steps, p]
            elif code:
                v["notes"].append([cur, steps, v["base"] + code - 1])
                last = True
            else:
                last = False
            cur += steps
        if cur > last_note_end(v["notes"]):
            v["end"] = cur

    for k in (0, 1):
        if b[2] & (1 << k):
            read_voice(song["parts"][k])
    P = pat_steps(song)
    nb = (P + 7) // 8

    def read_pattern(hits):
        nonlocal i
        need(1)
        mask = b[i]
        i += 1
        for k in range(8):
            if mask & (1 << k):
                need(nb)
                hits[k] = [s for s in range(P) if b[i + (s >> 3)] & (1 << (s & 7))]
                i += nb

    if b[2] & 4:
        read_pattern(song["drums"]["hits"])
    if not b[2] & 16 and i < len(b):
        raise ValueError("this sequence has extra bytes after its end, so it may have been changed or damaged")
    if b[2] & 16:
        seen = set()  # each known block type once
        pend_levels, pend_soft, pend_groups, pend_glide, pend_fast, pend_vib = {}, {}, [], 0, [], []  # applied after every block is read: blocks may come in any order
        while i < len(b):
            need(2)
            typ, n = b[i], b[i + 1]
            i += 2
            if 1 <= typ <= EXT_LAST:
                if typ in seen:
                    raise ValueError("this sequence has a part twice (a repeated block), so it may be damaged")
                seen.add(typ)
            if n & 0x80:
                need(1)
                if b[i] & 0x80:
                    raise ValueError(DAMAGED_COUNT)
                n = (n & 0x7F) | (b[i] << 7)
                i += 1
            need(n)
            end = i + n
            if typ == EXT_ARRANGE and n:
                K = b[i]
                if K > MAXPATS - 1:
                    raise ValueError("this sequence names more than 8 drum patterns, so it may be damaged")
                i += 1
                limit = end
                extra = []
                for _ in range(K):
                    h = empty_hits()
                    read_pattern(h)
                    extra.append(h)
                limit = len(b)
                order = []
                for x in b[i:end]:
                    order += [x >> 5 if x >> 5 <= K else 0] * ((x & 31) + 1)
                song["drums"]["extra"], song["drums"]["order"] = extra, order
            elif typ == EXT_VOICES and n:
                mask = b[i]
                i += 1
                limit = end
                for k in range(8):
                    if mask & (1 << k):
                        while len(song["parts"]) < k + 3:
                            song["parts"].append(empty_voice(len(song["parts"])))
                        read_voice(song["parts"][k + 2])
                limit = len(b)
            elif typ == EXT_LEVELS:
                for x in b[i:end]:
                    pend_levels[x >> 4] = x & 15
            elif typ == EXT_SOFT:
                limit = end
                while i < end:
                    need(1)
                    j = b[i]
                    i += 1
                    h = empty_hits()
                    read_pattern(h)
                    pend_soft[j] = h
                limit = len(b)
            elif typ == EXT_FAST:
                for j in range(i, end - 1, 2):
                    pend_fast.append((b[j], b[j + 1]))  # a voice of the group, then ms per step
            elif typ == EXT_VIB:
                for j in range(i, end - 1, 2):
                    pend_vib.append((b[j], b[j + 1]))  # voice and delay, then rate and depth
            elif typ == EXT_GLIDE and n >= 2:
                pend_glide |= b[i] | (b[i + 1] << 8)  # a voice mask, low byte first
            elif typ == EXT_SWING and n:
                if b[i]:
                    song["swing"] = min(b[i], 100)
                    if n >= 2 and b[i + 1] == 1:
                        song["swing16"] = True
            elif typ == EXT_MESSAGE:
                m = clean_message(bytes(b[i:end]).decode("utf-8", errors="replace"))
                if m:
                    song["message"] = m
            elif typ == EXT_GROUPS:
                for j in range(i, end - 1, 2):
                    pend_groups.append(b[j] | (b[j + 1] << 8))  # a voice mask per group, low byte first
            elif typ == EXT_PICKUP and n:
                if 1 <= b[i] < bar_steps(song):  # steps before the first bar line; 0 or a whole bar or more means none
                    song["pickup"] = b[i]
            i = end  # unknown blocks are skipped
        for k, L in pend_levels.items():
            if L >= FULL_LEVEL:
                continue
            if k == 15:
                song["drums"]["level"] = L
            elif k < len(song["parts"]):
                song["parts"][k]["level"] = L
        # voice groups: at least two voices that are there; a voice belongs to one group at most
        in_group, groups = set(), []
        for m in pend_groups:
            ks = [k for k in range(MAXVOICES) if m & (1 << k) and k < len(song["parts"]) and song["parts"][k]["notes"] and k not in in_group]
            if len(ks) >= 2:
                in_group.update(ks)
                groups.append(ks)
        if groups:
            song["groups"] = groups
        for k, v in enumerate(song["parts"]):  # glide (type 9)
            if pend_glide & (1 << k) and v["notes"]:
                v["glide"] = True
        for k, ms in pend_fast:  # fast arp (type 10): on the group holding the voice it names, kept on its first voice
            g = next((ks for ks in groups if k in ks), None)
            if g and not song["parts"][g[0]].get("fast"):
                song["parts"][g[0]]["fast"] = max(FAST_MIN, ms or FAST_MS)  # 1-9 ms play as 10
        for x, y in pend_vib:  # vibrato (type 11): on the voice it names, or every voice of its group; a second entry is ignored
            k = x >> 4
            if k < len(song["parts"]) and song["parts"][k]["notes"] and not song["parts"][k].get("vib"):
                for j in next((ks for ks in groups if k in ks), [k]):
                    song["parts"][j]["vib"] = vib_of(x, y)
        for j, h in pend_soft.items():
            pat = song["drums"]["hits"] if j == 0 else (song["drums"]["extra"][j - 1] if j - 1 < len(song["drums"]["extra"]) else None)
            if pat is None:
                continue  # a pattern that doesn't exist
            soft = [[s for s in steps if s in pat[k]] for k, steps in enumerate(h)]
            if j == 0:
                song["drums"]["soft"] = soft
            else:
                xs = song["drums"]["extraSoft"]
                while len(xs) < j:
                    xs.append(empty_hits())
                xs[j - 1] = soft
    if not own:
        length = song_length(song)
        if not length:
            raise ValueError("this sequence has no notes or drum hits to play")
        if pass_seconds(song) > MAX_SECONDS:
            raise ValueError(f"this sequence runs over {MAX_SECONDS // 60} minutes, which players refuse, so it may be damaged")
    return song


def pass_seconds(song):
    """One pass of the song, in seconds."""
    return song_length(song) * 60 / song["bpm"] / song["spq"]


def loops(song):
    """Whether a player should loop it: the loop bit, on a pass of at least MIN_LOOP_SECONDS."""
    return bool(song.get("loop")) and pass_seconds(song) >= MIN_LOOP_SECONDS


def fold(p, base):
    while p < base:
        p += 12
    while p >= base + SPAN:
        p -= 12
    return p


# --------------------------------------------------------------- MIDI write

def _vlq(n):
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    return bytes(reversed(out))


def write_midi(path, song, velocity=127):
    """Voice n on channel n (voice 10 on channel 11), drums on channel 10; a voice group plays on its first voice's
    channel. `song` is as decoded; with a pickup, everything starts that far into the first bar, so the bars line up
    in other software."""
    spq = song["spq"]
    division = spq * 120
    tick = division // spq
    off = lead_of(song)
    tk = lambda st: off * tick + rnd(swung_step(song, st) * tick)  # a step's tick, swung (type 8)
    total = song_length(song)
    events = []  # (tick, order, bytes)
    own = list(range(len(song["parts"])))  # a voice group plays on its first voice's channel
    for ks in song.get("groups") or []:
        for k in ks:
            own[k] = ks[0]
    chan = lambda k: own[k] if own[k] < 9 else own[k] + 1  # channel 10 is the drums
    # a fast arp (type 10): one held note whose pitch bend jumps to each step's offset (bend range ±24 semitones on its
    # channel), so a GM synth steps the pitch without a new attack; a chord wider than 24 semitones: a note per step
    arp_ticks = lambda ms: max(1, rnd(ms / 1000 * song["bpm"] / 60 * spq * tick))
    bend_chans = set()

    def bend(ch, semis):
        b = max(0, min(16383, 8192 + rnd(semis / MIDI_BEND_RANGE * 8192)))
        return bytes([0xE0 | ch, b & 0x7F, b >> 7])
    for k, v in enumerate(play_parts(song)):
        ch = chan(k)
        # a gliding voice: a note-off goes after the next note-on only where that note slides in (a different pitch),
        # so synths glide on the overlap; before a repeated pitch it stays first, or the repeat would be cut off
        fr = glide_froms(v)
        slides = {n[0] for n, f in zip(v["notes"], fr) if f is not None}
        for n in v["notes"]:
            s, l, p = n[0], n[1], n[2]
            if len(n) < 4:
                events.append((tk(s), 1, bytes([0x90 | ch, p, velocity])))
                events.append((tk(s + l), 2 if s + l in slides else 0, bytes([0x80 | ch, p, 0])))
                continue
            ms, offs = n[3]  # a fast arp (type 10)
            t, t1, dt, i = tk(s), tk(s + l), arp_ticks(ms), 0
            if max(offs) <= MIDI_BEND_RANGE:
                bend_chans.add(ch)
                events.append((t, 1, bytes([0x90 | ch, p, velocity])))
                events.append((t1, 0, bytes([0x80 | ch, p, 0])))
                while t < t1:
                    if not i or offs[i % len(offs)] != offs[(i - 1) % len(offs)]:
                        events.append((t, 0.5, bend(ch, offs[i % len(offs)])))
                    t += dt
                    i += 1
                continue
            if ch in bend_chans:  # an earlier stretch bent this channel: back to centre
                events.append((t, 0.5, bend(ch, 0)))
            while t < t1:
                q = p + offs[i % len(offs)]
                events.append((t, 1, bytes([0x90 | ch, q, velocity])))
                events.append((min(t + dt, t1), 0, bytes([0x80 | ch, q, 0])))
                t += dt
                i += 1
    # vibrato (type 11) as the modulation wheel (controller 1): 127 is about 50 cents on a GM synth. On after each note's
    # delay, back to 0 at the next note; a channel has one wheel, so in a voice group it follows the chord's latest note
    for k, v in enumerate(song["parts"]):
        vib = v.get("vib")
        if own[k] != k or not vib or not vib["depth"] or not v["notes"]:
            continue
        ns = [n for j, w in enumerate(song["parts"]) if own[j] == k for n in w["notes"]]
        cc, on = min(127, rnd(vib["depth"] / 50 * 127)), False
        wait, starts = rnd(vib["delay"] / 1000 * song["bpm"] / 60 * spq * tick), sorted({n[0] for n in ns})
        for i, st in enumerate(starts):
            if on and wait:
                events.append((tk(st), 0.5, bytes([0xB0 | chan(k), 1, 0])))
                on = False
            t = tk(st) + wait
            if not on and (i + 1 == len(starts) or t < tk(starts[i + 1])) and t < tk(max(n[0] + n[1] for n in ns if n[0] <= st)):
                events.append((t, 0.5, bytes([0xB0 | chan(k), 1, cc])))
                on = True
    for s, k, soft in drum_events(song, total):  # soft hits: velocity 71, about 10 dB down on a GM synth
        events.append((tk(s), 1, bytes([0x99, KIT_GM[k], 71 if soft else velocity])))
        events.append((tk(s + 1), 0, bytes([0x89, KIT_GM[k], 0])))
    events.sort(key=lambda e: (e[0], e[1]))

    trk = bytearray()
    trk += b"\x00\xFF\x51\x03" + rnd(60_000_000 / song["bpm"]).to_bytes(3, "big")
    meter = meter_of(bar_steps(song), spq)
    if meter:
        trk += b"\x00\xFF\x58\x04" + bytes([meter[0], meter[1], 24, 8])
    for k, v in enumerate(song["parts"]):
        if own[k] == k:
            trk += b"\x00" + bytes([0xC0 | chan(k), v["voice"] & 0x7F])
    cc7 = lambda L: rnd(127 * math.sqrt(level_gain(L)))  # levels as channel volume (GM applies it as a square law)
    for k, v in enumerate(song["parts"]):
        if own[k] == k and v.get("level") is not None and v["level"] < FULL_LEVEL:
            trk += b"\x00" + bytes([0xB0 | chan(k), 7, cc7(v["level"])])
    dl = song["drums"].get("level")
    if dl is not None and dl < FULL_LEVEL:
        trk += b"\x00" + bytes([0xB9, 7, cc7(dl)])
    for ch in sorted(bend_chans):  # a fast arp's channel: bend range ±24 semitones (RPN 0, then the null RPN)
        for cc, val in ((101, 0), (100, 0), (6, MIDI_BEND_RANGE), (38, 0), (101, 127), (100, 127)):
            trk += b"\x00" + bytes([0xB0 | ch, cc, val])
    for k, v in enumerate(song["parts"]):  # glide as portamento: on (controller 65), with a short time (controller 5)
        if own[k] == k and any(own[j] == k and w.get("glide") for j, w in enumerate(song["parts"])):
            trk += b"\x00" + bytes([0xB0 | chan(k), 65, 127]) + b"\x00" + bytes([0xB0 | chan(k), 5, MIDI_GLIDE_TIME])
    last = 0
    for t, _, msg in events:
        trk += _vlq(t - last) + msg
        last = t
    trk += _vlq(max(last, (off + total) * tick) - last) + b"\xFF\x2F\x00"
    with open(path, "wb") as f:
        f.write(b"MThd" + struct.pack(">IHHH", 6, 0, 1, division))
        f.write(b"MTrk" + struct.pack(">I", len(trk)) + trk)


# ---------------------------------------------------- MIDI to sq1 (lossy)

def extract_line(midi, spq, pick, min_rest=2, low=False):
    """Skyline melody in absolute grid steps: [[start, end, pitch, velocity], ...]. low: the bottom note instead (a
    bass line under chords): the lowest at each onset, and a higher note starting under a sustained lower one is
    dropped. The editor's extractLine does the same."""
    step = midi.division / spq
    sel = [n for n in midi.notes if pick(n)]
    above = (lambda a, b: a < b) if low else (lambda a, b: a > b)
    onsets = {}
    for n in sel:
        s = rnd(n.start / step)
        e = max(rnd(n.end / step), s + 1)
        cur = onsets.get(s)
        if cur is None or above(n.pitch, cur[2]) or (n.pitch == cur[2] and e > cur[1]):
            onsets[s] = [s, e, n.pitch, n.velocity]
    line = []
    for s in sorted(onsets):
        note = onsets[s]
        if line and line[-1][1] > s:
            if above(line[-1][2], note[2]):
                continue
            line[-1][1] = s
        line.append(note)
    for a, b in zip(line, line[1:]):
        if 0 < b[0] - a[1] < min_rest:
            a[1] = b[0]
    return line, len(sel)


def extract_chords(midi, spq, pick):
    """Every note of the picked tracks on the grid, for a chord voice: [[start, end, pitch, velocity], ...]. Two at one
    pitch and step are one (the longer, at the louder velocity). The editor's extractChords does the same."""
    step = midi.division / spq
    sel = [n for n in midi.notes if pick(n)]
    on = {}
    for n in sel:
        s = rnd(n.start / step)
        e = max(rnd(n.end / step), s + 1)
        cur = on.get((s, n.pitch))
        on[(s, n.pitch)] = [s, max(e, cur[1] if cur else 0), n.pitch, max(n.velocity, cur[3] if cur else 0)]
    return sorted(on.values(), key=lambda n: (n[0], -n[2])), len(sel)


def split_chords(song):
    """Chord voices (a part with "chords": True) become voice groups: each one's notes spread over voices
    (spread_chords), the first in its place and the rest after every other voice, each with its instrument and level,
    and its range starting at its lowest note. The editor's splitChords does the same."""
    if not any(v.get("chords") for v in song["parts"]):
        return song
    parts, extra, groups = [], [], []
    n_parts = len(song["parts"])
    for k, v in enumerate(song["parts"]):
        plain = {key: val for key, val in v.items() if key != "chords"}
        if not v.get("chords"):
            parts.append(plain)
            continue
        lines = spread_chords(v["notes"])

        def line(notes, first):
            o = dict(plain, notes=notes)
            if not first:
                o.pop("end", None)
                o.pop("fast", None)
            if notes:
                o["base"] = min(min(n[2] for n in notes), 128 - SPAN)
            return o
        parts.append(line(lines[0] if lines else [], True))
        if len(lines) < 2:
            continue
        ks = [k]
        for L in lines[1:]:
            ks.append(n_parts + len(extra))
            extra.append(line(L, False))
        groups.append(ks)
    return dict(song, parts=parts + extra, groups=groups)


def choose_base(pitches):
    """Lowest note of the SPAN-semitone range that covers the most notes."""
    pitches = sorted(pitches)
    median = pitches[len(pitches) // 2]
    best = None
    for b in range(max(0, pitches[0] - SPAN), min(pitches[-1], 127 - SPAN + 1) + 1):
        count = sum(b <= p < b + SPAN for p in pitches)
        key = (-count, abs((b + SPAN / 2) - median), b)
        if best is None or key < best[0]:
            best = (key, b)
    return best[1]


SOFT_CUT = 0.6  # MIDI import: a drum hit under this share of the loudest hit's velocity comes in soft


def arrange_drums(hits, P, total, patterns):
    """Drum hits [(step, sound, soft)] cut into pattern-length windows, the same rules as the web
    composer's arrangeDrums. With patterns=1 the most common window loops (empty windows don't
    count). With more, the most common window comes first; each further pattern is, in turn, the
    window that brings the song nearest to itself (a missing kick, snare or other accent counts twice
    a missing closed hat), so a section with its own beat gets a pattern ahead of hi-hat variations.
    Every window then plays the nearest pattern. A soft hit and a full hit on the same step count as
    different.
    Returns (main (hits, soft), extra [(hits, soft)], order, windows, windows matched exactly)."""
    wins = []
    for w in range(0, total, P):
        wins.append(frozenset((s - w, k, soft) for s, k, soft in hits if w <= s < w + P))
    count, first = Counter(wins), {}
    for i, key in enumerate(wins):
        first.setdefault(key, i)
    rank = sorted(count, key=lambda k: (-count[k], first[k]))
    filled = [k for k in rank if k]
    if not filled:
        return (empty_hits(), empty_hits()), [], [], len(wins), 0

    def wdist(a, b):
        return sum(1 if x[1] == 2 else 2 for x in a ^ b)

    chosen = [filled[0]]
    if patterns > 1:
        best = [wdist(w, filled[0]) for w in wins]
        while len(chosen) < patterns:
            pick, gain = None, 0
            for k in rank:
                if k in chosen:
                    continue
                g = sum(b - d for b, d in ((b, wdist(w, k)) for w, b in zip(wins, best)) if d < b)
                if g > gain:
                    pick, gain = k, g
            if pick is None:
                break
            chosen.append(pick)
            best = [min(b, wdist(w, pick)) for w, b in zip(wins, best)]

    def as_hits(key):
        h, soft = empty_hits(), empty_hits()
        for s, k, f in sorted(key):
            h[k].append(s)
            if f:
                soft[k].append(s)
        return h, soft

    if len(chosen) == 1:
        return as_hits(chosen[0]), [], [], len(wins), count[chosen[0]]
    order = [min(range(len(chosen)), key=lambda j: (wdist(w, chosen[j]), j)) for w in wins]
    exact = sum(w == chosen[j] for w, j in zip(wins, order))
    return as_hits(chosen[0]), [as_hits(c) for c in chosen[1:]], order, len(wins), exact


def midi_rows(midi):
    """The tracks (track, channel), drums left out, as (key, note count, middle pitch), in file order."""
    rows = {}
    for n in midi.notes:
        if n.channel != 9:
            rows.setdefault((n.track, n.channel), []).append(n.pitch)
    return [(k, len(p), sorted(p)[len(p) // 2]) for k, p in sorted(rows.items())]


def auto_voices(rows):
    """One voice per track, the same rule as the web composer: voice 1 is the busiest track in the
    upper half by pitch, voice 2 the lowest track (the bass), then the rest in file order, up to 10."""
    if len(rows) <= 1:
        return [r[0] for r in rows]
    # (the bass is the lowest part that plays enough to be a line: a handful of low notes is a stray)
    most = max(r[1] for r in rows)
    lines = [r for r in rows if r[1] >= min(16, 0.1 * most)]
    bass = lines[0]
    for r in lines[1:]:
        if r[2] < bass[2] or (r[2] == bass[2] and r[1] > bass[1]):
            bass = r
    rest = [r for r in rows if r is not bass]
    cut = sorted(r[2] for r in rest)[len(rest) // 2]
    lead = rest[0]
    for r in rest[1:]:
        ru, bu = r[2] >= cut, lead[2] >= cut
        if (ru and not bu) or (ru == bu and r[1] > lead[1]):
            lead = r
    return [r[0] for r in [lead, bass] + [r for r in rest if r is not lead]][:MAXVOICES]


def song_from_midi(midi, spq=4, pick1=None, pick2=None, drums_bars=2, min_rest=2, bpm=None,
                   voice1=DEFAULT_VOICE, voice2=DEFAULT_VOICE2, report=None, patterns=1, meter=True,
                   picks=None, instruments=None, chords=(), bottoms=()):
    """drums_bars: 0 for no drums, else 1-4. patterns: up to 8 drum patterns in a running order.
    meter: take the bar length from the file's first time signature.
    picks/instruments: one note filter (or None) and one GM program (or None for the default) per
    voice, for more than two voices; they replace pick1/pick2/voice1/voice2.
    chords: the voices (0-based) that keep every note, as voice groups, instead of the top note."""
    report = report if report is not None else {}
    if picks is None:
        picks, instruments = [pick1, pick2], [voice1, voice2]
    instruments = list(instruments or []) + [None] * len(picks)
    song = empty_song()
    used = max([2] + [k + 1 for k, p in enumerate(picks) if p])
    song["parts"] = [empty_voice(k) for k in range(min(MAXVOICES, used))]
    song["spq"] = spq
    song["bpm"] = bpm or (60_000_000 / midi.tempos[0][1] if midi.tempos else 120)
    if meter and midi.timesigs:
        _, nn, dd = midi.timesigs[0]
        song["bar"] = bar_from_timesig(nn, dd, spq)
        if song["bar"] == 4 * spq:
            song["bar"] = 0
        report["meter"] = (f"{nn}/{1 << dd}", bool(bar_from_timesig(nn, dd, spq)))
    bar = bar_steps(song)
    # a voice set to chords keeps every note; if they'd need more than the 10 voices a sequence holds, the last one
    # falls back to its top note, and so on (the same rule as the editor)
    n_parts = len(song["parts"])
    pick_of = lambda k: picks[k] if k < len(picks) else None
    as_chords = [bool(pick_of(k)) and k in set(chords or ()) for k in range(n_parts)]

    def line_of(k):
        if pick_of(k) is None:
            return [], 0
        return extract_chords(midi, spq, pick_of(k)) if as_chords[k] else extract_line(midi, spq, pick_of(k), min_rest, k in set(bottoms or ()))
    lines = [line_of(k) for k in range(n_parts)]

    def need():
        return sum(max(1, len(spread_chords([[s, e - s, p] for s, e, p, _ in lines[k][0]]))) if as_chords[k] else 1
                   for k in range(n_parts))
    report["chords_dropped"] = []
    for k in range(n_parts - 1, -1, -1):
        if need() <= MAXVOICES:
            break
        if as_chords[k]:
            as_chords[k] = False
            lines[k] = line_of(k)
            report["chords_dropped"].append(k)
    step = midi.division / spq
    vel = {}  # (step, sound) -> loudest velocity there
    for n in midi.notes:
        if drums_bars and n.channel == 9 and n.pitch in GM_TO_KIT:
            key = (rnd(n.start / step), GM_TO_KIT[n.pitch])
            vel[key] = max(vel.get(key, 0), n.velocity)
    # a drum hit well under the loudest one in the file comes in soft
    loudest = max(vel.values(), default=0)
    hits = sorted((s, k, int(v < SOFT_CUT * loudest)) for (s, k), v in vel.items())
    starts = [n[0] for line, _ in lines for n in line] + [s for s, _, _ in hits]
    # leading silence comes off in whole bars, so the music stays on the beat; music that then starts partway
    # into the first bar has a pickup (the encoder stores it from where it starts)
    offset = (min(starts) // bar) * bar if starts else 0
    first = min(starts) - offset if starts else 0
    if 0 < first < bar:
        song["pickup"] = bar - first
    # how far past the composer's limit (MAX_STEPS, cut at a whole bar) the piece runs: the composer leaves those bars
    # off; this tool keeps them, but picks the grid as the composer does (see grid_trials)
    limit = (MAX_STEPS // bar) * bar
    raw_end = max([e - offset for line, _ in lines for _, e, _, _ in line] + [s - offset + 1 for s, _, _ in hits], default=0)
    report["cut_bars"] = -(-(raw_end - limit) // bar) if raw_end > limit else 0
    report["hits"] = len(hits)
    for k, (line, src) in enumerate(lines):
        v = song["parts"][k]
        if instruments[k] is not None:
            v["voice"] = instruments[k]
        if not line:
            continue
        v["base"] = choose_base([n[2] for n in line])
        if as_chords[k]:
            v["chords"] = True  # every pitch kept: its voices each keep to 29 semitones
        folded = 0
        for s, e, p, _ in line:
            q = p if as_chords[k] else fold(p, v["base"])
            folded += q != p
            v["notes"].append([s - offset, e - s, q])
        report[f"voice{k + 1}"] = (len(line), src, folded)
    if hits:
        song["drums"]["bars"] = drums_bars
        P = pat_steps(song)
        hits = [(s - offset, k, f) for s, k, f in hits]
        total = max([song_length(song)] + [s + 1 for s, _, _ in hits])
        main, extra, order, seen, exact = arrange_drums(hits, P, total, max(1, min(MAXPATS, patterns)))
        song["drums"].update(hits=main[0], soft=main[1], extra=[e[0] for e in extra],
                             extraSoft=[e[1] for e in extra], order=order)
        report["drums"] = (seen, exact, 1 + len(extra))
    # levels from the average velocity of each part, against the loudest part
    means = [(v, sum(n[3] for n in line) / len(line)) for v, (line, _) in zip(song["parts"], lines) if line]
    full = [v for v in vel.values() if v >= SOFT_CUT * loudest]  # soft hits are already quieter
    if hits and full:
        means.append((song["drums"], sum(full) / len(full)))
    ref = max((m for _, m in means), default=0)
    for part, m in means:
        level = max(0, min(FULL_LEVEL, FULL_LEVEL + rnd(20 * math.log10(m / ref)))) if m > 0 else 0
        if level < FULL_LEVEL:
            part["level"] = level
    try:
        stored_of(song)
    except ValueError:  # too many drum patterns with a pickup: keep the leading rest instead
        song.pop("pickup", None)
    return split_chords(song)


# The grids an import can use, coarsest first. Each is tried with the same picks: how many notes and drum hits it keeps
# (two that land on one step become one), and how many notes it moves by more than a 32nd of a beat (straight rhythms on a
# triplet grid, or the reverse; played-in timing stays well inside that). The same rule as the web composer, which picks
# the same grid for the same file and picks.
IMPORT_GRIDS = [(2, "1/8"), (3, "1/8t"), (4, "1/16"), (6, "1/16t"), (8, "1/32"), (12, "1/32t")]


def grid_trials(midi, build, picks, drums_bars):
    """build(spq, report) -> song. Returns one dict per grid in IMPORT_GRIDS: spq, name, song, report, and what it
    loses against the best of them ("lost": notes and hits merged, "moved": notes shifted, "fits": neither)."""
    trials = []
    for spq, name in IMPORT_GRIDS:
        report = {}
        song = build(spq, report)
        notes = sum(v[0] for k, v in report.items() if k.startswith("voice"))
        hits = report["hits"] if "drums" in report else 0  # every hit at this grid (two on one step are one)
        step, tol = midi.division / spq, midi.division / 32
        moved = sum(1 for n in midi.notes
                    if (drums_bars > 0 if n.channel == 9 else any(p and p(n) for p in picks))
                    and abs(n.start - rnd(n.start / step) * step) > tol)
        trials.append({"spq": spq, "name": name, "song": song, "report": report, "notes": notes, "hits": hits, "moved": moved,
                       "cut": report.get("cut_bars", 0)})
    best, best_hits = max(t["notes"] for t in trials), max(t["hits"] for t in trials)
    for t in trials:
        t["lost_notes"], t["lost_hits"] = best - t["notes"], best_hits - t["hits"]
        t["lost"] = t["lost_notes"] + t["lost_hits"]
        t["fits"] = not t["lost"] and not t["moved"]
    return trials


def pick_grid(trials):
    """The coarsest grid that keeps everything in place; failing that, of the grids that hold the whole piece within
    the composer's limit, the one that loses least (the coarser on ties)."""
    pool = [t for t in trials if not t["cut"]] or trials
    return next((t for t in pool if t["fits"]), None) or min(pool, key=lambda t: t["lost"] + t["moved"])


def grid_note(t):
    what = [f"too long for the composer: the last {t['cut']} bar{'s' * (t['cut'] != 1)} wouldn't fit"] if t["cut"] else []
    if t["lost"]:
        parts = [f"{t['lost_notes']} note{'s' * (t['lost_notes'] != 1)}" if t["lost_notes"] else "",
                 f"{t['lost_hits']} drum hit{'s' * (t['lost_hits'] != 1)}" if t["lost_hits"] else ""]
        what.append(" and ".join(p for p in parts if p) + " merged")
    if t["moved"]:
        what.append(f"{t['moved']} shifted")
    return ", ".join(what) or "every note in place"


def cut_to_bars(song, bars):
    """The song cut after `bars` bars: later notes dropped, notes across the cut shortened."""
    cut = bars * bar_steps(song)
    d = song["drums"]
    order = d.get("order") or []
    if order:
        P = pat_steps(song)
        order = order[:max(1, -(-cut // P))]
    out = {**song, "parts": [], "drums": {**d, "order": order}}
    for v in song["parts"]:
        w = {**v, "notes": [[s, min(l, cut - s), p] for s, l, p in v["notes"] if s < cut], "end": 0}
        if v.get("end") and voice_length(v) > 0:
            w["end"] = min(v["end"], cut)
        out["parts"].append(w)
    # the drums as written, up to the cut, cut into patterns again
    f = drum_flat(song)
    d2 = derive_drums(out, {"hits": [[st for st in h if st < cut] for h in f["hits"]],
                            "soft": [[st for st in h if st < cut] for h in f["soft"]]})
    if d2:
        out["drums"] = d2
    return out


def fit_text(song, limit, datagram=False):
    """(song, payload, bars cut) - whole bars come off the end until the text fits (or, with datagram, until the
    payload fits `limit` bytes). The song is a musical one (it starts at the first bar line, see stored_of)."""
    size = (lambda b: len(b)) if datagram else (lambda b: len(to_text(b)))
    payload, _ = encode_song(stored_of(song))
    if size(payload) <= limit:
        return song, payload, 0
    bar = bar_steps(song)
    total_bars = -(-song_length(song) // bar)
    for bars in range(total_bars - 1, 0, -1):
        s2 = cut_to_bars(song, bars)
        payload, _ = encode_song(stored_of(s2))
        if size(payload) <= limit:
            return s2, payload, total_bars - bars
    s2 = cut_to_bars(song, 1)
    return s2, encode_song(stored_of(s2))[0], total_bars - 1


# ---------------------------------------------------------------------- CLI

DAMAGED_COUNT = "this sequence has a length over 16383 bytes, so it may be damaged"


def clean_text(t):
    """Text that went through a phone keyboard or a chat app: curly quotes and the ellipsis character go back
    to plain characters, and whitespace and invisible characters (none of which basE91 uses) are dropped."""
    for c in "\u201C\u201D\u201E\u201F\u2033\u02BA":
        t = t.replace(c, '"')
    t = t.replace("\u2026", "...")
    return "".join(ch for ch in t if ch not in TEXT_DROP)


# the characters the text form drops (whitespace and invisible ones; none are in basE91). the player's cleanText
# drops exactly these too
TEXT_DROP = set("".join(chr(c) for c in [*range(0x09, 0x0E), *range(0x1C, 0x21), 0x85, 0xA0, 0x1680, *range(0x2000, 0x200E),
                                         0x2028, 0x2029, 0x202F, 0x205F, 0x2060, 0x3000, 0xFEFF]))


def text_bytes(text):
    """The payload of an sq1: text, which must be exactly what an encoder writes for it (canonical basE91), so a
    character added, dropped or changed at the end can't silently make different bytes. The player's textBytes."""
    s = clean_text(text)
    if not s.startswith(PREFIX):
        raise ValueError("an sq1 sequence starts with sq1:")
    body = s[len(PREFIX):]
    payload = b91decode(body)
    if b91encode(payload) != body:
        raise ValueError("this text has a character too many or too few, so it may have been cut or changed")
    return payload


# chat tokens: an sq1 sequence starts with sq1: at a message's start or after whitespace, and runs to the next
# whitespace; one that doesn't decode is tried once more without a trailing . , ) ! ? : or ". The player's findSequences
TOKEN_SPACE = "\u0009-\u000D\u0020\u0085\u00A0\u1680\u2000-\u200A\u2028\u2029\u202F\u205F\u3000"
_TOKEN = re.compile(f"(?:^|[{TOKEN_SPACE}])({re.escape(PREFIX)}[^{TOKEN_SPACE}]*)")


def find_sequences(message):
    """[(start, end, text, song)] for each sq1 sequence in a chat message (end exclusive)."""
    out = []
    for m in _TOKEN.finditer(message or ""):
        t, start = m.group(1), m.start(1)
        for cut in (0, 1):
            if cut:
                if not t or t[-1] not in '.,)!?:"':
                    break
                t = t[:-1]
            try:
                out.append((start, start + len(t), t, decode_song(text_bytes(t))))
                break
            except ValueError:
                continue
    return out


def parse_payload_arg(arg):
    if os.path.isfile(arg):
        with open(arg, "rb") as f:
            return f.read()
    s = clean_text(arg)
    if s.startswith("sq"):
        head, sep, body = s.partition(":")
        if not sep:
            raise SystemExit("a text sequence looks like sq1:... (the colon is missing)")
        if head + ":" != PREFIX:
            raise SystemExit(f"this is a {head}: message; this script reads {PREFIX}")
        try:
            return text_bytes(PREFIX + body)
        except ValueError as e:
            raise SystemExit(f"couldn't decode the text: {e}")
    try:
        return bytes.fromhex(s.replace(" ", ""))
    except ValueError:
        raise SystemExit("couldn't read the payload as sq1: text, hex, or a file")


def vib_note(part):
    vib = part.get("vib")
    if not vib:
        return ""
    return f"; vibrato {vib['depth']} cents each way at {vib['rate']:g} Hz after {vib['delay']} ms" if vib["depth"] else "; no vibrato"


def level_note(part):
    L = part.get("level")
    return f"; level {2 * (L - FULL_LEVEL)} dB" if L is not None and L < FULL_LEVEL else ""


def describe(song, payload):
    lines = []
    if song.get("message"):
        lines.append(f"message: \"{song['message']}\" ({len(song['message'].encode('utf-8')) + 2} bytes)")
    if song.get("swing"):
        lines.append(f"swing: {song['swing']}%, {'16ths' if song.get('swing16') else '8ths'}"
                     + (" (no effect on this grid)" if not swing_of(song) else "") + f", {4 if song.get('swing16') else 3} bytes")
    for k, v in enumerate(song["parts"]):
        if not voice_events(v):
            continue
        ev = voice_events(v)
        _, toks = pack_voice(ev)
        reps = [t for t in toks if t[0] == "repeat"]
        lines.append(f"voice {k + 1}: {len(v['notes'])} notes, instrument {v['voice']}, range "
                     f"{note_name(v['base'])}-{note_name(v['base'] + SPAN - 1)}, "
                     f"{sum(len(t[1]) for t in toks)} bytes"
                     + (f" ({len(reps)} repeats covering {sum(t[2] for t in reps)} events)" if reps else "")
                     + level_note(v) + ("; glides" if v.get("glide") else "") + vib_note(v))
    for ks in song.get("groups") or []:
        if song["parts"][ks[0]].get("fast"):
            lines.append(f"fast arp: voices {', '.join(str(k + 1) for k in ks)}, a step every {song['parts'][ks[0]]['fast']} ms, 4 bytes")
    glides = [k for k, v in enumerate(song["parts"]) if v.get("glide") and voice_events(v)]
    if glides:
        lines.append(f"glide: voice{'s' if len(glides) > 1 else ''} {', '.join(str(k + 1) for k in glides)}, 4 bytes")
    plan = drum_plan(song)
    if plan:
        mask = 0
        for m in plan[2]:
            mask |= m
        used = [KIT[k] for k in range(8) if mask & (1 << k)]
        arr = plain_order(plan, max(voice_length(v) for v in song["parts"]))
        kind = (f"{len(arr[0])} {song['drums']['bars']}-bar patterns, running order "
                + " ".join("ABCDEFGH"[x] for x in arr[2])) if arr else f"{song['drums']['bars']}-bar pattern"
        soft = sum(len(set(sx) & set(hx)) for ps, hs in zip(plan[4], plan[1]) for sx, hx in zip(ps, hs))
        lines.append(f"drums: {kind}; {', '.join(used)}" + (f"; {soft} soft hits" if soft else "")
                     + level_note(song["drums"]))
    bar = bar_steps(song)
    lines.append(f"{song_length(song) / bar:g} bars of {meter_name(song)} at {rnd(song['bpm'])} bpm"
                 + (", looping" if song.get("loop") else "")
                 + (f", with a {song['pickup']}-step pickup" if lead_of(song) else "") + "; "
                 f"{len(payload)} bytes, {len(to_text(payload))} characters as text")
    return lines


def dump(song):
    out = []
    for k, v in enumerate(song["parts"]):
        ev = voice_events(v)
        if not ev:
            continue
        out.append(f"voice {k + 1}:")
        names = {4: DUR_NAMES_16, 8: DUR_NAMES_32}.get(song["spq"], [f"{d}st" for d in DUR_STEPS])
        _, toks = pack_voice(ev)
        i = 0
        for kind, b, count, dist in toks:
            if kind == "repeat":
                out.append(f"    repeat {count} events from {dist} back")
                i += count
                continue
            byte, steps, start, _ = ev[i]
            dur = names[DUR_STEPS.index(steps)]
            code = byte >> 3
            out.append(f"    {'rest' if code == 0 else '  ~' if code == TIE else note_name(v['base'] + code - 1)} {dur}")
            i += 1
    plan = drum_plan(song)
    if plan:
        P, pats, masks, order, softs = plan
        B = bar_steps(song)
        for j, h in enumerate(pats):
            out.append(("drums:" if len(pats) == 1 else f"drums, pattern {'ABCDEFGH'[j]}:") + ("" if masks[j] else " (silent)"))
            for k, steps in enumerate(h):
                if masks[j] & (1 << k):
                    row = "".join(("o" if s in softs[j][k] else "x") if s in steps else "." for s in range(P))
                    out.append(f"    {KIT[k]:<10} " + "|".join(row[a:a + B] for a in range(0, P, B)))
        if len(pats) > 1 or len(order) > 1:
            out.append("    order: " + " ".join("ABCDEFGH"[x] for x in order))
        if any(any(x) for x in softs):
            out.append("    (x full hit, o soft hit)")
    return out


def first_bpm(midi):
    return 60_000_000 / midi.tempos[0][1] if midi.tempos else 120.0


# ---------------------------------------------------------------- render: a WAV with no dependencies
# The reference synth (sq1-player.js) in plain Python, standard library only, for programs that can play a WAV but not
# run JavaScript: the same 128 instrument recipes, drums and mix, so a song sounds the same here as in the editor. An app
# that can run sq1-player.js (in a web view if need be) should use that; where it can't, this can be used or ported.
#   samples = render_audio(song)          # an array of floats, -1..1, mono, at RENDER_RATE
#   write_wav("song.wav", samples)
# Fast enough to use as is: a one-message song takes around a second or less on a laptop, more on small boards, where a
# lower rate helps. What keeps it quick: a filter that stands still is worked into the wave itself, a steady wave is a
# short stretch repeated, and a note that comes back is copied.

RENDER_RATE = 44100

# One recipe per General MIDI instrument: the player's INSTRUMENTS, which explains each field, with INSTRUMENT_LEVEL as
# l. Keep the two the same.
RECIPES = [
    # piano
    dict(l=.458, w=(1, .5, .33, .22, .15, .1, .07), a=.002, d=.8, s=0, r=.15, lp=8, fe=2, ft=.3),
    dict(l=.488, w=(1, .7, .5, .42, .33, .26, .2, .15), st=((1, .3, 4),), a=.002, d=.5, s=0, r=.1, lp=14, fe=2, ft=.15),
    dict(l=.485, w=(1, .6, .4, .3, .2), st=((1, .5, 7),), a=.002, d=.9, s=.05, r=.15, lp=6, fe=3, ft=.25),
    dict(l=.596, w=(1, .6, .45, .3, .2, .12), st=((1, 1, 24),), a=.002, d=.6, s=0, r=.1, lp=9),
    dict(l=.326, w="sine", fm=(1, 3.2, .45), st=((1, .4, 3),), a=.002, d=1.1, s=.08, r=.2, trem=(4.5, .3)),
    dict(l=.352, w="sine", fm=(14, 1.6, .12), st=((1, .6, 4),), a=.002, d=.9, s=.05, r=.2),
    dict(l=.486, w=(.6, 1, .85, .7, .6, .5, .42, .36, .3, .25), a=.003, d=.45, s=0, r=.08, lp=14),
    dict(l=.323, w="square", a=.001, d=.22, s=0, r=.04, lp=3, q=7, fe=4, ft=.07),
    # chromatic percussion
    dict(l=.435, w="sine", fm=(4, 1.1, .3), a=.002, d=.55, s=0, r=.2),
    dict(l=.495, w="sine", st=((2.76, .5, 0), (5.4, .25, 0)), a=.001, d=.9, s=0, r=.3),
    dict(l=.416, w="sine", st=((4, .3, 0),), a=.001, d=.45, s=0, r=.15, pc=(8, .25, .05)),
    dict(l=.398, w="sine", st=((4, .15, 0),), a=.002, d=1.6, s=0, r=.4, trem=(5.5, .55)),
    dict(l=.52, w="sine", st=((4, .4, 0), (10, .1, 0)), a=.001, d=.25, s=0, r=.1),
    dict(l=.647, w="sine", st=((3, .5, 0), (6, .25, 0)), a=.001, d=.12, s=0, r=.06),
    dict(l=.52, w="sine", st=((2, .6, 0), (3, .5, 0), (4.2, .4, 0), (5.4, .3, 0)), a=.002, d=2, s=0, r=.6),
    dict(l=.528, w=(1, .7, .6, .5, .4, .3), st=((1, .7, 6), (2.01, .4, 0)), a=.001, d=.7, s=0, r=.15, lp=10, fe=4, ft=.05),
    # organ
    dict(l=.256, w=(1, 1, .8, 0, .6, 0, 0, .5), a=.005, d=.1, s=1, r=.05),
    dict(l=.261, w=(1, .8, .5), pc=(3, .9, .15), a=.003, d=.1, s=.9, r=.04),
    dict(l=.33, w=(1, 1, 1, .5, .8, .4, .3, .6), trem=(6.5, .3), a=.004, d=.1, s=1, r=.06, dr=1.5),
    dict(l=.454, w=(1, .5, 1, .3, .7, .2, .5, .4), st=((.5, .6, 0), (2, .4, 0)), a=.08, d=.3, s=1, r=.5),
    dict(l=.336, w=(1, .8, .6, .5, .4, .3), trem=(4, .12), a=.05, d=.2, s=.9, r=.15, lp=4),
    dict(l=.498, w="saw", st=((1, 1, 10),), trem=(6, .15), a=.04, d=.2, s=.9, r=.1, lp=5),
    dict(l=.327, w=(1, .95, .8, .7, .55, .45, .4, .3, .25, .2, .15), vib=(5, 12, .25), nz=(.05, .3, 4), dr=1.5, a=.025, d=.2, s=.9, r=.08, lp=7, q=2.5),
    dict(l=.526, w="saw", st=((1, 1, -12), (2, .5, 8)), a=.03, d=.2, s=.9, r=.1, lp=4),
    # guitar
    dict(l=.488, w="tri", a=.002, d=.6, s=0, r=.1, lp=4, fe=3, ft=.1),
    dict(l=.437, w="saw", st=((1, .4, 5),), a=.002, d=.7, s=0, r=.1, lp=6, fe=4, ft=.08),
    dict(l=.404, w=(1, .7, .5, .35, .2, .12), nz=(.12, .02, 5), a=.003, d=.55, s=.25, r=.1, lp=2.2, q=2, fe=2, ft=.06),
    dict(l=.409, w=(1, .3, .5, .2, .3, .1), a=.002, d=.8, s=.1, r=.1, lp=5),
    dict(l=.558, w=(1, .6, .4), a=.001, d=.12, s=0, r=.04, lp=2, q=1),
    dict(l=.278, w="saw", st=((1, .8, 10), (2, .3, 0)), a=.003, d=.5, s=.7, r=.1, lp=6, dr=3),
    dict(l=.167, w="square", st=((1.4983, .6, 0),), a=.003, d=.5, s=.8, r=.1, lp=5, dr=6),
    dict(l=.564, w="sine", st=((2, 1, 0), (4, .4, 0)), a=.002, d=.9, s=0, r=.2),
    # bass
    dict(l=.438, w="tri", a=.01, d=.6, s=.1, r=.08, lp=2),
    dict(l=.328, w=(1, .6, .3, .1), a=.008, d=.7, s=.4, r=.08, lp=2.5),
    dict(l=.427, w="saw", a=.002, d=.5, s=.3, r=.06, lp=4, fe=2, ft=.05),
    dict(l=.262, w=(1, .3), bend=(-.5, .06), vib=(5, 8, .3), a=.03, d=.4, s=.7, r=.1),
    dict(l=.439, w="saw", nz=(.25, .02, 6), a=.001, d=.3, s=.2, r=.05, lp=6, fe=6, ft=.04),
    dict(l=.37, w="square", a=.001, d=.25, s=.15, r=.05, lp=5, q=4, fe=5, ft=.03),
    dict(l=.341, w="saw", a=.002, d=.3, s=.5, r=.06, lp=2, q=6, fe=6, ft=.12),
    dict(l=.297, w="square", st=((1, .8, 12),), a=.003, d=.4, s=.6, r=.08, lp=3, q=3, fe=3, ft=.2),
    # strings
    dict(l=.297, w="saw", vib=(6, 20, .2), a=.05, d=.3, s=.9, r=.15, lp=6),
    dict(l=.302, w="saw", vib=(5, 12, .3), nz=(.04, .3, 4), a=.09, d=.3, s=.9, r=.18, lp=3.5),
    dict(l=.333, w=(1, .8, .7, .5, .4, .3, .2), vib=(4.6, 14, .35), a=.12, d=.3, s=.9, r=.2, lp=2.2, q=1.5),
    dict(l=.423, w="saw", st=((.5, .3, 0),), vib=(4.2, 7, .3), a=.15, d=.3, s=.9, r=.2, lp=1.5),
    dict(l=.433, w="saw", trem=(12, .7), a=.05, d=.3, s=.9, r=.15, lp=4),
    dict(l=.423, w=(1, .6, .3, .2), a=.001, d=.25, s=0, r=.05, lp=3),
    dict(l=.366, w=(1, .4, .2, .1), st=((2, .2, 0),), a=.002, d=1.3, s=0, r=.3, lp=8, fe=3, ft=.05),
    dict(l=.507, w="sine", st=((1.5, .5, 0), (2, .3, 0)), bend=(.4, .08), nz=(.3, .06, 2), a=.002, d=.9, s=0, r=.3),
    # ensemble
    dict(l=.769, w="saw", st=((1, 1, 9), (1, 1, -9)), a=.25, d=.3, s=.9, r=.4, lp=4),
    dict(l=.498, w="saw", st=((1, 1, 5), (1, 1, -5)), a=.05, d=.3, s=.9, r=.4, lp=3),
    dict(l=.446, w="saw", st=((1, 1, 14),), a=.15, d=.3, s=.9, r=.3, lp=5),
    dict(l=.253, w="square", st=((1, 1, 12),), trem=(3, .15), a=.04, d=.3, s=.9, r=.35, lp=3),
    dict(l=.587, w=(1, .8, .9, .6, .4, .5, .3, .2), st=((1, 1, 8),), vib=(5, 10, .3), a=.2, d=.3, s=.9, r=.3, lp=3),
    dict(l=.367, w=(1, .3, .1, .05), st=((1, 1, 6),), vib=(5, 8, .3), a=.2, d=.3, s=.9, r=.3),
    dict(l=.232, w="square", st=((1, .7, 9),), vib=(5.5, 14, .15), a=.06, d=.3, s=.9, r=.2, lp=3, q=10),
    dict(l=1.191, w="saw", st=((1.5, .7, 0), (2, .8, 0), (.5, .6, 0)), nz=(.4, .08, 4), a=.002, d=.25, s=0, r=.1, lp=8),
    # brass
    dict(l=.309, w="saw", vib=(5.5, 10, .3), a=.03, d=.3, s=.85, r=.08, lp=4, fe=3, ft=.06),
    dict(l=.311, w="saw", bend=(-1, .05), a=.05, d=.3, s=.85, r=.1, lp=2.5, fe=2, ft=.1),
    dict(l=.302, w="saw", a=.06, d=.3, s=.9, r=.1, lp=1.5, fe=1.5, ft=.1),
    dict(l=1.015, w="saw", bp=True, a=.02, d=.3, s=.85, r=.08, lp=3, q=4),
    dict(l=.241, w=(1, .5, .3, .15), vib=(4.5, 6, .4), a=.08, d=.3, s=.9, r=.15, lp=2),
    dict(l=.595, w="saw", st=((1, 1, 10), (.5, .5, 0)), a=.05, d=.3, s=.85, r=.1, lp=3.5, fe=2.5, ft=.08),
    dict(l=.414, w="saw", st=((1, 1, 15),), a=.01, d=.3, s=.8, r=.1, lp=2, q=3, fe=5, ft=.25),
    dict(l=.534, w="saw", st=((1, 1, -12), (.5, .35, 0)), a=.03, d=.4, s=.8, r=.15, lp=2.2, q=1.8, fe=-.75, ft=.12),
    # reed
    dict(l=.312, w=(1, .9, .8, .6, .5, .4, .3), vib=(5.8, 16, .15), nz=(.03, .3, 4), a=.03, d=.3, s=.9, r=.08, lp=6, dr=1.3),
    dict(l=.312, w=(1, .8, .7, .5, .35, .25), vib=(5.5, 16, .25), nz=(.03, .3, 3), a=.03, d=.3, s=.9, r=.1, lp=5),
    dict(l=.295, w=(1, .9, .6, .5, .4, .3, .25), vib=(5.2, 14, .25), nz=(.05, .3, 3), a=.035, d=.3, s=.9, r=.1, lp=4, dr=1.2),
    dict(l=.261, w=(1, .9, .7, .5, .4), vib=(4.5, 10, .3), nz=(.06, .3, 2), a=.04, d=.3, s=.9, r=.1, lp=2, dr=1.8),
    dict(l=.339, w=(.2, 1, 1, .7, .5, .3, .2), vib=(5.5, 10, .2), a=.03, d=.3, s=.9, r=.08, lp=7, q=3),
    dict(l=.304, w=(.8, 1, .5, .25, .1), vib=(5, 9, .25), a=.04, d=.3, s=.9, r=.1),
    dict(l=.319, w=(.3, 1, 1, .9, .7, .5, .4), nz=(.04, .3, 2), a=.04, d=.3, s=.9, r=.1, lp=2, q=2, dr=1.5),
    dict(l=.197, w=(1, 0, .5, 0, .3, 0, .15, 0, .1), a=.03, d=.3, s=.9, r=.08, lp=5),
    # pipe
    dict(l=.212, w=(1, .15), vib=(6, 12, .2), nz=(.08, .5, 4), a=.02, d=.3, s=.9, r=.06),
    dict(l=.218, w=(1, .25, .1), vib=(5, 10, .3), nz=(.1, .5, 3), a=.05, d=.3, s=.9, r=.1),
    dict(l=.223, w=(1, .3, .2, .05), nz=(.05, .04, 5), a=.02, d=.3, s=.9, r=.06),
    dict(l=.209, w="sine", nz=(.2, .5, 2), a=.06, d=.3, s=.9, r=.12),
    dict(l=.21, w="sine", nz=(.3, .6, 1.2), a=.08, d=.3, s=.8, r=.15, lp=1.5),
    dict(l=.232, w=(1, .3), vib=(4, 20, .2), bend=(-.8, .15), nz=(.25, .4, 2), a=.1, d=.3, s=.9, r=.15),
    dict(l=.197, w="sine", vib=(6, 25, .1), a=.01, d=.3, s=.95, r=.05),
    dict(l=.202, w=(1, .1, .05), vib=(5, 6, .3), a=.03, d=.3, s=.9, r=.08),
    # synth lead
    dict(l=.127, w="square", a=.003, d=.3, s=1, r=.02),
    dict(l=.22, w="saw", a=.003, d=.3, s=1, r=.03),
    dict(l=.236, w=(1, .5, .2), nz=(.08, .5, 3), vib=(5.5, 8, .2), a=.01, d=.3, s=.95, r=.05),
    dict(l=.169, w="square", nz=(.5, .04, 4), a=.005, d=.3, s=.9, r=.05, lp=4),
    dict(l=.22, w="saw", st=((1, .6, 8),), a=.003, d=.3, s=.9, r=.05, lp=6, dr=3),
    dict(l=.216, w="saw", vib=(5, 12, .2), a=.02, d=.3, s=.9, r=.08, lp=2, q=10),
    dict(l=.386, w="saw", st=((1.4983, .8, 0),), a=.003, d=.3, s=1, r=.03, lp=5),
    dict(l=.439, w="saw", st=((.5, .8, 0),), a=.003, d=.3, s=1, r=.03, lp=5),
    # synth pad
    dict(l=.357, w="sine", st=((2, .4, 0), (3, .2, 0)), fm=(2, 1.2, .8), a=.015, d=.5, s=.8, r=.6),
    dict(l=.435, w="saw", st=((1, 1, 8),), a=.05, d=.5, s=.9, r=.6, lp=1.5),
    dict(l=.595, w="saw", st=((1, 1, 12), (1, 1, -12)), a=.1, d=.5, s=.8, r=.5, lp=3, fe=2, ft=.5),
    dict(l=.52, w=(1, .8, .9, .6, .4, .5, .3), st=((1, 1, 7),), vib=(4, 8, .5), a=.06, d=.5, s=.9, r=.7),
    dict(l=.284, w="saw", vib=(3, 6, .5), a=.06, d=.5, s=.9, r=.5, lp=2, fe=1.5, ft=.8),
    dict(l=.349, w="sine", st=((2.01, .6, 0), (3.47, .4, 0), (5.3, .3, 0)), a=.025, d=.5, s=.9, r=.7),
    dict(l=.339, w="sine", st=((2, .5, 0), (4, .25, 0)), trem=(3, .3), a=.05, d=.5, s=.9, r=.8),
    dict(l=.161, w="saw", a=.03, d=.5, s=.9, r=.6, lp=1, q=3.5, fe=6, ft=1.2),
    # synth effects
    dict(l=.356, w="sine", fm=(7.1, 3, .05), nz=(.3, .3, 3), a=.005, d=.4, s=.3, r=.3),
    dict(l=.509, w="saw", st=((1, 1, 10), (.5, .6, -6)), vib=(2, 8, .4), a=.06, d=.5, s=.9, r=.9, lp=2),
    dict(l=.382, w="sine", fm=(7, 2, .4), st=((3, .3, 0),), a=.002, d=1, s=.1, r=.4),
    dict(l=.367, w="tri", st=((2, .5, 0),), trem=(2, .4), a=.035, d=.5, s=.9, r=.6, lp=3),
    dict(l=.559, w="saw", st=((2, .5, 0), (4, .25, 0)), a=.2, d=.5, s=.9, r=.6, lp=10),
    dict(l=.208, w="saw", vib=(3, 60, 0), a=.2, d=.5, s=.9, r=.5, lp=2, q=12),
    dict(l=.192, w="square", echo=(.18, .45), a=.005, d=.4, s=.5, r=.2, lp=3),
    dict(l=.198, w="sine", fm=(.5, 6, .6), bend=(2, .3), a=.02, d=.5, s=.8, r=.4),
    # folk
    dict(l=.372, w="saw", st=((2, .3, 3),), bend=(.3, .1), a=.002, d=1.2, s=.1, r=.3, lp=8, q=5, fe=4, ft=.2),
    dict(l=.6, w=(1, .85, .9, .6, .7, .5, .5, .4, .35, .3, .25, .2), bend=(.12, .03), a=.008, d=.3, s=0, r=.05, lp=9, q=2.5),
    dict(l=.473, w="saw", nz=(.25, .02, 8), a=.001, d=.3, s=0, r=.05, lp=6, q=6),
    dict(l=.437, w=(1, .4), bend=(.5, .02), a=.002, d=.7, s=0, r=.2),
    dict(l=.456, w="sine", fm=(5.4, 1.5, .05), a=.001, d=.5, s=0, r=.2),
    dict(l=.458, w="saw", st=((.5, .4, 0), (1, .5, 6)), a=.02, d=.3, s=1, r=.1, lp=6, q=2),
    dict(l=.297, w="saw", vib=(6.5, 25, .05), bend=(-.3, .04), nz=(.05, .2, 5), a=.03, d=.3, s=.9, r=.08, lp=7),
    dict(l=.352, w=(.3, 1, 1, .8, .6, .5), vib=(6, 20, .1), a=.03, d=.3, s=.9, r=.08, lp=6),
    # percussive
    dict(l=.364, w="sine", fm=(8, 2, .3), a=.001, d=.8, s=0, r=.3),
    dict(l=.73, w="tri", st=((2.3, .5, 0),), a=.001, d=.2, s=0, r=.08),
    dict(l=.583, w="sine", st=((2, .5, 0), (3.9, .3, 0)), bend=(.2, .02), a=.002, d=.5, s=0, r=.2),
    dict(l=.723, w="sine", st=((2.6, .5, 0),), a=.001, d=.06, s=0, r=.03),
    dict(l=.437, w="sine", bend=(1, .05), nz=(.5, .05, 2), a=.001, d=.5, s=0, r=.2),
    dict(l=.508, w="sine", st=((1.6, .3, 0),), bend=(.5, .1), a=.001, d=.35, s=0, r=.15),
    dict(l=.497, w="tri", bend=(1, .2), a=.001, d=.3, s=0, r=.1),
    dict(l=.63, noise=True, rev=True, lp=12, a=.01, d=.3, s=1, r=.05),
    # sound effects
    dict(l=2.702, noise=True, bp=True, lp=2, q=2, bend=(1, .08), a=.002, d=.1, s=0, r=.05),
    dict(l=1.473, noise=True, bp=True, lp=1, q=1, a=.05, d=.3, s=.8, r=.15),
    dict(l=.63, noise=True, lp=4, trem=(.3, .6), a=.06, d=.5, s=.9, r=.6),
    dict(l=.205, w="sine", vib=(12, 200, 0), bend=(5, .05), a=.005, d=.3, s=.9, r=.05),
    dict(l=.375, w="square", st=((1.25, .6, 0),), trem=(20, 1), a=.005, d=.3, s=.9, r=.05, lp=4),
    dict(l=1.248, noise=True, lp=1, trem=(12, 1), a=.1, d=.3, s=.9, r=.2),
    dict(l=.889, noise=True, bp=True, lp=3, q=.7, trem=(17, .8), a=.05, d=.3, s=.9, r=.3),
    dict(l=.684, noise=True, lp=6, a=.001, d=.3, s=0, r=.1),
]


def _ramp(v0, v1, n):
    """n gains from v0 to v1, exponentially."""
    k = (v1 / v0) ** (1 / max(1, n))
    return list(itertools.accumulate(itertools.repeat(k, max(0, n - 1)), operator.mul, initial=v0))


def _fall(tau, rate):
    """1 falling towards 0 with time constant tau (Web Audio's setTargetAtTime), as far as it can be heard (-60 dB)."""
    n = max(1, int(7 * tau * rate))
    return _ramp(1.0, math.exp(-n / (tau * rate)), n)


def _coefs(kind, f, q, rate):
    """A Web Audio BiquadFilterNode's coefficients (b0, b1, b2, a1, a2)."""
    w = 2 * math.pi * min(f, rate * 0.499) / rate
    c, a = math.cos(w), math.sin(w) / 2 / (q if kind == "bandpass" else 10 ** (q / 20))  # only a bandpass's Q isn't in dB
    b0, b1, b2 = {"lowpass": ((1 - c) / 2, 1 - c, (1 - c) / 2), "highpass": ((1 + c) / 2, -1 - c, (1 + c) / 2), "bandpass": (a, 0, -a)}[kind]
    return b0 / (1 + a), b1 / (1 + a), b2 / (1 + a), -2 * c / (1 + a), (1 - a) / (1 + a)


def _biquad(xs, coefs):
    """Samples through a filter. coefs: one set of coefficients per 32 samples, the last one kept."""
    xs, coefs, z1, z2 = iter(xs), iter(coefs), 0.0, 0.0
    b0, b1, b2, a1, a2 = next(coefs)
    while True:
        out = []
        for x in itertools.islice(xs, 32):
            y = b0 * x + z1
            z1 = b1 * x - a1 * y + z2
            z2 = b2 * x - a2 * y
            out.append(y)
        if not out:
            return
        yield from out
        b0, b1, b2, a1, a2 = next(coefs, (b0, b1, b2, a1, a2))


@functools.lru_cache(None)
def _turns(n):
    return [cmath.rect(1, math.pi * k / n) for k in range(n)]


def _ifft(x, n):
    """The inverse Fourier transform, n long, of x and zeros after it (the shorter x is, the fewer rounds it takes)."""
    if len(x) == 1:
        return x * n
    n //= 2
    even, odd = _ifft(x[::2], n), list(map(operator.mul, _ifft(x[1::2], n), _turns(n)))
    return [*map(operator.add, even, odd), *map(operator.sub, even, odd)]


def _harmonics(w, f, rate):
    """The amplitudes of a waveform's harmonics 1, 2, 3... at f Hz, as far as they can be heard."""
    top = int(min(rate * 0.49, 18000) / f)
    if w == "square":  # (a band-limited square or saw overshoots; browsers scale it back to a peak of 1)
        return [h % 2 * 4 / math.pi / h / 1.179 for h in range(1, top + 1)]
    if w == "saw":
        return [(-1) ** (h + 1) * 2 / math.pi / h / 1.179 for h in range(1, top + 1)]
    if w == "tri":
        return [math.sin(math.pi * h / 2) * 8 / (math.pi * h) ** 2 for h in range(1, top + 1)]
    return [1.0][:top] if w == "sine" else [a / _peak(w) for a in w[:top]]


@functools.lru_cache(None)
def _peak(w):
    return max(map(abs, _table(w, 1, 1, None)))


def _table(amps, f, rate, coefs, fine=8):
    """One cycle of a wave (a power of 2 long) from its harmonics' amplitudes, heard through a filter if there is one.
    fine: how closely it's drawn. The tables are read at the nearest point, and a coarse one hisses at a moving pitch."""
    n = 64
    while n <= len(amps):
        n *= 2
    x = [0j] * n
    for h, a in enumerate(amps, 1):
        if a and coefs:
            b0, b1, b2, a1, a2 = coefs
            z = cmath.rect(1, -2 * math.pi * h * f / rate)
            a = a * (b0 + z * (b1 + z * b2)) / (1 + z * (a1 + z * a2))
        x[h] = a
    return [v.imag for v in _ifft(x, n * fine)]


@functools.lru_cache(None)
def _noise(rate):
    """Two seconds of noise, the player's own (its noiseBuffer), number for number."""
    seed, out = 12345, []
    for _ in range(rate * 2):
        seed = int(seed * 1103515245.0 + 12345) & 0x7FFFFFFF  # (in floating point, as JavaScript does it)
        out.append(seed / 0x3FFFFFFF - 1)
    return out


def _steady(table, step, phase):
    """A table played at a fixed pitch, without end: a stretch that holds a whole number of cycles, repeated."""
    cycles = fractions.Fraction(step).limit_denominator(2048)
    n, size, step = cycles.denominator, len(table), float(cycles) * len(table)
    at, table = [(phase * size + i * step) % size for i in range(n)], table + table[:2]  # (read between its points)
    return itertools.cycle([table[int(x)] + (table[int(x) + 1] - table[int(x)]) * (x % 1) for x in at])


def _moving(tables, step, phase, moves):
    """Tables played at a moving pitch. moves: (samples, times the pitch, which table) stretches."""
    pos, k, mask = int(phase * len(tables[0]) * 65536), len(tables[0]) * 65536 * step, len(tables[0]) - 1
    for n, mult, i in moves:
        table, s = tables[i], int(k * mult)
        yield from [table[p >> 16 & mask] for p in range(pos, pos + n * s, s)]
        pos += n * s


def _fm(fm, step, mod_step, phase, level, rate, moves, follow):
    """A sine whose phase another sine pushes back and forth (fm: its pitch ratio, how hard, how fast that fades).
    follow: whether the pushing sine moves with the pitch (in vibrato it does, so the tone stays the same)."""
    ratio, index, fall = fm
    w, start, tau, wave = 2 * math.pi * step, phase * ratio % 1, 2 * math.pi, _table([1.0], 1, 1, None)
    first = tau * phase + index / ratio * math.cos(tau * start)
    depth = itertools.chain([index / ratio * (0.15 + 0.85 * v) for v in _fall(fall / 3, rate)], itertools.repeat(index / ratio * 0.15))
    push, turns = _steady(wave, mod_step * ratio, start + 0.25), itertools.count(first, w)
    if moves:
        ks, again = itertools.tee(k for n, k, _ in moves for k in (k,) * n)
        k0 = 1 if follow else next(itertools.tee(again)[1])
        first += (k0 - 1) * index / ratio * math.cos(tau * start)
        turns = itertools.accumulate(map(w.__mul__, ks), initial=first)
        if follow:
            turns, x = itertools.tee(turns)
            pace = ratio * mod_step / step  # (without the layer's own detuning)
            push = (math.cos(pace * (v - first) + tau * start) for v in x)
        else:
            depth = map(operator.mul, depth, again)
    return map(level.__mul__, map(math.sin, map(operator.sub, turns, map(operator.mul, depth, push))))


def _lfo(hz, rate, fn):
    """One cycle of fn(sine), repeated."""
    n = max(1, round(rate / hz))
    return itertools.cycle([fn(math.sin(2 * math.pi * i / n)) for i in range(n)])


def _note_samples(prog, pitch, dur, rate, phase=0.0, glide_from=None, arp=None, vib=None):
    """One note as sq1-player.js's voiceNote plays it, release and all: an array of floats."""
    add, mul, chain, repeat = operator.add, operator.mul, itertools.chain, itertools.repeat
    R = RECIPES[prog]
    get, freq = R.get, 440 * 2 ** ((pitch - 69) / 12)
    a, d, s, r = get("a", 0.005), get("d", 0.3), get("s", 0.8), get("r", 0.1)
    n_on = int((dur if "rev" in R else max(0.03, dur - min(0.02, dur * 0.1))) * rate)

    # the envelope: attack, decay towards the sustain level, release
    if "rev" in R:
        env = _ramp(0.0001, 1.0, n_on)
    else:
        n_a = max(1, int(a * rate))
        env = [i / n_a for i in range(min(n_a, n_on))]
        env += [s + (1 - s) * v for v in _fall(d / 3, rate)[:n_on - len(env)]] if s < 1 else []
    held = n_on - len(env)  # decayed: at the sustain level, or silent and done
    last = s if held > 0 else env[-1]
    tail = [v * last for v in _fall(0.01 if "rev" in R else r / 3, rate)] if last > 0.0003 else []
    n = n_on + len(tail) if tail else len(env)
    env = chain(env, repeat(s, held), tail)

    # pitch: steady (None), or stretches of 32 samples that each have their own
    moves, det = None, 1  # det: whether the layers keep their detuning (a bend ends with them in tune)
    step_n = max(1, round(arp[0] / 1000 * rate)) if arp else 0
    cents = None
    if arp:
        cents = lambda t: 0  # (the steps are in moves, below)
    elif glide_from is not None and glide_from != pitch:
        gt = min(GLIDE_MAX, GLIDE_SEC + GLIDE_PER * abs(pitch - glide_from), dur / 2)
        cents = lambda t: (glide_from - pitch) * 100 * max(0, 1 - t / gt)
    elif "bend" in R:
        cents, det = lambda t: R["bend"][0] * 100 * math.exp(-3 * t / R["bend"][1]), 0
    if vib:  # the song's own vibrato replaces the instrument's
        wait, depth, hz = vib.get("delay", 0) / 1000, vib["depth"], vib.get("rate", 0)
        rise = min(wait, VIB_RISE / 1000)
    else:
        hz, depth, rise = get("vib", (5, 0, 0))
        wait, rise = 0, rise + 0.05
    if cents or depth:
        def moves():
            i = 0
            while i < n:
                t = (i + 16) / rate
                c = cents(t) if cents else 0
                if depth and t > wait:
                    c += depth * min(1, (t - wait) / rise if rise else 1) * math.sin(2 * math.pi * hz * (t - wait))
                j = i // step_n % len(arp[1]) if arp else 0
                m = min(32, step_n - i % step_n) if arp else 32  # (a step starts on its own sample)
                yield m, 2 ** (c / 1200 + (arp[1][j] / 12 if arp else 0)), j
                i += m

    # the filter: worked into the waves where it stands still, run sample by sample where a resonance moves or a fast
    # arp jumps (a wave with its filter worked in clicks at each jump)
    kind, coefs, fade, sweep = "bandpass" if "bp" in R else "lowpass", [None], None, None
    if "lp" in R:
        q, ft, fe = get("q", 1 if "bp" in R else 0.7), get("ft", 0.2), get("fe", 0)
        cut = min(16000, freq * R["lp"] + (0 if "bp" in R else 300))
        top = min(18000, cut * (1 + fe))
        coefs = [_coefs(kind, cut, q, rate)]
        if fe > 0 and ft < 0.4 and q <= 1:  # a quick sweep is a fade from a bright filter to the dark one
            fade = _fall(ft / 3, rate)[:n]
            coefs.append(_coefs(kind, top, q, rate))
        elif fe:
            sweep = [_coefs(kind, cut + (top - cut) * math.exp(-3 * i * 32 / rate / ft), q, rate) for i in range(int(min(n / rate, 2.5 * ft) * rate / 32) + 1)]
            coefs = [None]

    # the sources
    layers = ((1, 1, 0),) + get("st", ())
    total, parts, brights = sum(x[1] for x in layers), [], []
    for ratio, level, cts in layers:
        f = freq * ratio * 2 ** (cts * det / 1200)
        if "noise" in R:
            break
        if "fm" in R:
            parts.append(_fm(R["fm"], f / rate, freq * ratio / rate, phase * ratio, level / total, rate, moves and moves(), vib))
            continue
        offs = arp[1] if arp and moves else [0]
        for co in [None] if arp else coefs:
            tabs = []
            for o in offs:
                fo = f * 2 ** (o / 12)
                tabs.append([v * level / total for v in _table(_harmonics(R["w"], fo, rate), fo, rate, co, 64 if moves else 8)])
            size = max(map(len, tabs))
            tabs = [t if len(t) == size else [t[i * len(t) // size] for i in range(size)] for t in tabs]
            src = _moving(tabs, f / rate, phase * ratio % 1, moves()) if moves else _steady(tabs[0], f / rate, phase * ratio % 1)
            (brights if co and co is not coefs[0] else parts).append(src)
    if "noise" in R:
        parts = [_biquad(itertools.cycle(_noise(rate)), coefs)]
    raw, parts = (parts, []) if arp and coefs[0] and "noise" not in R else ([], parts)  # what still has to go through the filter
    if "pc" in R:  # a short partial at the start
        ratio, level, fall = R["pc"]
        w = 2 * math.pi * freq * ratio / rate
        raw.append(chain([level * v * math.sin(w * i) for i, v in enumerate(_fall(fall / 3, rate))], repeat(0.0)))
    if "nz" in R:  # breath or pick noise around the note, fading out with it
        level, fall, ratio = R["nz"]
        loud = chain([level * (0.35 + 0.65 * v) for v in _fall(fall / 3, rate)], repeat(level * 0.35))
        loud = list(itertools.islice(loud, n_on))
        loud = chain(loud, [loud[-1] * v for v in _fall(r / 3, rate)], repeat(0.0))
        raw.append(map(mul, _biquad(itertools.cycle(_noise(rate)), [_coefs("bandpass", min(15000, freq * ratio), 0.8, rate)]), loud))
    if raw:
        for layer, co, x in zip((parts, brights), coefs, itertools.tee(_sum(raw), len(coefs))):
            layer.append(_biquad(x, [co]) if co else x)
    out = _sum(parts)
    if fade:
        out = map(lambda dark, light, k: dark + (light - dark) * k, out, _sum(brights), chain(fade, repeat(0.0)))
    if sweep:
        out = _biquad(out, sweep)
    if "dr" in R:
        k, norm, tanh = R["dr"], math.tanh(R["dr"]), math.tanh
        out = (tanh(k * max(-1.0, min(1.0, x))) / norm for x in out)
    if "trem" in R:
        beat, amount = R["trem"]
        out = map(mul, out, _lfo(beat, rate, lambda v: 1 - amount / 2 + v * amount / 2))
    out = array.array("f", itertools.islice(map(mul, out, map(R["l"].__mul__, env)), n))
    if "echo" in R:
        gap, dry = int((R["echo"][0] + 0.0029) * rate), out  # (browsers add an audio block to a feedback delay)
        out = out + array.array("f", bytes(4 * 6 * gap))
        for i in range(1, 7):
            _mix(out, _scaled(dry, R["echo"][1] ** i), i * gap)
    return out


def _sum(parts):
    return functools.reduce(lambda a, b: map(operator.add, a, b), parts)


def _scaled(samples, gain):
    return array.array("f", map(gain.__mul__, samples))


def _mix(buf, samples, at):
    """Adds samples to buf from index `at`, making room if they run past its end."""
    if at + len(samples) > len(buf):
        buf.frombytes(bytes(4 * (at + len(samples) - len(buf))))
    end = at + len(samples)
    buf[at:end] = array.array("f", map(operator.add, buf[at:end], samples))


def _drum_samples(k, rate):
    """One kit sound (0 kick ... 7 crash), as sq1-player.js's drumHit plays it."""
    mul = operator.mul
    env = lambda peak, decay, attack=0.001: _ramp(0.0001, peak, int(attack * rate)) + _ramp(peak, 0.0001, int(decay * rate))
    noise = lambda kind, f, q=0: _biquad(_noise(rate), [_coefs(kind, f, q, rate)])

    def tone(w, f0, f1, d):  # a wave falling from f0 to f1 Hz over d seconds
        moves = ((1, m, 0) for m in itertools.chain(_ramp(f0 / f1, 1.0, int(d * rate)), itertools.repeat(1.0)))
        return _moving([_table(_harmonics(w, f0, rate), f1, rate, None, 64)], f1 / rate, 0, moves)

    if k == 0:
        out = map(mul, tone("sine", 150, 45, 0.12), env(0.9, 0.3))
    elif k == 1:
        a = map(mul, noise("highpass", 1200), env(0.42, 0.16))
        b = map(mul, tone("tri", 220, 160, 0.05), env(0.32, 0.07) + [0.0] * rate)
        out = map(operator.add, a, b)
    elif k == 4:  # clap: three quick bursts and a tail
        bursts = [v for n in (0.011, 0.011, 0.009) for v in (_ramp(0.5, 0.06, int(0.009 * rate)) + [0.06] * rate)[:int(n * rate)]]
        out = map(mul, noise("bandpass", 1400, 1.2), bursts + _ramp(0.4, 0.0001, int(0.169 * rate)))
    elif k in (5, 6):
        f = 392 if k == 5 else 587
        out = map(mul, _biquad(tone("square", f * 1.06, f, 0.012), [_coefs("bandpass", f * 1.5, 1.4, rate)]), env(0.55, 0.07))
    else:
        f, *shape = {2: (7000, 0.26, 0.045), 3: (7000, 0.26, 0.3), 7: (4500, 0.28, 1.1, 0.003)}[k]
        out = map(mul, noise("highpass", f), env(*shape))
    return array.array("f", out)


def render_audio(song, rate=RENDER_RATE, passes=1, should_stop=None):
    """The song as audio: an array of floats (-1..1), mono, `passes` times through (loop it only if loops(song)), plus
    the time the last notes take to ring out. Turned down if it would be too loud, never up. should_stop: called
    between notes; when it returns True, the render ends there and returns None."""
    step = 60 / song["bpm"] / song["spq"]
    total = song_length(song)
    s0 = swung_step(song, 0)
    at = lambda st: (swung_step(song, st) - s0) * step  # a stored step's time in seconds, from the first step
    voices = [0.0, 0.5, 0.25, 0.75, 0.125, 0.625, 0.375, 0.875, 0.0625, 0.5625]  # where in the wave each voice starts

    # the mix: a voice group counts as one part sharing its level, and with more than two parts the voices together are
    # scaled by sqrt(2 / parts); drums are at half level
    parts = play_parts(song)
    grouped = {k: ks for ks in song.get("groups") or [] for k in ks}
    n_parts = len({tuple(grouped.get(k, (k,))) for k, v in enumerate(parts) if v["notes"]})
    bus = (2 / n_parts) ** 0.5 if n_parts > 2 else 1.0
    todo = []  # (what to play: the arguments of _note_samples or a kit sound, when, how loud)
    for k, v in enumerate(parts):
        g = grouped.get(k)
        share = 1.0 if not g or song["parts"][g[0]].get("fast") else 1 / max(1, len([x for x in g if song["parts"][x]["notes"]])) ** 0.5
        vib = tuple((v.get("vib") or {}).items())
        for n, fr in zip(v["notes"], glide_froms(v)):
            arp = (n[3][0], tuple(n[3][1])) if len(n) > 3 else None
            what = (v["voice"], n[2], round(at(n[0] + n[1]) - at(n[0]), 6), rate, voices[k], fr, arp, vib)
            todo.append((what, at(n[0]), bus * share * level_gain(v.get("level"))))
    for st, k, soft in drum_events(song, total):
        todo.append((k, at(st), 0.5 * level_gain(song["drums"].get("level")) * (SOFT_GAIN if soft else 1.0)))

    # the same note or hit is worked out once and kept until its last use
    left, made = Counter((what, gain) for what, _, gain in todo), {}
    pass_n = int(at(total) * rate)
    buf = array.array("f", bytes(4 * pass_n))
    for what, t, gain in todo:
        if should_stop and should_stop():
            return None
        key = what, gain
        if key not in made:
            made[key] = _scaled(_drum_samples(what, rate) if isinstance(what, int) else _note_samples(*what[:7], dict(what[7])), gain)
        _mix(buf, made[key], int(t * rate))
        left[key] -= 1
        if not left[key]:
            del made[key]
    once = buf
    for p in range(1, passes):
        if p == 1:
            buf = buf[:]
        _mix(buf, once, int(at(total) * p * rate))
    # as in the player: 1.4 times the parts' sum, and never over 0.8
    gain = min(1.4, 0.8 / max(max(buf, default=0), -min(buf, default=0), 1e-9))
    return _scaled(buf, gain)


def write_wav(path, samples, rate=RENDER_RATE):
    """Samples (floats, -1..1) as a 16-bit mono WAV."""
    import sys, wave
    a = array.array("h", (max(-32767, min(32767, int(x * 32767))) for x in samples))
    if sys.byteorder == "big":
        a.byteswap()
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(a.tobytes())


def cmd_info(args):
    midi = parse_midi(args.midi)
    print(f"{args.midi}: {midi.ntracks} tracks, {midi.division} ticks/quarter, "
          f"{first_bpm(midi):.1f} bpm" + (" (tempo changes ignored)" if len(midi.tempos) > 1 else ""))
    rows = {}
    for n in midi.notes:
        r = rows.setdefault((n.track, n.channel), [0, 127, 0])
        r[0] += 1
        r[1] = min(r[1], n.pitch)
        r[2] = max(r[2], n.pitch)
    print(f"{'track':>5} {'ch':>3} {'notes':>6}  range      name")
    for (t, ch), (cnt, lo, hi) in sorted(rows.items()):
        drum = "  [drums]" if ch == 9 else ""
        print(f"{t:>5} {ch + 1:>3} {cnt:>6}  {note_name(lo):>4}-{note_name(hi):<4}  "
              f"{midi.names.get(t, '')}{drum}")


def _picker(tracks, channels, default_all):
    if tracks is None and channels is None:
        return (lambda n: n.channel != 9) if default_all else None
    return lambda n: ((tracks is None or n.track in tracks) and
                      (channels is None or (n.channel + 1) in channels))


def choose_drum_bars(build, spq, bars):
    """The drum pattern length, 1, 2 or 4 bars, whose patterns match the most windows of the song
    exactly, as the editor's import picks it: `bars` (2) unless another length does clearly better
    (by more than 0.1). `build(spq, report, bars)` builds the song at a length."""
    score = {}
    for b in (bars, 1, 4):
        report = {}
        build(spq, report, b)
        seen, exact, _ = report.get("drums", (0, 0, 0))
        score[b] = exact / seen if seen else 0
    best = bars
    for b in (1, 4):
        if score[b] > score[best] + 0.1:
            best = b
    return best


def cmd_encode(args):
    for path in args.midi:
        midi = parse_midi(path)
        has_drums = any(n.channel == 9 for n in midi.notes)
        bars = 0 if args.drums == "none" else (2 if has_drums else 0) if args.drums == "auto" else int(args.drums)
        chords = [k - 1 for k in (args.chords or []) if 1 <= k <= MAXVOICES]
        bottoms = [k - 1 for k in (args.bottom or []) if 1 <= k <= MAXVOICES]
        if args.split:
            keys = auto_voices(midi_rows(midi))
            picks = [(lambda n, k=k: (n.track, n.channel) == k) for k in keys]
            instruments = [midi.programs.get(k) for k in keys]
            for i, v in ((0, args.voice), (1, args.voice2)):
                if v is not None and i < len(instruments):
                    instruments[i] = v

            def build(spq, report, b=None):
                song = song_from_midi(midi, spq, drums_bars=bars if b is None else b, min_rest=args.min_rest, bpm=args.bpm, report=report,
                                      patterns=args.patterns, meter=not args.no_meter, picks=picks, instruments=instruments,
                                      chords=chords, bottoms=bottoms)
                report["split"] = keys
                return song
        else:
            picks = [_picker(args.track, args.channel, True), _picker(args.t2, args.c2, False)]

            def build(spq, report, b=None):
                return song_from_midi(midi, spq, picks[0], picks[1], bars if b is None else b, args.min_rest, args.bpm,
                                      DEFAULT_VOICE if args.voice is None else args.voice,
                                      DEFAULT_VOICE2 if args.voice2 is None else args.voice2,
                                      report, args.patterns, not args.no_meter, chords=chords, bottoms=bottoms)
        grid_lines = []
        if args.grid == "auto":
            trials = grid_trials(midi, build, picks, bars)
            chosen = pick_grid(trials)
            if args.drums == "auto" and bars and args.patterns > 1:
                # the pattern length (1, 2 or 4 bars) whose patterns match the most of the song exactly, as the
                # editor picks it: 2 bars unless another does clearly better
                new = choose_drum_bars(build, chosen["spq"], bars)
                if new != bars:
                    bars = new
                    trials = grid_trials(midi, build, picks, bars)
                    chosen = pick_grid(trials)
            song, report, grid = chosen["song"], chosen["report"], chosen["spq"]
            grid_lines.append(f"grid {chosen['name']} (picked by the file): {grid_note(chosen)}")
            coarser = [t for t in trials if t["spq"] < grid]
            if coarser:
                grid_lines.append("coarser grids: " + "; ".join(f"{t['name']} {grid_note(t)}" for t in coarser))
        else:
            grid = int(args.grid)
            if not 1 <= grid <= 15:
                raise SystemExit("--grid is auto or 1-15 steps per quarter note")
            if args.drums == "auto" and bars and args.patterns > 1:
                bars = choose_drum_bars(build, grid, bars)
            report = {}
            song = build(grid, report)
        if args.bar:
            song["bar"] = 0 if args.bar == 4 * grid else args.bar
        if args.loop:
            song["loop"] = True  # (dropped below if a pass is under MIN_LOOP_SECONDS)
        if args.message and clean_message(args.message):
            song["message"] = clean_message(args.message)
        if args.swing:
            song["swing"] = max(0, min(100, args.swing))
            if args.swing16:
                song["swing16"] = True
        for k in args.glide or []:
            if 1 <= k <= len(song["parts"]):
                song["parts"][k - 1]["glide"] = True
        for k in args.vibrato or []:
            if 1 <= k <= len(song["parts"]):  # a chord voice's whole group takes it, as one entry
                vib = vib_of(*vib_bytes(0, {"depth": args.vibrato_depth, "rate": args.vibrato_rate, "delay": args.vibrato_delay}))
                for j in next((ks for ks in song.get("groups") or [] if k - 1 in ks), [k - 1]):
                    song["parts"][j]["vib"] = vib
        for k in args.fast_arp or []:  # a chord voice's group: k is its first voice
            if any(ks[0] == k - 1 for ks in song.get("groups") or []):
                song["parts"][k - 1]["fast"] = max(FAST_MIN, min(255, args.fast_ms))
        literalize(song)  # the drums cut the way the composer cuts them
        if song.get("loop") and pass_seconds(song) < MIN_LOOP_SECONDS:
            del song["loop"]
            print(f"   (not marked to loop: a pass under {MIN_LOOP_SECONDS} s isn't looped by players)")
        if args.no_truncate:
            payload, cut = encode_song(stored_of(song))[0], 0
        else:
            name_bytes = len(args.name.encode("utf-8")) if args.name is not None else DEFAULT_NAME_BYTES
            budget = datagram_budget(name_bytes)
            song, payload, cut = fit_text(song, budget if args.datagram else args.text_limit, args.datagram)
        dec = decode_song(payload, own=True)
        if not song_length(dec):
            raise SystemExit(f"{path}: nothing to encode (no notes or drum hits)")
        if pass_seconds(dec) > MAX_SECONDS:
            raise SystemExit(f"{path}: runs {pass_seconds(dec) / 60:.1f} minutes, over the {MAX_SECONDS // 60}-minute limit players accept; "
                             "let it be cut to fit (drop --no-truncate) or raise the tempo")
        text = to_text(payload)
        stem = os.path.splitext(os.path.basename(path))[0]
        outdir = args.outdir or os.path.dirname(os.path.abspath(path))
        os.makedirs(outdir, exist_ok=True)
        preview = os.path.join(outdir, f"{stem}.meshseq.mid")
        write_midi(preview, dec)
        if args.bin:
            with open(os.path.join(outdir, f"{stem}.meshseq.bin"), "wb") as f:
                f.write(payload)
        print(f"== {path}")
        for line in grid_lines:
            print(f"   {line}")
        if "split" in report:
            print("   one voice per track: " + ", ".join(f"voice {i + 1} = track {t} ch {c + 1}" for i, (t, c) in enumerate(report["split"])))
        for k in range(1, MAXVOICES + 1):
            if f"voice{k}" in report:
                kept, src, folded = report[f"voice{k}"]
                print(f"   voice {k} from {src} source notes: {kept} kept" + (" as chords" if k - 1 in chords and k - 1 not in report.get("chords_dropped", []) else f", {folded} moved by an octave"))
        if report.get("chords_dropped"):
            print("   chords for voice " + " and ".join(str(k + 1) for k in reversed(report["chords_dropped"])) + " would need more than 10 voices in all: top note only")
        if "meter" in report:
            name, fits = report["meter"]
            print(f"   time signature {name}" + ("" if fits else " doesn't land on this grid: bars of 4 beats used"))
        if "drums" in report:
            seen, exact, n = report["drums"]
            if n == 1:
                print(f"   drums: most common pattern used ({exact} of {seen} pattern-length stretches matched it)")
            else:
                print(f"   drums: {n} patterns in a running order ({exact} of {seen} stretches matched one exactly)")
        for line in describe(dec, payload):
            print(f"   {line}")
        name_bytes = len(args.name.encode("utf-8")) if args.name is not None else DEFAULT_NAME_BYTES
        budget = datagram_budget(name_bytes)
        who = f'"{args.name}"' if args.name is not None else f"a {DEFAULT_NAME_BYTES}-character name"
        if cut:
            print(f"   CUT: the last {cut} bar(s) didn't fit " + (f"a datagram ({budget} bytes, sent by {who})" if args.datagram else f"{args.text_limit} characters"))
        if len(text) > args.text_limit:
            print(f"   too long for a text message ({len(text)} of {args.text_limit} characters)"
                  + (f"; fits a channel datagram ({len(payload)} of {budget} bytes, sent by {who})" if len(payload) <= budget else ""))
        print(f"   preview: {preview}")
        print(f"   {text}")
        if args.hex or args.datagram:
            print(f"   hex: {payload.hex()}")
        if args.datagram:
            print(f"   datagram (data type 0x{DATAGRAM_TYPE:04X}): {wrap_datagram(payload, args.name or '').hex()}")
        if args.dump:
            for line in dump(dec):
                print(f"   {line}")
        print()


def cmd_decode(args):
    payload = parse_payload_arg(args.payload)
    try:
        song = decode_song(payload)
    except ValueError as e:
        raise SystemExit(str(e))
    write_midi(args.output, song)
    for line in describe(song, payload):
        print(line)
    print(f"-> {args.output}")
    if args.dump:
        for line in dump(song):
            print(line)


def cmd_render(args):
    payload = parse_payload_arg(args.payload)
    try:
        song = decode_song(payload)
    except ValueError as e:
        raise SystemExit(str(e))
    passes = args.passes if args.passes else (2 if loops(song) else 1)
    t0 = time.time()
    samples = render_audio(song, args.rate, passes)
    write_wav(args.output, samples, args.rate)
    print(f"{len(samples) / args.rate:.1f} s ({passes} pass{'es' if passes > 1 else ''}) in {time.time() - t0:.1f} s -> {args.output}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="meshseq: little sequences for one short message (sq1)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("info", help="list tracks and channels in a MIDI file")
    p.add_argument("midi")
    p.set_defaults(func=cmd_info)

    p = sub.add_parser("encode", help="encode MIDI file(s), write decoded previews (game music and tracker files import in the web editor)")
    p.add_argument("midi", nargs="+")
    p.add_argument("-t", "--track", type=int, nargs="+", help="voice 1: only these track numbers (see info)")
    p.add_argument("-c", "--channel", type=int, nargs="+", help="voice 1: only these MIDI channels, 1-16")
    p.add_argument("--t2", type=int, nargs="+", help="voice 2: these track numbers (default: no voice 2)")
    p.add_argument("--c2", type=int, nargs="+", help="voice 2: these MIDI channels, 1-16")
    p.add_argument("--drums", choices=["auto", "none", "1", "2", "3", "4"], default="auto",
                   help="drum pattern length from channel 10: 1-4 bars, none, or auto (2 bars if there are drums; with --patterns above 1, the length that matches the most of the song)")
    p.add_argument("--patterns", type=int, default=1,
                   help="drum patterns, 1-8: more than 1 adds a running order (an extension; costs bytes)")
    p.add_argument("--bar", type=int, help="steps per bar (default: from the file's time signature, else 4 beats)")
    p.add_argument("--no-meter", action="store_true", help="ignore the file's time signature (bars of 4 beats)")
    p.add_argument("--grid", default="auto",
                   help="grid steps per quarter note, 1-15 (4 = 16ths, 8 = 32nds, 12 = 32nd triplets), or auto (the "
                        "default): the coarsest of 8ths, 16ths, 32nds and their triplets that keeps every note in place")
    p.add_argument("--bpm", type=float, help="override tempo")
    p.add_argument("--min-rest", type=int, default=2,
                   help="gaps shorter than this many steps join the previous note (default 2)")
    p.add_argument("--voice", "--program", type=int,
                   help=f"voice 1 GM instrument (default {DEFAULT_VOICE}, sawtooth lead; with --split, the track's own)")
    p.add_argument("--voice2", type=int,
                   help=f"voice 2 GM instrument (default {DEFAULT_VOICE2}, synth bass 1; with --split, the track's own)")
    p.add_argument("--swing", type=int, metavar="PERCENT",
                   help="swing the second 8th of each pair later (16th with --swing16): 0 straight to 100, a triplet feel")
    p.add_argument("--swing16", action="store_true",
                   help="with --swing: swing 16th notes instead of 8ths")
    p.add_argument("--glide", type=int, nargs="+", metavar="VOICE",
                   help="these voices (1-10) slide from note to note where one note runs into the next")
    p.add_argument("--vibrato", type=int, nargs="+", metavar="VOICE",
                   help="these voices (1-10) play with vibrato, in place of their instrument's own")
    p.add_argument("--vibrato-depth", type=float, default=30, metavar="CENTS",
                   help="with --vibrato: how far each way, 0-300 (default 30; 0 is no vibrato at all)")
    p.add_argument("--vibrato-rate", type=float, default=5.5, metavar="HZ",
                   help="with --vibrato: cycles a second, 3-10.5 (default 5.5)")
    p.add_argument("--vibrato-delay", type=float, default=300, metavar="MS",
                   help="with --vibrato: how long each note stays straight first, 0-750 (default 300)")
    p.add_argument("--fast-arp", type=int, nargs="+", metavar="VOICE",
                   help="these chord voices (see --chords) cycle through their notes very fast, like a tracker's arpeggio")
    p.add_argument("--fast-ms", type=int, default=FAST_MS, metavar="MS",
                   help=f"with --fast-arp: milliseconds per step, 1-255 (default {FAST_MS}: 50 a second)")
    p.add_argument("--message", metavar="TEXT",
                   help=f"a line of text that travels with the song (up to {MESSAGE_MAX} characters)")
    p.add_argument("--bottom", type=int, nargs="+", metavar="VOICE",
                   help="these voices take the bottom note at each moment (a bass line under chords), not the top")
    p.add_argument("--chords", type=int, nargs="+", metavar="VOICE",
                   help="these voices (1-10) keep every note, as a voice group, instead of the top note")
    p.add_argument("--split", action="store_true",
                   help="one voice per track, up to 10: the busiest upper track is voice 1, the lowest is voice 2, "
                        "then the rest in file order, each with its own program change. Ignores -t/-c/--t2/--c2. "
                        "Voices 3+ are an extension and cost characters")
    p.add_argument("--loop", action="store_true",
                   help="mark the sequence to repeat until stopped (a header bit; costs nothing)")
    p.add_argument("--text-limit", type=int, default=DEFAULT_TEXT_LIMIT,
                   help=f"max characters including sq1: (default {DEFAULT_TEXT_LIMIT}, a MeshCore channel; MeshCore direct message 156, room 150, Meshtastic 200)")
    p.add_argument("--datagram", action="store_true",
                   help="fit a channel datagram instead of a text message, and print its bytes")
    p.add_argument("--name", help=f"the sender name a datagram will carry, for its size (default: assume {DEFAULT_NAME_BYTES} characters)")
    p.add_argument("--no-truncate", action="store_true", help="ignore the limit")
    p.add_argument("--outdir", help="where to write previews (default: next to source)")
    p.add_argument("--bin", action="store_true", help="also write the raw payload .bin")
    p.add_argument("--hex", action="store_true", help="also print the payload as hex")
    p.add_argument("--dump", action="store_true", help="print each encoded event")
    p.set_defaults(func=cmd_encode)

    p = sub.add_parser("decode", help="decode a sequence to MIDI")
    p.add_argument("payload", help='"sq1:..." text, hex, or a .bin file')
    p.add_argument("-o", "--output", default="decoded.mid")
    p.add_argument("--dump", action="store_true")
    p.set_defaults(func=cmd_decode)

    p = sub.add_parser("render", help="render a sequence to a WAV (sounds like the editor; no dependencies)")
    p.add_argument("payload", help='"sq1:..." text, hex, or a .bin file')
    p.add_argument("-o", "--output", default="decoded.wav")
    p.add_argument("--rate", type=int, default=RENDER_RATE, help=f"sample rate (default {RENDER_RATE})")
    p.add_argument("--passes", type=int, default=0, help="times through (default: 2 if it loops, else 1)")
    p.set_defaults(func=cmd_render)

    args = ap.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
