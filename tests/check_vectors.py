#!/usr/bin/env python3
"""Checks tools/meshseq.py against test-vectors.json.  Run: python3 tests/check_vectors.py"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import meshseq as M
from make_vectors import expected

data = json.load(open(os.path.join(HERE, "..", "test-vectors.json"), encoding="utf-8"))
failed = 0
for v in data["vectors"]:
    try:
        payload = M.b91decode(M.clean_text(v["text"])[4:]) if "text" in v else bytes.fromhex(v["hex"])
        got = expected(M.decode_song(payload), payload)
        ok = "error" not in v["expect"] and got == v["expect"]
    except ValueError as e:
        got, ok = {"error": str(e)}, "error" in v["expect"]
    print(("ok  " if ok else "FAIL"), v["name"])
    failed += not ok
print(f"{len(data['vectors']) - failed} of {len(data['vectors'])} passed")
sys.exit(1 if failed else 0)
