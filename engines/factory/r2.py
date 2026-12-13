#!/usr/bin/env python3
"""Time-limited upload and watch links for the private R2 bucket `video-factory-clips` (AWS Signature V4, standard library only).
The factory server gets links, never the store's keys.

  python3 -I r2.py links <prefix> <name> [<name> ...]     one line per name: name <TAB> PUT link <TAB> GET link (7 days)

Keys: R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY from the environment, else video-generator/.env.local. Never printed."""
import datetime, hashlib, hmac, os, sys
from pathlib import Path
from urllib.parse import quote

BUCKET = "video-factory-clips"
WEEK = 604800   # the longest a presigned link may live


def presign(method, host, path, access, secret, region="auto", amzdate=None, expires=WEEK):
    """A link that lets its holder do one `method` on one object until it expires."""
    amzdate = amzdate or datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    scope = f"{amzdate[:8]}/{region}/s3/aws4_request"
    query = {"X-Amz-Algorithm": "AWS4-HMAC-SHA256", "X-Amz-Credential": f"{access}/{scope}", "X-Amz-Date": amzdate,
             "X-Amz-Expires": str(expires), "X-Amz-SignedHeaders": "host"}
    q = "&".join(f"{quote(k, safe='')}={quote(v, safe='')}" for k, v in sorted(query.items()))
    path = quote(path, safe="/-_.~")
    request = "\n".join([method, path, q, f"host:{host}\n", "host", "UNSIGNED-PAYLOAD"])
    to_sign = "\n".join(["AWS4-HMAC-SHA256", amzdate, scope, hashlib.sha256(request.encode()).hexdigest()])
    key = ("AWS4" + secret).encode()
    for part in (amzdate[:8], region, "s3", "aws4_request"):
        key = hmac.new(key, part.encode(), hashlib.sha256).digest()
    return f"https://{host}{path}?{q}&X-Amz-Signature={hmac.new(key, to_sign.encode(), hashlib.sha256).hexdigest()}"


def keys():
    want = ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY"); got = {k: os.environ.get(k, "").strip() for k in want}
    env = Path(__file__).resolve().parents[2] / ".env.local"
    if not all(got.values()) and env.exists():
        for line in env.read_text().splitlines():
            k, _, v = line.partition("=")
            if k in want and not got[k]: got[k] = v.strip().strip("\"'")
    if not all(got.values()): raise SystemExit("R2 keys not found (environment or video-generator/.env.local)")
    return got


def links(prefix, names):
    k = keys(); host = f"{k['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com"
    for n in names:
        path = f"/{BUCKET}/{prefix.strip('/')}/{n}"
        yield n, *(presign(m, host, path, k["R2_ACCESS_KEY_ID"], k["R2_SECRET_ACCESS_KEY"]) for m in ("PUT", "GET"))


if __name__ == "__main__":
    if len(sys.argv) < 4 or sys.argv[1] != "links": raise SystemExit(__doc__)
    for row in links(sys.argv[2], sys.argv[3:]): print("\t".join(row))
