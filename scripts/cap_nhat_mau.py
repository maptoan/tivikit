#!/usr/bin/env python3
"""Cập nhật mẫu tivi từ CleanYourTV — workflow .github/workflows/cap-nhat-mau.yml gọi hằng tuần.

  python3 scripts/cap_nhat_mau.py <thư mục CleanYourTV> <commit upstream 40 hex>

Bot clone upstream HEAD, truyền commit chính xác (rev-parse HEAD) vào đây. Dữ liệu đổi thì script
ghi du-lieu.json mới + file ghim scripts/upstream-cleanyourtv-commit.txt (cùng một PR ghim+dữ liệu,
không commit thẳng main, không dispatch phát hành), sửa số mẫu, viết dist/mau-commit.txt +
dist/mau-pr.md (thân PR: tóm tắt thêm/bỏ/đổi, commit upstream, kết quả invariant/test) rồi in
doi=1/so_mau=/chan=/upstream= dạng GITHUB_OUTPUT. Không đổi: in doi=0, không ghi gì.
Nâng ghim thủ công ngoài bot: fetch đúng SHA ghim (git fetch origin <sha>), checkout SHA đó,
kiểm rev-parse HEAD khớp ghim rồi mới chạy script; lệch là dừng.

Invariant (kiem_bat_bien) chạy trước khi ghi/tạo PR: khoá cấp cao/trường từng mẫu đúng tập đã biết,
id duy nhất, số mẫu khớp SO_MAU sẽ ghi, tên gói khớp PKG_RE, phím remote thuộc miền PHIM, bảng goi
nhất quán (đếm c/giu), trần ~2× hiện tại (549 mẫu, 3,4MB): tối đa 1100 mẫu, du-lieu.json 7MB,
ten 400/id 80/header 70000 ký tự. Tên/id chảy vào commit/PR được làm sạch ký tự điều khiển/markdown.
"chan" khác rỗng (bỏ quá 5 mẫu một lần) vẫn mở PR để xem nhưng workflow báo lỗi, không tự merge.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DU_LIEU = os.path.join(GOC, "app", "src", "main", "assets", "du-lieu.json")
FILE_GHIM = os.path.join(GOC, "scripts", "upstream-cleanyourtv-commit.txt")
RA = os.path.join(GOC, "dist")
# Một lần cập nhật bỏ quá chừng này mẫu thì gắn cờ chan (PR để xem, workflow đỏ).
BO_TOI_DA = 5
# Trần invariant (~2× hiện tại 549 mẫu / 3.401.809 byte, đo 25/12/2026; ghi căn cứ trong PR).
SO_MAU_TOI_DA = 1100
CO_DU_LIEU_TOI_DA = 7_000_000
TEN_TOI_DA = 400
ID_TOI_DA = 80
HEADER_TOI_DA = 70_000
GOI_MOI_MAU_TOI_DA = 250
# Cùng miền với scripts/lam-du-lieu.py (PKG_RE/PHIM ở đó là nguồn sinh dữ liệu).
PKG_RE = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+$')
PHIM = ('app_keys', 'settings_key_keycodes', 'settings_key_scancodes', 'key_filter', 'handle_view_inputs')
ID_RE = re.compile(r'^[A-Za-z0-9._-]+$')
# (file, mẫu regex có một nhóm là số mẫu)
SO_MAU_O = [
    (os.path.join(GOC, "app", "src", "main", "java", "vn", "tivikit", "dulieu", "DuLieu.kt"), r"(const val SO_MAU = )(\d+)"),
    (os.path.join(GOC, "app", "src", "main", "assets", "giay-phep.txt"), r"(CleanYourTV — danh sách )(\d+)( mẫu tivi)"),
    (os.path.join(GOC, "README.md"), r"(So với )(\d+)( danh sách đã thử)"),
    (os.path.join(GOC, "README.md"), r"(Matches )(\d+)( tested lists)"),
]


def bao(*ts):
    print(*ts, file=sys.stderr)


def lam_sach_chu(chu):
    """Làm sạch chữ upstream trước khi vào commit message/PR body: bỏ ký tự điều khiển và
    ký tự markdown có thể chèn liên kết/định dạng, gộp khoảng trắng, cắt 120 ký tự."""
    chu = re.sub(r"[\x00-\x1f\x7f]", " ", str(chu))
    chu = re.sub(r"[`*_[\]()#<>|\\]", "", chu)
    chu = re.sub(r"\s+", " ", chu).strip()
    return chu[:120]


def ten_ngan(m):
    """Tên máy gọn từ dòng đầu header: phần trước " (" hoặc dấu phẩy, tối đa 40 ký tự, đã làm sạch."""
    t = re.split(r" \(|, ", m["ten"], maxsplit=1)[0].strip()
    t = t if len(t) <= 40 else t[:39].rstrip() + "…"
    return lam_sach_chu(t)


def kiem_bat_bien(d, co_byte=None):
    """Invariant dữ liệu mẫu. Trả danh sách lỗi (rỗng = đạt); không sửa dữ liệu."""
    loi_ds = []
    if not isinstance(d, dict) or set(d) != {"mau", "goi"}:
        return [f"khoá cấp cao phải đúng {{mau, goi}}, thấy {sorted(d) if isinstance(d, dict) else type(d).__name__}"]
    mau, goi = d["mau"], d["goi"]
    if co_byte is not None and co_byte > CO_DU_LIEU_TOI_DA:
        loi_ds.append(f"du-lieu.json {co_byte} byte vượt trần {CO_DU_LIEU_TOI_DA}")
    if not isinstance(mau, list) or not (0 < len(mau) <= SO_MAU_TOI_DA):
        loi_ds.append(f"số mẫu {len(mau) if isinstance(mau, list) else '?'} ngoài khoảng 1..{SO_MAU_TOI_DA}")
        mau = mau if isinstance(mau, list) else []
    if not isinstance(goi, dict):
        return loi_ds + ["bảng goi không phải object"]
    ids = set()
    dem_goi = {}
    for m in mau:
        if not isinstance(m, dict) or not {"id", "ten", "header", "goi"} <= set(m) <= {"id", "ten", "header", "goi", "phim"}:
            loi_ds.append(f"mẫu trường lạ/thiếu: {sorted(m) if isinstance(m, dict) else type(m).__name__}")
            continue
        i = m["id"]
        if not isinstance(i, str) or not ID_RE.match(i) or len(i) > ID_TOI_DA:
            loi_ds.append(f"id mẫu không hợp lệ: {i!r}")
        elif i in ids:
            loi_ds.append(f"trùng id mẫu: {i}")
        ids.add(i)
        if not isinstance(m["ten"], str) or not (0 < len(m["ten"]) <= TEN_TOI_DA) \
                or re.search(r"[\x00-\x1f\x7f]", m["ten"]):
            loi_ds.append(f"{i}: ten rỗng/quá dài/có ký tự điều khiển")
        if not isinstance(m["header"], str) or len(m["header"]) > HEADER_TOI_DA \
                or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", m["header"]):
            loi_ds.append(f"{i}: header quá dài/có ký tự điều khiển")
        if not isinstance(m["goi"], list) or len(m["goi"]) > GOI_MOI_MAU_TOI_DA:
            loi_ds.append(f"{i}: danh sách gói không hợp lệ/quá dài")
            continue
        thay = set()
        for e in m["goi"]:
            if not isinstance(e, dict) or set(e) != {"p", "g", "n"}:
                loi_ds.append(f"{i}: mục gói trường lạ/thiếu {sorted(e) if isinstance(e, dict) else ''}")
                continue
            if not isinstance(e["p"], str) or not PKG_RE.match(e["p"]):
                loi_ds.append(f"{i}: tên gói sai regex: {e['p']!r}")
                continue
            if e["p"] in thay:
                loi_ds.append(f"{i}: gói lặp trong mẫu: {e['p']}")
            thay.add(e["p"])
            dem_goi[e["p"]] = dem_goi.get(e["p"], 0) + 1
            if not isinstance(e["g"], str) or len(e["g"]) > 400 or not isinstance(e["n"], str) or len(e["n"]) > 1000:
                loi_ds.append(f"{i}: nhóm/ghi chú gói quá dài")
        phim = m.get("phim", {})
        if not isinstance(phim, dict) or not set(phim) <= set(PHIM):
            loi_ds.append(f"{i}: phím remote lạ {sorted(phim) if isinstance(phim, dict) else phim}")
        else:
            for k, v in phim.items():
                if isinstance(v, bool):
                    continue
                if not isinstance(v, list) or len(v) > 100 or \
                        any(isinstance(x, bool) or not isinstance(x, (str, int))
                            or (isinstance(x, str) and len(x) > 200) for x in v):
                    loi_ds.append(f"{i}: giá trị phím {k} không hợp lệ")
    for p, v in goi.items():
        if not PKG_RE.match(p):
            loi_ds.append(f"bảng goi: tên gói sai regex {p!r}")
            continue
        if not isinstance(v, dict) or not {"c"} <= set(v) <= {"c", "giu"}:
            loi_ds.append(f"bảng goi {p}: trường lạ/thiếu")
            continue
        if isinstance(v["c"], bool) or v["c"] != dem_goi.get(p, 0):
            loi_ds.append(f"bảng goi {p}: c={v['c']} != đếm thật {dem_goi.get(p, 0)}")
        if "giu" in v and not (isinstance(v["giu"], int) and not isinstance(v["giu"], bool)
                               and 0 <= v["giu"] <= len(mau)):
            loi_ds.append(f"bảng goi {p}: giu không hợp lệ")
    for p in dem_goi:
        if p not in goi:
            loi_ds.append(f"gói {p} có trong mẫu nhưng thiếu ở bảng goi")
    return loi_ds


def sua_so_mau(n):
    for duong_dan, mau in SO_MAU_O:
        with open(duong_dan, encoding="utf-8") as f:
            chu = f.read()
        moi, so_cho = re.subn(mau, lambda m: m.group(1) + str(n) + (m.group(3) if m.lastindex >= 3 else ""), chu)
        if so_cho != 1:
            sys.exit(f"{os.path.relpath(duong_dan, GOC)}: tìm thấy {so_cho} chỗ ghi số mẫu (cần đúng 1) — sửa tay rồi chạy lại")
        with open(duong_dan, "w", encoding="utf-8", newline="\n") as f:
            f.write(moi)
    # Số mẫu khớp SO_MAU vừa ghi (đọc lại DuLieu.kt).
    with open(SO_MAU_O[0][0], encoding="utf-8") as f:
        m = re.search(SO_MAU_O[0][1], f.read())
    if not m or int(m.group(2)) != n:
        sys.exit(f"SO_MAU ghi không khớp số mẫu {n}")


def main(nguon, commit_upstream):
    if not re.fullmatch(r"[0-9a-f]{40}", commit_upstream or ""):
        sys.exit(f"commit upstream phải 40 hex (rev-parse HEAD): {commit_upstream!r}")
    thuc = subprocess.run(["git", "-C", nguon, "rev-parse", "HEAD"],
                          capture_output=True, text=True).stdout.strip()
    if thuc != commit_upstream:
        sys.exit(f"upstream HEAD {thuc} lệch commit đã ghi {commit_upstream}; dừng")
    with tempfile.TemporaryDirectory() as tam:
        ra_tam = os.path.join(tam, "du-lieu.json")
        # -X utf8: in tiếng Việt được cả trên console Windows (-I bỏ qua biến PYTHONIOENCODING).
        subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(GOC, "scripts", "lam-du-lieu.py"), nguon, ra_tam],
                       check=True, stdout=sys.stderr)
        with open(ra_tam, encoding="utf-8") as f:
            moi = json.load(f)
        with open(DU_LIEU, encoding="utf-8") as f:
            cu = json.load(f)
        with open(ra_tam, "rb") as f:
            du_lieu_moi = f.read()
    loi_ds = kiem_bat_bien(moi, len(du_lieu_moi))
    if loi_ds:
        for l in loi_ds[:20]:
            bao("invariant:", l)
        sys.exit(f"invariant dữ liệu mẫu không đạt ({len(loi_ds)} lỗi); không ghi, không tạo PR")
    if moi == cu:
        ghim_cu = open(FILE_GHIM, encoding="utf-8").read().strip() if os.path.isfile(FILE_GHIM) else "(chưa có)"
        bao(f"Danh sách tivi không đổi. doi=0; upstream HEAD {commit_upstream}; ghim trong repo {ghim_cu}.")
        print("doi=0")
        print(f"upstream={commit_upstream}")
        return
    with open(DU_LIEU, "wb") as f:
        f.write(du_lieu_moi)
    with open(FILE_GHIM, "w", encoding="utf-8", newline="\n") as f:
        f.write(commit_upstream + "\n")

    def theo_id(d, ten):
        ket = {}
        for m in d["mau"]:
            if m["id"] in ket:
                sys.exit(f"trùng id mẫu trong dữ liệu {ten}: {m['id']}")
            ket[m["id"]] = m
        return ket

    im, ic = theo_id(moi, "mới"), theo_id(cu, "cũ")
    them = sorted(set(im) - set(ic))
    bo = sorted(set(ic) - set(im))
    doi = sorted(i for i in set(im) & set(ic) if im[i] != ic[i])
    n = len(im)
    sua_so_mau(n)

    phan = [f"+{len(them)} mới"] if them else []
    phan_en = [f"+{len(them)} new"] if them else []
    if doi:
        phan.append(f"{len(doi)} cập nhật")
        phan_en.append(f"{len(doi)} updated")
    if bo:
        phan.append(f"−{len(bo)} bỏ")
        phan_en.append(f"−{len(bo)} removed")
    if not phan:
        phan.append("đổi bảng gói")
        phan_en.append("package table changes")
    chan = f"bỏ {len(bo)} mẫu một lần (quá {BO_TOI_DA})" if len(bo) > BO_TOI_DA else ""
    tieu_de = f"Mẫu tivi: {n} mẫu từ CleanYourTV ({', '.join(phan)})"
    than = [f"Dữ liệu dựng từ CleanYourTV {commit_upstream} (github.com/Gathin23/cleanyourtv) bằng scripts/lam-du-lieu.py.",
            f"Ghim upstream: scripts/upstream-cleanyourtv-commit.txt = {commit_upstream} (cùng PR với dữ liệu).",
            "Invariant dữ liệu mẫu: đạt (id duy nhất, trường đúng tập, gói/phím hợp lệ, bảng goi nhất quán, "
            f"trần {SO_MAU_TOI_DA} mẫu/{CO_DU_LIEU_TOI_DA} byte ~2× hiện tại)."]
    if chan:
        than += ["", f"CẢNH BÁO chan: {chan} — xem kỹ trước khi merge."]
    if them:
        than += ["", "Mẫu mới: " + "; ".join(ten_ngan(im[i]) for i in them) + "."]
    if bo:
        than += ["", "Bỏ (CleanYourTV đã gỡ): " + "; ".join(lam_sach_chu(i) for i in bo) + "."]
    if doi:
        than += ["", f"Cập nhật {len(doi)} mẫu: " + ", ".join(lam_sach_chu(i) for i in doi) + "."]
    # Dòng tiếng Anh cho nhật ký phát hành (scripts/phat_hanh.py đọc "EN: …").
    than += ["", f"EN: TV lists: {n} models from CleanYourTV ({', '.join(phan_en)})"]

    ghi_chu = f"Danh sách tivi cập nhật từ CleanYourTV, nay {n} mẫu"
    ghi_chu_en = f"TV lists updated from CleanYourTV, now {n} models"
    if them:
        vai = [ten_ngan(im[i]) for i in them[:6]]
        ghi_chu += f": thêm {len(them)} mẫu ({', '.join(vai)}{', …' if len(them) > 6 else ''})"
        ghi_chu_en += f": {len(them)} new ({', '.join(vai)}{', …' if len(them) > 6 else ''})"
    if doi:
        ghi_chu += f"{',' if them else ':'} cập nhật {len(doi)} mẫu"
        ghi_chu_en += f"{',' if them else ':'} {len(doi)} updated"
    ghi_chu += "."
    ghi_chu_en += "."

    os.makedirs(RA, exist_ok=True)
    with open(os.path.join(RA, "mau-commit.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(tieu_de + "\n\n" + "\n".join(than) + "\n")
    with open(os.path.join(RA, "mau-pr.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(than) + "\n\n"
                "Bot không tự merge, không dispatch phát hành. Chủ kho xem PR, merge rồi dispatch "
                "Phát hành tay (chờ duyệt environment phat-hanh). Ghi chú phát hành gợi ý:\n"
                f"- VI: {ghi_chu}\n- EN: {ghi_chu_en}\n")
    with open(os.path.join(RA, "mau-ghi-chu.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(ghi_chu + "\n")
    with open(os.path.join(RA, "mau-ghi-chu-en.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(ghi_chu_en + "\n")
    bao(tieu_de)
    print("doi=1")
    print(f"so_mau={n}")
    print(f"chan={chan}")
    print(f"upstream={commit_upstream}")


if __name__ == "__main__":
    for luong in (sys.stdout, sys.stderr):
        if hasattr(luong, "reconfigure"):
            luong.reconfigure(encoding="utf-8")
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
