#!/usr/bin/env python3
"""Xác minh phát hành fail-closed (Đợt 1 khép G1). Nguồn kỳ vọng duy nhất:
scripts/chinh-sach-phat-hanh.json (repo/ref/environment/package/pin signer, bảng đóng băng
16 APK phụ + tren-tv.jar, SHA scrcpy, neo Home). Không override repo/ref/pin qua env/input;
sandbox thay nội dung JSON trong bản sao của nó.

Lệnh:
  moi-truong                      GITHUB_REPOSITORY/GITHUB_REF khớp policy
  signer <file apksigner>         đúng 1 signer khớp pin production; in fingerprint thực tế
  cap-nhat <json> <bản> <apk>     cap-nhat.json khớp bản/hash/cỡ, URL OTA khớp tuyệt đối (0A-04)
  manifest <apk-ngoài> --ban <bản> --ra <manifest.json>
                                  trích assets từ APK ngoài cuối cùng, verify 17 APK (app chính +
                                  16 phụ) + signer tren-tv.jar + SHA scrcpy + neo Home, so pin production
  asset-repo                      asset trong repo so bảng đóng băng khoá cũ (cổng kiem-tra; bắt asset
                                  bị thay trong PR, KHÔNG thay manifest artifact cuối so pin production)
  draft <assets.json> <bản> <dist>  draft release đọc lại tên + digest từng asset (0A-05)
  khoa-ky                         ky.properties: keystore mở được, alias + fingerprint khớp pin
                                  (chạy trước khi dựng app phụ; mật khẩu qua env của tiến trình con)
  tinh                            cổng tĩnh: fallback ký debug / uses: chưa pin SHA / cơ chế tự phát
                                  hành cũ / nội suy secret trong run: / mật khẩu trên dòng lệnh = 0
Mọi lệch thoát 1, nêu tên file/trường sai. Không in giá trị secret.
"""
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILE_CHINH_SACH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chinh-sach-phat-hanh.json")


def doc_chinh_sach():
    with open(FILE_CHINH_SACH, encoding="utf-8") as f:
        return json.load(f)


def loi(msg):
    # stderr: stdout là hợp đồng máy đọc (SHA manifest/fingerprint) bị command
    # substitution trong workflow nuốt — lỗi in stdout sẽ mất khỏi log.
    print(f"::error::{msg}", file=sys.stderr)
    return 1


def sha256_byte(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(duong):
    h = hashlib.sha256()
    with open(duong, "rb") as f:
        for khoi in iter(lambda: f.read(1 << 20), b""):
            h.update(khoi)
    return h.hexdigest()


def kiem_moi_truong(repo, ref, cs=None):
    cs = cs or doc_chinh_sach()
    if repo != cs["repository"]:
        return loi(f"repo không phải {cs['repository']}: {repo}")
    if ref != cs["ref"]:
        return loi(f"ref không phải {cs['ref']}: {ref}")
    return 0


def trich_fingerprint(output_apksigner):
    """Fingerprint signer duy nhất từ output apksigner verify --print-certs; None nếu không đúng 1."""
    digests = re.findall(r"Signer #\d+ certificate SHA-256 digest:\s*([0-9a-fA-F:]+)", output_apksigner)
    if not digests:  # định dạng cũ: "SHA-256 digest: <hex>"
        digests = re.findall(r"SHA-256 digest:\s*([0-9a-fA-F:]+)", output_apksigner)
    chuan = [d.replace(":", "").lower() for d in digests]
    return chuan[0] if len(chuan) == 1 and re.fullmatch(r"[0-9a-f]{64}", chuan[0]) else None


def kiem_signer(output_apksigner, pin=None, cs=None):
    """Đúng MỘT signer khớp pin; đạt thì in fingerprint thực tế ra stdout."""
    cs = cs or doc_chinh_sach()
    pin = (pin or cs["signer_sha256"]).lower()
    fp = trich_fingerprint(output_apksigner)
    if fp is None:
        return loi("signer phải đúng 1 chứng chỉ SHA-256 đọc được")
    if fp != pin:
        return loi("signer không khớp pin khoá MTVkit cố định")
    print(fp)
    return 0


def kiem_cap_nhat(duong_json, ban, duong_apk, cs=None):
    cs = cs or doc_chinh_sach()
    try:
        with open(duong_json, encoding="utf-8") as f:
            d = json.load(f)
    except Exception as e:
        return loi(f"cap-nhat.json không đọc được: {e}")
    app = d.get("app", d)
    for truong in ("versionCode", "versionName", "apk", "sha256", "co"):
        if truong not in app:
            return loi(f"cap-nhat.json thiếu trường {truong}")
    if app["versionName"] != ban:
        return loi(f"versionName {app['versionName']} != {ban}")
    try:
        lon, tn, va = (int(x) for x in ban.split("."))
    except ValueError:
        return loi(f"số bản không hợp lệ: {ban}")
    if app["versionCode"] != lon * 10000 + tn * 100 + va:
        return loi("versionCode không khớp versionName")
    # 0A-04: khớp tuyệt đối toàn bộ URL (host + repo từ policy + tag + tên file), không endswith.
    url_dung = f"https://github.com/{cs['repository']}/releases/download/v{ban}/MTVkit-{ban}.apk"
    if app["apk"] != url_dung:
        return loi(f"URL OTA sai host/repo/tag/tên: {app['apk']} (cần {url_dung})")
    data = open(duong_apk, "rb").read()
    if app["co"] != len(data):
        return loi("cỡ APK trong cap-nhat.json không khớp byte thật")
    if str(app["sha256"]).lower() != sha256_byte(data):
        return loi("sha256 trong cap-nhat.json không khớp APK")
    return 0


def tim_cong_cu(ten):
    """apksigner/aapt2 trong Android SDK (ANDROID_HOME/ANDROID_SDK_ROOT) hoặc PATH."""
    for goc_sdk in (os.environ.get("ANDROID_HOME"), os.environ.get("ANDROID_SDK_ROOT")):
        if goc_sdk:
            ung = sorted(glob.glob(os.path.join(goc_sdk, "build-tools", "*", ten)))
            if ung:
                return ung[-1]
    return shutil.which(ten)


def chay_apksigner(duong_file):
    cong_cu = tim_cong_cu("apksigner")
    if not cong_cu:
        raise RuntimeError("không tìm thấy apksigner trong Android SDK/PATH")
    r = subprocess.run([cong_cu, "verify", "--print-certs", duong_file],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"apksigner verify lỗi: {(r.stderr or r.stdout).strip()[:300]}")
    return r.stdout


def chay_aapt2(duong_file):
    cong_cu = tim_cong_cu("aapt2")
    if not cong_cu:
        raise RuntimeError("không tìm thấy aapt2 trong Android SDK/PATH")
    r = subprocess.run([cong_cu, "dump", "badging", duong_file],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"aapt2 dump badging lỗi: {(r.stderr or r.stdout).strip()[:300]}")
    return r.stdout


def doc_badging(output_aapt2):
    """(package, versionCode) từ dòng package: của aapt2 dump badging; (None, None) nếu không đọc được."""
    m = re.search(r"package: name='([^']+)' versionCode='(\d+)'", output_aapt2)
    return (m.group(1), int(m.group(2))) if m else (None, None)


def _kiem_mot_file(ten, data, ky_vong_package, ky_vong_version, pin, chay_ky, chay_badging, thu_muc_tam):
    """Verify một APK/jar: signer đúng 1 khớp pin, package/versionCode khớp bảng. Trả (mục manifest, [lỗi])."""
    loi_ds = []
    duong = os.path.join(thu_muc_tam, ten)
    with open(duong, "wb") as f:
        f.write(data)
    fp = None
    try:
        fp = trich_fingerprint(chay_ky(duong))
    except Exception as e:
        loi_ds.append(f"{ten}: {e}")
    if fp is None and not loi_ds:
        loi_ds.append(f"{ten}: signer không đúng 1 chứng chỉ đọc được")
    elif fp is not None and fp != pin.lower():
        loi_ds.append(f"{ten}: signer {fp} không khớp pin {pin.lower()}")
    package, version = None, None
    try:
        package, version = doc_badging(chay_badging(duong))
    except Exception as e:
        loi_ds.append(f"{ten}: {e}")
    if package != ky_vong_package:
        loi_ds.append(f"{ten}: package {package} != {ky_vong_package}")
    if version != ky_vong_version:
        loi_ds.append(f"{ten}: versionCode {version} != {ky_vong_version}")
    muc = {"ten": ten, "package": package, "versionCode": version,
           "sha256": sha256_byte(data), "fingerprint": fp}
    return muc, loi_ds


def tao_manifest(apk_ngoai, ban=None, cs=None, chay_ky=None, chay_badging=None):
    """Manifest artifact cuối: app chính + 16 APK phụ + tren-tv.jar so pin production, SHA scrcpy,
    neo Home. Trả (manifest dict, [lỗi]); lỗi rỗng mới được công bố."""
    cs = cs or doc_chinh_sach()
    chay_ky = chay_ky or chay_apksigner
    chay_badging = chay_badging or chay_aapt2
    pin = cs["signer_sha256"]
    loi_ds = []
    manifest = {"ban": ban, "repository": cs["repository"]}
    with tempfile.TemporaryDirectory() as tam:
        # App chính (APK ngoài).
        try:
            data_ngoai = open(apk_ngoai, "rb").read()
        except OSError as e:
            return manifest, [f"không đọc được APK ngoài {apk_ngoai}: {e}"]
        version_ngoai = None
        if ban:
            try:
                lon, tn, va = (int(x) for x in ban.split("."))
                version_ngoai = lon * 10000 + tn * 100 + va
            except ValueError:
                loi_ds.append(f"số bản không hợp lệ: {ban}")
        muc, l = _kiem_mot_file(os.path.basename(apk_ngoai), data_ngoai, cs["package"],
                                version_ngoai, pin, chay_ky, chay_badging, tam)
        if version_ngoai is None and ban is None:
            l = [x for x in l if "versionCode" not in x]
        manifest["app_chinh"] = muc
        loi_ds += l
        # Asset đóng trong APK ngoài: đúng tập kỳ vọng, không thiếu/không thừa APK/jar lạ.
        try:
            z = zipfile.ZipFile(apk_ngoai)
        except Exception as e:
            return manifest, loi_ds + [f"APK ngoài không phải zip đọc được: {e}"]
        # Đếm entry thô: trùng tên asset hoặc APK/jar lồng thư mục con là fail
        # (Android đọc bản nào khi trùng entry không xác định).
        entry_asset = [n for n in z.namelist()
                       if n.startswith("assets/") and n.endswith((".apk", ".jar"))]
        for n in sorted({n for n in entry_asset if entry_asset.count(n) > 1}):
            loi_ds.append(f"asset trùng entry trong APK ngoài: {n}")
        for n in sorted({n for n in entry_asset if "/" in n[len("assets/"):]}):
            loi_ds.append(f"asset APK/jar lồng thư mục trong APK ngoài: {n}")
        trong_zip = {n[len("assets/"):] for n in entry_asset
                     if "/" not in n[len("assets/"):]}
        ky_vong_ten = {m["ten"] for m in cs["apk_dong_bang"]} | {cs["tren_tv"]["ten"], cs["scrcpy"]["ten"]}
        for ten in sorted(ky_vong_ten - trong_zip):
            loi_ds.append(f"thiếu asset trong APK ngoài: assets/{ten}")
        for ten in sorted(trong_zip - ky_vong_ten):
            loi_ds.append(f"asset APK/jar lạ trong APK ngoài: assets/{ten}")
        manifest["apk_phu"] = []
        for mv in cs["apk_dong_bang"]:
            ten = mv["ten"]
            if ten not in trong_zip:
                continue
            data = z.read("assets/" + ten)
            muc, l = _kiem_mot_file(ten, data, mv["package"], mv["versionCode"],
                                    pin, chay_ky, chay_badging, tam)
            manifest["apk_phu"].append(muc)
            loi_ds += l
            neo = cs.get("neo_home", {}).get(ten)
            if neo and muc["sha256"] != neo:
                loi_ds.append(f"{ten}: SHA-256 {muc['sha256']} lệch neo Home {neo} (đo từ bản phát hành gần nhất)")
        tt = cs["tren_tv"]
        if tt["ten"] in trong_zip:
            muc, l = _kiem_mot_file(tt["ten"], z.read("assets/" + tt["ten"]), tt["package"],
                                    tt["versionCode"], pin, chay_ky, chay_badging, tam)
            manifest["tren_tv"] = muc
            loi_ds += l
        sc = cs["scrcpy"]
        if sc["ten"] in trong_zip:
            sha = sha256_byte(z.read("assets/" + sc["ten"]))
            manifest["scrcpy"] = {"ten": sc["ten"], "sha256": sha}
            if sha != sc["sha256"]:
                loi_ds.append(f"{sc['ten']}: SHA-256 {sha} != ghim {sc['sha256']}")
    return manifest, loi_ds


def kiem_asset_repo(goc=None, cs=None, chay_ky=None, chay_badging=None):
    """Cổng thường trực kiem-tra: asset trong repo so bảng đóng băng khoá cũ ec4c282e… + SHA repo.
    Bắt asset bị thay trong PR; không thay manifest artifact cuối (pin production)."""
    cs = cs or doc_chinh_sach()
    chay_ky = chay_ky or chay_apksigner
    chay_badging = chay_badging or chay_aapt2
    goc = goc or GOC
    assets = os.path.join(goc, "app", "src", "main", "assets")
    loi_ds = []
    with tempfile.TemporaryDirectory() as tam:
        for mv in list(cs["apk_dong_bang"]) + [cs["tren_tv"]]:
            duong = os.path.join(assets, mv["ten"])
            if not os.path.isfile(duong):
                loi_ds.append(f"thiếu asset repo: {mv['ten']}")
                continue
            data = open(duong, "rb").read()
            if sha256_byte(data) != mv["sha256_repo"]:
                loi_ds.append(f"{mv['ten']}: SHA-256 lệch bảng đóng băng repo")
            _, l = _kiem_mot_file(mv["ten"], data, mv["package"], mv["versionCode"],
                                  cs["signer_cu_repo"], chay_ky, chay_badging, tam)
            loi_ds += l
    sc = cs["scrcpy"]
    duong_sc = os.path.join(assets, sc["ten"])
    if not os.path.isfile(duong_sc) or sha256_file(duong_sc) != sc["sha256"]:
        loi_ds.append(f"{sc['ten']}: SHA-256 lệch ghim trong repo")
    return loi_ds


def kiem_draft(duong_assets_json, ban, thu_muc_dist, cs=None):
    """0A-05: draft phải đúng tên asset theo policy và digest khớp byte trong dist/."""
    cs = cs or doc_chinh_sach()
    try:
        with open(duong_assets_json, encoding="utf-8") as f:
            du_lieu = json.load(f)
    except Exception as e:
        return loi(f"assets draft không đọc được: {e}")
    assets = du_lieu.get("assets", du_lieu) if isinstance(du_lieu, dict) else du_lieu
    ten_ds = [a.get("name") for a in assets if isinstance(a, dict)]
    trung = sorted({t for t in ten_ds if ten_ds.count(t) > 1}, key=str)
    if trung:
        return loi(f"draft có asset trùng tên: {trung}")
    thuc = {a.get("name"): a.get("digest") for a in assets if isinstance(a, dict)}
    ky_vong = [mau.format(ban=ban) for mau in cs["assets_release"]]
    if sorted(thuc) != sorted(ky_vong):
        return loi(f"draft asset {sorted(thuc)} != kỳ vọng {sorted(ky_vong)}")
    for ten in ky_vong:
        duong = os.path.join(thu_muc_dist, ten)
        if not os.path.isfile(duong):
            return loi(f"thiếu file dist để đối chiếu digest: {ten}")
        can = "sha256:" + sha256_file(duong)
        if thuc.get(ten) != can:
            return loi(f"digest draft {ten}: {thuc.get(ten)} != {can}")
    return 0


def doc_ky_properties(duong=None):
    duong = duong or os.path.join(GOC, "ky.properties")
    thuoc = {}
    with open(duong, encoding="utf-8") as f:
        for dong in f:
            dong = dong.strip()
            if dong and not dong.startswith("#") and "=" in dong:
                k, v = dong.split("=", 1)
                thuoc[k.strip()] = v.strip()
    return thuoc


def trich_fingerprint_keytool(output_keytool):
    m = re.search(r"SHA256:\s*([0-9A-Fa-f:]+)", output_keytool)
    if not m:
        m = re.search(r"SHA-256:\s*([0-9A-Fa-f:]+)", output_keytool)
    if not m:
        return None
    fp = m.group(1).replace(":", "").lower()
    return fp if re.fullmatch(r"[0-9a-f]{64}", fp) else None


def kiem_khoa_ky(cs=None, chay_keytool=None):
    """Keystore trong ky.properties mở được bằng mật khẩu kho, alias tồn tại, fingerprint khớp pin.
    Mật khẩu chỉ qua env của tiến trình keytool (-storepass:env), không dòng lệnh/log."""
    cs = cs or doc_chinh_sach()
    try:
        ky = doc_ky_properties()
    except OSError as e:
        return loi(f"không đọc được ky.properties: {e}")
    for truong in ("storeFile", "storePassword", "keyAlias", "keyPassword"):
        if not ky.get(truong):
            return loi(f"ky.properties thiếu trường {truong}")
    store = ky["storeFile"]
    if not os.path.isabs(store):
        store = os.path.join(GOC, store)
    if not os.path.isfile(store):
        return loi("ky.properties: storeFile không tồn tại")
    if chay_keytool is None:
        def chay_keytool(store, alias, mat_khau):
            env = dict(os.environ, TIVIKIT_KS_PASS=mat_khau)
            r = subprocess.run(["keytool", "-list", "-v", "-keystore", store, "-alias", alias,
                                "-storepass:env", "TIVIKIT_KS_PASS"],
                               capture_output=True, text=True, encoding="utf-8",
                               errors="replace", env=env)
            if r.returncode != 0:
                raise RuntimeError("keytool không mở được keystore/alias (sai mật khẩu kho hoặc alias)")
            return r.stdout
    try:
        output = chay_keytool(store, ky["keyAlias"], ky["storePassword"])
    except Exception as e:
        return loi(f"kiểm khoá ký thất bại: {e}")
    fp = trich_fingerprint_keytool(output)
    if fp is None:
        return loi("keytool không cho fingerprint SHA256 đọc được")
    if fp != cs["signer_sha256"].lower():
        return loi("fingerprint keystore không khớp pin khoá MTVkit cố định")
    print(fp)
    return 0


def kiem_tinh(goc=None):
    """Cổng tĩnh §10.1. Trả danh sách lỗi (rỗng = đạt)."""
    goc = goc or GOC
    loi_ds = []

    def doc(duong):
        try:
            with open(duong, encoding="utf-8", errors="replace") as f:
                return f.read()
        except OSError:
            return ""

    # Fallback ký debug trong mọi build.gradle.kts (gốc + module).
    for duong in sorted(glob.glob(os.path.join(goc, "**", "build.gradle.kts"), recursive=True)):
        if 'findByName("vgs") ?:' in doc(duong) or "getByName(\"debug\")" in doc(duong):
            loi_ds.append(f"fallback ký debug còn ở {os.path.relpath(duong, goc)}")
    workflows = sorted(glob.glob(os.path.join(goc, ".github", "workflows", "*.yml")))
    mau_tu_dong = re.compile(r"tu_dong|phat-hanh-tu-dong")
    for duong in workflows:
        noi = doc(duong)
        ten = os.path.relpath(duong, goc)
        # Khối run: (kể cả run: |/> nhiều dòng): mọi nội suy secrets. trong khối đều bị chặn,
        # secret chỉ được vào qua env:. Khối kết thúc ở dòng không trống thụt lề <= khoá run:.
        thut_run = None
        for dong in noi.splitlines():
            if "uses:" in dong:
                m = re.search(r"uses:\s*(\S+)", dong)
                ref = m.group(1) if m else ""
                if not re.search(r"@[0-9a-f]{40}$", ref):
                    loi_ds.append(f"uses: chưa pin SHA 40 ký tự ở {ten}: {ref}")
            m_run = re.match(r"(\s*(?:-\s+)?)run:\s*(.*)$", dong)
            if thut_run is not None and dong.strip() and len(dong) - len(dong.lstrip()) <= thut_run:
                thut_run = None
            if m_run:
                thut_run = len(m_run.group(1))
                if "secrets." in m_run.group(2):
                    loi_ds.append(f"nội suy secret trong run: ở {ten}")
            elif thut_run is not None and "secrets." in dong:
                loi_ds.append(f"nội suy secret trong khối run: ở {ten}: {dong.strip()[:60]}")
            if re.search(r"--(ks-pass|key-pass)[\s=]+[\"']?pass:", dong) or \
                    re.search(r"-storepass[\s=]+(?!:env\b|:file\b|:stdin\b)\S", dong):
                loi_ds.append(f"mật khẩu trên dòng lệnh ở {ten}")
            if "secrets.PAT" in dong and "||" in dong:
                loi_ds.append(f"fallback PAT còn ở {ten}")
        if mau_tu_dong.search(noi):
            loi_ds.append(f"cơ chế tự phát hành cũ còn nhắc ở {ten}")
    for duong in [os.path.join(goc, "scripts", "phat_hanh.py"), os.path.join(goc, "README.md")] + \
            sorted(glob.glob(os.path.join(goc, "docs", "**", "*.md"), recursive=True)):
        if os.path.isfile(duong) and mau_tu_dong.search(doc(duong)):
            loi_ds.append(f"cơ chế tự phát hành cũ còn nhắc ở {os.path.relpath(duong, goc)}")
    phat_hanh = doc(os.path.join(goc, "scripts", "phat_hanh.py"))
    for mau in ("chi-du-lieu", "NGOAI_APK", "ngoai_du_lieu"):
        if mau in phat_hanh:
            loi_ds.append(f"classifier chết {mau} còn trong scripts/phat_hanh.py")
    return loi_ds


def main(argv):
    if len(argv) >= 2 and argv[1] == "moi-truong":
        return kiem_moi_truong(os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GITHUB_REF", ""))
    if len(argv) >= 3 and argv[1] == "signer":
        return kiem_signer(open(argv[2], encoding="utf-8", errors="replace").read())
    if len(argv) >= 5 and argv[1] == "cap-nhat":
        return kiem_cap_nhat(argv[2], argv[3], argv[4])
    if len(argv) >= 3 and argv[1] == "manifest":
        ban, ra = None, None
        i = 3
        while i < len(argv):
            if argv[i] == "--ban" and i + 1 < len(argv):
                ban = argv[i + 1]; i += 2
            elif argv[i] == "--ra" and i + 1 < len(argv):
                ra = argv[i + 1]; i += 2
            else:
                return loi(f"tham số manifest không rõ: {argv[i]}")
        manifest, loi_ds = tao_manifest(argv[2], ban=ban)
        if loi_ds:
            for l in loi_ds:
                print(f"::error::{l}", file=sys.stderr)
            return 1
        chu = json.dumps(manifest, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
        if ra:
            with open(ra, "w", encoding="utf-8", newline="\n") as f:
                f.write(chu)
        print(sha256_byte(chu.encode("utf-8")))
        return 0
    if len(argv) >= 2 and argv[1] == "asset-repo":
        loi_ds = kiem_asset_repo()
        for l in loi_ds:
            print(f"::error::{l}", file=sys.stderr)
        if not loi_ds:
            print("asset repo khớp bảng đóng băng khoá cũ + SHA scrcpy")
        return 1 if loi_ds else 0
    if len(argv) >= 5 and argv[1] == "draft":
        return kiem_draft(argv[2], argv[3], argv[4])
    if len(argv) >= 2 and argv[1] == "khoa-ky":
        return kiem_khoa_ky()
    if len(argv) >= 2 and argv[1] == "tinh":
        loi_ds = kiem_tinh()
        for l in loi_ds:
            print(f"::error::{l}", file=sys.stderr)
        if not loi_ds:
            print("cổng tĩnh đạt: fallback debug/uses chưa pin/tự phát hành cũ/secret trong run/mật khẩu dòng lệnh = 0")
        return 1 if loi_ds else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
