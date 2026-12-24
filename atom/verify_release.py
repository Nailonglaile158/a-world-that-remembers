"""Read-only public host checks. Optionally compare independently sealed returns."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EXPECTED = {
    38: (1846521121, "72e1a0d46912337916bf9196076e7703b6e727fc7868c0cd3159c0071d6d44e3"),
    39: (1880494139, "3acc663518b28859b276b3b96adce34548e0256568fc2a4ebb4a5ddc91c0b406"),
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def audit(number, sandbox=None):
    root = ROOT / f"round{number+15}_run"
    host = root / f"agy{number}_host"
    total, expected = EXPECTED[number]
    for name in ("receipt.sha256", "host.sha256"):
        for line in (host/name).read_text().splitlines():
            h, key = line.split("  ", 1)
            f = (root/key).resolve()
            assert f.parent == host and sha(f.read_bytes()) == h, key
    index = (host/"index.csv").read_text().splitlines()
    checks = json.loads((host/"edge_hashes.txt").read_bytes())
    assert len(index) == len(checks) == 68
    if sandbox:
        data = (sandbox/f"r{number+15}_agy{number}_return"/"return.json").read_bytes()
        assert sha(data) == expected
        returns = json.loads(data)
        assert len(returns) == 68
    events = edges = ports = 0
    for i, row in enumerate(index, 1):
        tag = f"{i:03d}"
        assert row.split(",")[0] == tag
        width = int(row.split(",")[3])
        obj = json.loads((host/(tag+".json")).read_bytes())
        assert obj["id"] == tag and len(bytes.fromhex(obj["trajectory"])) == 32
        assert len(obj["ports"]) == 6
        events += obj["events"]
        proof = []
        for port, name in zip(obj["ports"], "P2s P3s P2m P3m P2d P3d".split()):
            ports += 1
            assert port["port"] == name and port["n"] == len(port["edges"])
            edges += port["n"]
            raw = bytes.fromhex(port["raw"])
            assert len(raw) == 28*width*width and sha(raw) == port["sha256"]
            lines = b"".join((json.dumps(e, separators=(",",":"))+"\n").encode("ascii")
                             for e in port["edges"])
            port["edge_sha256"] = sha(lines)
            proof.append([name, sha(raw), sha(lines)])
        assert checks[i-1] == dict(id=tag, ports=proof, trajectory=obj["trajectory"])
        if sandbox:
            assert obj == returns[i-1], tag
    assert events == total and ports == 408
    print(f"AGY #{number}: 68 cases, {ports} ports, {edges} edges, {events} events",
          "sealed return 0-diff" if sandbox else "host receipts OK (return not supplied)")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sandbox", type=Path)
    args = parser.parse_args()
    for audit_id in EXPECTED:
        audit(audit_id, args.sandbox)
