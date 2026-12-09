#!/usr/bin/env python3
"""meshseq-datagram.py - send and receive sq1 sequences as MeshCore channel datagrams, for testing.

EXPERIMENTAL, like the sq1 codec. A test tool, not part of the format.

A channel datagram carries the sq1 bytes as they are (no basE91). It starts with the envelope MCO Advanced uses for
its channel formats (docs/CHANNEL_APP_DATA.md in HDDen/meshcore-open): the sender's name, then a format byte (0x44:
sq1, revision 4); then the send time (4 bytes, which also keeps two sends of one song from looking like one packet to
the mesh), then the song. The data type is 0x0180, registered to meshseq. See "Datagram form" in SPEC.md.

NEEDS
  - Python 3.8+ and the MeshCore library, 2.3.15 or later:   pip install meshcore
  - a node running companion radio firmware recent enough to have channel datagrams (CMD_SEND_CHANNEL_DATA),
    connected by USB, Bluetooth or TCP
  - meshseq.py in the same folder as this script

USE
  python3 meshseq-datagram.py ports
      list serial ports, to find your node's

  python3 meshseq-datagram.py listen --port /dev/ttyUSB0
      print every sq1 datagram (and every sq1: text message) heard, with a link that plays it

  python3 meshseq-datagram.py send --port /dev/ttyUSB0 --channel 1 "sq1:..."
      send a sequence (sq1: text, a meshseq link, hex, or a .bin file) as a datagram on channel 1, under the
      node's own name (--name to send another)

  Instead of --port: --ble AA:BB:CC:DD:EE:FF, or --tcp 192.168.1.50 (port 5000, or --tcp-port).
  Channel numbers are the node's channel slots: 0 is usually Public. Use a private test channel that both nodes
  share, so nobody else's traffic gets in the way.

A TEST OVER THE AIR
  1. Two nodes on the same channel, ideally a hop or two apart. One runs "listen", the other "send".
  2. Send a short sequence, then one near the limit (163 bytes with the name; the editor shows datagram bytes in
     amber once a sequence is too long for a text message). The listener should print the sender's name, the same
     hex and a link that plays the same thing.
  3. Check what a client without sq1 support shows when a datagram arrives: it should be nothing.
"""

import time
import argparse
import asyncio
import base64
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import meshseq  # noqa: E402  (the codec: decoding, describing, the text form)

DATA_TYPE = meshseq.DATAGRAM_TYPE  # 0x0180, registered to meshseq
ACCEPT = {meshseq.DATAGRAM_TYPE}  # (and --data-type, if given)
SITE = "https://meshseq.mxdash.net/#sq1."


def link(payload):
    return SITE + base64.urlsafe_b64encode(payload).decode().rstrip("=")


def read_sequence(arg):
    """Bytes from sq1: text, a meshseq link (#sq1.<base64url> or #sq1:<text>), hex, or a .bin file."""
    if "#" in arg and ("meshseq" in arg or arg.startswith("#")):
        frag = urllib.parse.unquote(arg.split("#", 1)[1])
        if frag.startswith("sq1."):
            b = frag[4:]
            return base64.urlsafe_b64decode(b + "=" * (-len(b) % 4))
        arg = frag
    return meshseq.parse_payload_arg(arg)


def as_bytes(data):
    """The datagram's data as bytes: the library hands it over as a hex string (or bytes, in some versions)."""
    if isinstance(data, (bytes, bytearray)):
        return bytes(data)
    if isinstance(data, str):
        return bytes.fromhex(data.replace(" ", ""))
    if isinstance(data, list):
        return bytes(data)
    raise ValueError(f"can't read datagram data of type {type(data).__name__}")


def report(payload, where):
    print(f"== {where}: {len(payload)} bytes")
    print(f"   hex:  {payload.hex()}")
    try:
        song = meshseq.decode_song(payload)
    except ValueError as e:
        print(f"   NOT a valid sq1 sequence: {e}")
        return
    for line in meshseq.describe(song, payload):
        print(f"   {line}")
    print(f"   text: {meshseq.to_text(payload)}")
    print(f"   play: {link(payload)}")
    print()


async def connect(args):
    try:
        from meshcore import MeshCore
    except ImportError:
        raise SystemExit("this needs the MeshCore library: pip install meshcore (2.3.15 or later)")
    if args.port:
        mc = await MeshCore.create_serial(args.port, args.baud)
    elif args.ble:
        mc = await MeshCore.create_ble(args.ble)
    elif args.tcp:
        mc = await MeshCore.create_tcp(args.tcp, args.tcp_port)
    else:
        raise SystemExit("say how to reach the node: --port, --ble or --tcp")
    if mc is None:
        raise SystemExit("couldn't connect to the node")
    return mc


async def cmd_send(args):
    payload = read_sequence(args.sequence)
    try:
        meshseq.decode_song(payload)
    except ValueError as e:
        raise SystemExit(f"that isn't a valid sq1 sequence: {e}")
    from meshcore import EventType
    mc = await connect(args)
    try:
        name = args.name
        if name is None:
            info = getattr(mc, "self_info", None) or {}
            name = info.get("name", "") if isinstance(info, dict) else ""
        budget = meshseq.datagram_budget(len(meshseq.clean_name(name).encode("utf-8")))
        if len(payload) > budget and not args.force:
            raise SystemExit(f"{len(payload)} bytes: with the name \"{name}\" a datagram holds {budget} "
                             f"(--force tries anyway)")
        data = meshseq.wrap_datagram(payload, name)
        res = await mc.commands.send_channel_data(args.channel, args.data_type, data)
        if res is None or res.type == EventType.ERROR:
            raise SystemExit(f"the node refused it: {getattr(res, 'payload', res)}"
                             "\n(an older firmware without channel datagrams refuses the command)")
        print(f"sent {len(payload)} bytes as \"{name}\" on channel {args.channel}, data type 0x{args.data_type:04X}")
        print(f"   hex:  {payload.hex()}")
        print(f"   datagram: {data.hex()}")
        print(f"   play: {link(payload)}")
    finally:
        await mc.disconnect()


async def cmd_listen(args):
    from meshcore import EventType
    mc = await connect(args)
    accept = ACCEPT | {args.data_type}

    async def on_data(event):
        p = event.payload if isinstance(event.payload, dict) else {}
        dtype, chan = p.get("data_type"), p.get("channel_idx")
        data = next((p[k] for k in ("data", "payload", "raw", "hex") if k in p), None)
        if dtype not in accept:
            if args.all:
                print(f"-- datagram of another type (0x{dtype or 0:04X}) on channel {chan}: {p}")
            return
        if data is None:
            print(f"!! an sq1 datagram arrived, but this script can't find its bytes in: {p}")
            return
        try:
            raw = as_bytes(data)
        except ValueError as e:
            print(f"!! {e}: {p}")
            return
        try:
            env = meshseq.unwrap_datagram(raw)
        except ValueError as e:
            print(f"!! a damaged sq1 datagram on channel {chan}: {e}: {raw.hex()}")
            return
        if env is None:
            if args.all:
                print(f"-- a datagram of type 0x{dtype:04X} on channel {chan} that isn't an sq1 envelope: {raw.hex()}")
            return
        name, when, payload = env
        snr = p.get("snr", p.get("SNR"))
        sent = time.strftime(", sent %Y-%m-%d %H:%M:%S UTC", time.gmtime(when)) if when else ""
        report(payload, f"datagram from \"{name or 'Unknown'}\" on channel {chan}{sent}" + (f", SNR {snr} dB" if snr is not None else ""))

    async def on_text(event):
        p = event.payload if isinstance(event.payload, dict) else {}
        text = p.get("text", "")
        if meshseq.PREFIX not in text:
            return
        found = meshseq.find_sequences(text)  # each sq1: at the start or after whitespace, up to the next whitespace
        if not found:
            print(f"!! sq1: text on channel {p.get('channel_idx')} that doesn't decode: {text!r}")
        for _, _, t, _ in found:
            report(meshseq.text_bytes(t), f"sq1: text on channel {p.get('channel_idx')}")

    mc.subscribe(EventType.CHANNEL_DATA_RECV, on_data)
    mc.subscribe(EventType.CHANNEL_MSG_RECV, on_text)
    await mc.start_auto_message_fetching()
    types = ", ".join(f"0x{t:04X}" for t in sorted(accept))
    print(f"listening for sq1 datagrams (data type {types}) and sq1: text. ctrl+c to stop.\n")
    try:
        while True:
            await asyncio.sleep(3600)
    finally:
        await mc.stop_auto_message_fetching()
        await mc.disconnect()


def cmd_ports(_args):
    try:
        from serial.tools import list_ports
    except ImportError:
        raise SystemExit("listing ports needs pyserial (it comes with the meshcore library)")
    ports = list(list_ports.comports())
    if not ports:
        print("no serial ports found")
    for p in ports:
        print(f"{p.device}  {p.description}")


def main():
    ap = argparse.ArgumentParser(description="send and receive sq1 sequences as MeshCore channel datagrams")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def node(p):
        p.add_argument("--port", help="serial port of the node, e.g. /dev/ttyUSB0 or COM3")
        p.add_argument("--baud", type=int, default=115200)
        p.add_argument("--ble", help="Bluetooth address of the node")
        p.add_argument("--tcp", help="host name or address of a node on the network")
        p.add_argument("--tcp-port", type=int, default=5000)
        p.add_argument("--data-type", type=lambda v: int(v, 0), default=DATA_TYPE,
                       help=f"datagram data type (default 0x{DATA_TYPE:04X})")

    s = sub.add_parser("send", help="send a sequence as a channel datagram")
    node(s)
    s.add_argument("--channel", type=int, required=True, help="channel slot on the node (0 is usually Public)")
    s.add_argument("--name", help="the sender name the datagram carries (default: the node's own name)")
    s.add_argument("--force", action="store_true", help="send even past the size limit")
    s.add_argument("sequence", help='sq1: text, a meshseq link, hex, or a .bin file')

    l = sub.add_parser("listen", help="print sq1 datagrams and sq1: messages as they arrive")
    node(l)
    l.add_argument("--all", action="store_true", help="also print datagrams of other types")

    sub.add_parser("ports", help="list serial ports")

    args = ap.parse_args()
    if args.cmd == "ports":
        cmd_ports(args)
        return
    try:
        asyncio.run(cmd_send(args) if args.cmd == "send" else cmd_listen(args))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
