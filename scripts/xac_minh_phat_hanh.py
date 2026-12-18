#!/usr/bin/env python3
"""T03: xác minh phát hành chính thức fail-closed (không khóa thật trong test).

Kiểm: đúng repo/ref, đúng một signer khớp pin, cap-nhat.json khớp version/hash/cỡ,
tag đúng v<version>. Mọi lệch đều thoát 1 trước khi công bố.
"""
import hashlib
import json
import os
import re
import sys

GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PIN = "d61202648ef473769fe6f976c611db69bb7770a1190c016f1a194d899b7a372b"


def loi(msg):
    print(f"::error::{msg}")
    return 1


def kiem_moi_truong(repo, ref):
    if repo != "maptoan/tivikit":
        return loi(f"repo không phải maptoan/tivikit: {repo}")
    if ref != "refs/heads/main":
        return loi(f"ref không phải refs/heads/main: {ref}")
    return 0


def kiem_signer(output_apksigner, pin=PIN):
    """Đúng MỘT chứng chỉ signer và khớp pin; thiếu/dư/sai đều chặn."""
    digests = re.findall(r"Signer #\d+ certificate SHA-256 digest:\s*([0-9a-fA-F:]+)", output_apksigner)
    if not digests:  # định dạng cũ: "SHA-256 digest: <hex>"
        digests = re.findall(r"SHA-256 digest:\s*([0-9a-fA-F:]+)", output_apksigner)
    chuan = [d.replace(":", "").lower() for d in digests]
    if len(chuan) != 1:
        return loi(f"signer phải đúng 1, thấy {len(chuan)}")
    if chuan[0] != pin.lower():
        return loi("signer không khớp pin khóa MTVkit cố định")
    return 0


def kiem_cap_nhat(duong_json, ban, duong_apk):
    try:
        d = json.load(open(duong_json, encoding="utf-8"))
    except Exception as e:
        return loi(f"cap-nhat.json không đọc được: {e}")
    app = d.get("app", d)
    for truong in ("versionCode", "versionName", "apk", "sha256", "co"):
        if truong not in app:
            return loi(f"cap-nhat.json thiếu trường {truong}")
    if app["versionName"] != ban:
        return loi(f"versionName {app['versionName']} != {ban}")
    lon, tn, va = (int(x) for x in ban.split("."))
    if app["versionCode"] != lon * 10000 + tn * 100 + va:
        return loi("versionCode không khớp versionName")
    if not str(app["apk"]).endswith(f"/maptoan/tivikit/releases/download/v{ban}/MTVkit-{ban}.apk"):
        return loi(f"URL OTA sai kho/tag/tên: {app['apk']}")
    data = open(duong_apk, "rb").read()
    if app["co"] != len(data):
        return loi("cỡ APK trong cap-nhat.json không khớp byte thật")
    if app["sha256"].lower() != hashlib.sha256(data).hexdigest():
        return loi("sha256 trong cap-nhat.json không khớp APK")
    return 0


def main(argv):
    if len(argv) >= 2 and argv[1] == "moi-truong":
        return kiem_moi_truong(os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GITHUB_REF", ""))
    if len(argv) >= 3 and argv[1] == "signer":
        return kiem_signer(open(argv[2], encoding="utf-8", errors="replace").read())
    if len(argv) >= 5 and argv[1] == "cap-nhat":
        return kiem_cap_nhat(argv[2], argv[3], argv[4])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
