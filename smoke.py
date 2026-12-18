"""Invoke the development Lambda with synthetic data. Creates persistent rows."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from uuid import uuid4

run = uuid4().hex


def send(event, action, actor, **fields):
    command = dict(event_id=run + event, action=action, actor=run + actor, **fields)
    with TemporaryDirectory() as directory:
        out = Path(directory) / "response"
        meta = subprocess.check_output([
            os.getenv("AWS_BIN", "aws"), "lambda", "invoke",
            "--region", "ap-south-1", "--profile", "blanketconnect-dev",
            "--function-name", "blanketconnect-dev-commands",
            "--cli-binary-format", "raw-in-base64-out",
            "--payload", json.dumps(command), str(out)])
        if "FunctionError" in json.loads(meta):
            raise RuntimeError(out.read_text())
        return json.loads(out.read_text())


def check():
    for _ in range(2):
        assert send("d", "donate", "donor", quantity=5)["result"] == 5
    assert send("r", "request", "shelter", quantity=8)["result"] == 8
    job = send("m", "match", "system", donor=run+"donor", shelter=run+"shelter")["result"]
    with ThreadPoolExecutor(2) as pool:
        claims = list(pool.map(lambda v: send(v, "accept", v, job_id=job), ("A", "B")))
    winners = [v for v, reply in zip(("A", "B"), claims) if reply["accepted"]]
    assert len(winners) == 1, claims
    for action in ("pickup", "deliver"):
        assert send(action, action, winners[0], job_id=job)["accepted"]
    assert send("receipt", "verify", "shelter", job_id=job)["result"] == "verified"
    print("Verified delivery", job)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    check()
