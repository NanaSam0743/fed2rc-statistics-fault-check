"""Download the UCR 2018 archive from Zenodo record 11198697.

Writes ../code/ucr.zip and verifies the MD5 of the archive used for the
paper. No dataset is bundled with this repository.
"""
import hashlib, json, os, urllib.request

RECORD = "https://zenodo.org/api/records/11198697"
EXPECTED_MD5 = "01330c39d2f2fbc18774ee4207520976"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "code", "ucr.zip")

def main():
    with urllib.request.urlopen(RECORD) as r:
        meta = json.load(r)
    files = meta.get("files", [])
    match = [f for f in files if EXPECTED_MD5 in str(f.get("checksum", ""))]
    if len(match) != 1:
        raise SystemExit(f"Expected one file with MD5 {EXPECTED_MD5}, found {len(match)}; "
                         "download manually from https://zenodo.org/records/11198697")
    url = match[0]["links"]["self"]
    print("Downloading", match[0].get("key"), "->", OUT)
    urllib.request.urlretrieve(url, OUT)
    h = hashlib.md5()
    with open(OUT, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    if h.hexdigest() != EXPECTED_MD5:
        raise SystemExit(f"MD5 mismatch: {h.hexdigest()} != {EXPECTED_MD5}")
    print("MD5 verified:", EXPECTED_MD5)

if __name__ == "__main__":
    main()
