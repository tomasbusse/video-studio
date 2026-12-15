#!/usr/bin/env python3
"""Time-limited upload and watch links for the private R2 bucket `video-factory-clips` (AWS Signature V4, standard library only).
The factory server gets links, never the store's keys.

  python3 -I r2.py links <prefix> <name> [<name> ...]     one line per name: name <TAB> PUT link <TAB> GET link (7 days)
  python3 -I r2.py put <key> <file>  |  get <key> <file>  |  list <prefix>      (the film runner's own uses; no link is printed)

Copied from englisch-music videos/_songfilm/tools/r2.py (2026-12-13), which runs the GitHub film runner. Change here: put() takes a content type.

Keys: R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY from the environment, else ~/apps/video-generator/.env.local. Never printed."""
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
    env = Path.home() / "apps/video-generator/.env.local"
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


def _link(method, key, query=""):
    k = keys(); host = f"{k['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com"
    url = presign(method, host, f"/{BUCKET}/{key.strip('/')}" if key else f"/{BUCKET}", k["R2_ACCESS_KEY_ID"], k["R2_SECRET_ACCESS_KEY"], expires=3600)
    return url


def _curl(args):
    """curl with the link on stdin (a config line), so no link shows in a process list or a log."""
    import subprocess
    *rest, url = args
    r = subprocess.run(["curl", "-sS", "-f", "--globoff", "--retry", "4", "--retry-all-errors", "-K", "-", *rest], input=f'url = "{url}"\n',
                       capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"r2: curl failed ({r.returncode}): {r.stderr.strip()[:200].split('?')[0]}")
    return r.stdout


def put(key, file, content_type="application/octet-stream"):
    _curl(["-X", "PUT", "-H", f"Content-Type: {content_type}", "--upload-file", str(file), "-o", "/dev/null", _link("PUT", key)])


def get(key, file):
    Path(file).parent.mkdir(parents=True, exist_ok=True)
    part = f"{file}.part"
    _curl(["-o", part, _link("GET", key)])
    Path(part).replace(file)


def delete(key):
    _curl(["-X", "DELETE", "-o", "/dev/null", _link("DELETE", key)])


def exists(key):
    import subprocess
    r = subprocess.run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "-r", "0-0", "-K", "-"],
                       input=f'url = "{_link("GET", key)}"\n', capture_output=True, text=True)
    return r.stdout.strip() in ("200", "206")


def list_keys(prefix):
    """Every key under a prefix (ListObjectsV2, presigned: the query goes into the signature)."""
    import re, xml.etree.ElementTree as ET
    k = keys(); host = f"{k['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com"
    out, token = [], None
    while True:
        extra = {"list-type": "2"}
        if prefix.strip("/"): extra["prefix"] = prefix.strip("/") + "/"   # "" lists the whole bucket
        if token: extra["continuation-token"] = token
        url = presign_query("GET", host, f"/{BUCKET}", k["R2_ACCESS_KEY_ID"], k["R2_SECRET_ACCESS_KEY"], extra)
        root = ET.fromstring(_curl([url]))
        ns = re.match(r"\{.*\}", root.tag).group(0) if root.tag.startswith("{") else ""
        out += [c.find(f"{ns}Key").text for c in root.findall(f"{ns}Contents")]
        token = root.findtext(f"{ns}NextContinuationToken")
        if not token: return out


def presign_query(method, host, path, access, secret, extra, region="auto", expires=3600):
    """presign() with extra query parameters signed in (needed for a bucket listing)."""
    amzdate = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    scope = f"{amzdate[:8]}/{region}/s3/aws4_request"
    query = {"X-Amz-Algorithm": "AWS4-HMAC-SHA256", "X-Amz-Credential": f"{access}/{scope}", "X-Amz-Date": amzdate,
             "X-Amz-Expires": str(expires), "X-Amz-SignedHeaders": "host", **extra}
    q = "&".join(f"{quote(k, safe='')}={quote(v, safe='')}" for k, v in sorted(query.items()))
    path = quote(path, safe="/-_.~")
    request = "\n".join([method, path, q, f"host:{host}\n", "host", "UNSIGNED-PAYLOAD"])
    to_sign = "\n".join(["AWS4-HMAC-SHA256", amzdate, scope, hashlib.sha256(request.encode()).hexdigest()])
    key = ("AWS4" + secret).encode()
    for part in (amzdate[:8], region, "s3", "aws4_request"):
        key = hmac.new(key, part.encode(), hashlib.sha256).digest()
    return f"https://{host}{path}?{q}&X-Amz-Signature={hmac.new(key, to_sign.encode(), hashlib.sha256).hexdigest()}"


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "links" and len(sys.argv) >= 4:
        for row in links(sys.argv[2], sys.argv[3:]): print("\t".join(row))
    elif cmd == "put" and len(sys.argv) == 4: put(sys.argv[2], sys.argv[3]); print("put", sys.argv[2])
    elif cmd == "get" and len(sys.argv) == 4: get(sys.argv[2], sys.argv[3]); print("got", sys.argv[2])
    elif cmd == "list" and len(sys.argv) == 3: print("\n".join(list_keys(sys.argv[2])))
    else: raise SystemExit(__doc__)
