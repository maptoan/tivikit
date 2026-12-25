#!/usr/bin/env python3
"""Chuyển 4 secret ký vào Environment Secrets "phat-hanh" — CHỦ KHO TỰ CHẠY tại máy giữ keystore
gốc. Script không in/ghi giá trị secret ở bất kỳ đâu; mật khẩu nhập ẩn tại máy chủ kho.

Cách chạy (máy có keytool của JDK 17 + gh đã đăng nhập đúng tài khoản maptoan):
  python3 scripts/chuyen_secret_phat_hanh.py --keystore <đường dẫn keystore gốc> --alias <tên khoá> --chi-kiem
      Chỉ kiểm: gh auth đúng maptoan, keytool mở được keystore bằng mật khẩu kho, alias tồn tại,
      fingerprint SHA-256 khớp pin trong scripts/chinh-sach-phat-hanh.json. Không nạp secret.
  python3 scripts/chuyen_secret_phat_hanh.py --keystore <...> --alias <...>
      Kiểm như trên, hỏi xác nhận, rồi nạp 4 secret (KHOA_KY_BASE64, MAT_KHAU_KHO, TEN_KHOA,
      MAT_KHAU_KHOA) bằng `gh secret set <tên> --env phat-hanh --repo maptoan/tivikit` đọc stdin
      (cấm --body trên dòng lệnh). Xong in biên nhận tên secret + thời điểm từ gh secret list.
      Không tạo file tạm chứa secret; base64 keystore chỉ ở bộ nhớ tiến trình này.
Bản Repository Secrets giữ nguyên tới khi dry-run chứng minh environment tự đứng (bước 8 brief G1);
script này không xoá secret nào.
"""
import argparse
import base64
import getpass
import json
import os
import subprocess
import sys

GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(GOC, "scripts"))
from xac_minh_phat_hanh import trich_fingerprint_keytool  # noqa: E402


def chay(cmd, dau_vao=None, env=None):
    return subprocess.run(cmd, input=dau_vao, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env)


def kiem_gh(repo):
    r = chay(["gh", "api", "user", "--jq", ".login"])
    login = r.stdout.strip()
    chu_repo = repo.split("/")[0]
    if r.returncode != 0 or login != chu_repo:
        sys.exit(f"gh auth không đúng tài khoản {chu_repo} (thấy: {login or 'không đăng nhập'}); dừng, chưa nạp gì.")
    print(f"gh auth đúng tài khoản {login}.")


def kiem_keystore(keystore, alias, mat_khau_kho, pin):
    env = dict(os.environ, TIVIKIT_KS_PASS=mat_khau_kho)
    r = chay(["keytool", "-list", "-v", "-keystore", keystore, "-alias", alias,
              "-storepass:env", "TIVIKIT_KS_PASS"], env=env)
    if r.returncode != 0:
        sys.exit("keytool không mở được keystore/alias (sai mật khẩu kho, alias hoặc file); dừng, chưa nạp gì.")
    fp = trich_fingerprint_keytool(r.stdout)
    if fp is None:
        sys.exit("keytool không cho fingerprint SHA256 đọc được; dừng, chưa nạp gì.")
    if fp != pin.lower():
        sys.exit(f"Fingerprint keystore {fp} KHÔNG khớp pin {pin.lower()}; dừng, chưa nạp gì.")
    print(f"Keystore mở được, alias {alias}, fingerprint khớp pin {fp}.")


def nap_secret(ten, gia_tri, environment, repo):
    # Đọc stdin, cấm --body: giá trị không xuất hiện trên dòng lệnh tiến trình.
    r = chay(["gh", "secret", "set", ten, "--env", environment, "--repo", repo], dau_vao=gia_tri)
    if r.returncode != 0:
        sys.exit(f"gh secret set {ten} lỗi (mã {r.returncode}); dừng. Secret đã nạp trước đó giữ nguyên, "
                 "kiểm biên nhận bằng gh secret list rồi chạy lại script để nạp tiếp.")
    print(f"Đã nạp secret environment: {ten}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--keystore", required=True, help="đường dẫn keystore gốc tại máy chủ kho")
    ap.add_argument("--alias", required=True, help="tên khoá (alias) trong keystore")
    ap.add_argument("--chi-kiem", action="store_true", help="chỉ kiểm keystore/gh auth, không nạp secret")
    args = ap.parse_args(argv)
    if not os.path.isfile(args.keystore):
        sys.exit(f"Không thấy keystore: {args.keystore}")
    with open(os.path.join(GOC, "scripts", "chinh-sach-phat-hanh.json"), encoding="utf-8") as f:
        cs = json.load(f)
    repo, environment, pin = cs["repository"], cs["environment"], cs["signer_sha256"]
    kiem_gh(repo)
    mat_khau_kho = getpass.getpass("Mật khẩu kho (store password, nhập ẩn): ")
    kiem_keystore(args.keystore, args.alias, mat_khau_kho, pin)
    if args.chi_kiem:
        print("--chi-kiem: kiểm đạt, không nạp secret nào.")
        return 0
    mat_khau_khoa = getpass.getpass("Mật khẩu khoá (key password, nhập ẩn): ")
    xac_nhan = input(f"Nạp 4 secret ký vào environment {environment} của {repo}? Gõ 'nap' để tiếp tục: ")
    if xac_nhan.strip() != "nap":
        print("Đã huỷ, không nạp gì.")
        return 0
    with open(args.keystore, "rb") as f:
        khoa_b64 = base64.b64encode(f.read()).decode("ascii")
    try:
        nap_secret("KHOA_KY_BASE64", khoa_b64, environment, repo)
        nap_secret("MAT_KHAU_KHO", mat_khau_kho, environment, repo)
        nap_secret("TEN_KHOA", args.alias, environment, repo)
        nap_secret("MAT_KHAU_KHOA", mat_khau_khoa, environment, repo)
    finally:
        khoa_b64 = mat_khau_kho = mat_khau_khoa = ""
    print("Biên nhận (tên + thời điểm, không giá trị):")
    r = chay(["gh", "secret", "list", "--env", environment, "--repo", repo])
    print(r.stdout, end="")
    if r.returncode != 0:
        print("Không đọc được biên nhận; tự chạy: gh secret list --env phat-hanh --repo " + repo)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
