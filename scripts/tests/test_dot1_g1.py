"""Test tầng A Đợt 1 khép G1: manifest/invariant/0A-04 sai host/bảng kỳ vọng độc lập/draft/cổng tĩnh.
Fixture apksigner/aapt2 giả + zip giả, không khoá thật, không mạng."""
import contextlib
import copy
import hashlib
import io
import importlib.util
import json
import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import bang_chung_github as bc
import cap_nhat_mau as cm
import phat_hanh as ph
import xac_minh_phat_hanh as x

GOC = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CS = x.doc_chinh_sach()
PIN = CS["signer_sha256"]

# Bảng kỳ vọng ĐỘC LẬP (ghi tay trong test, tách khỏi danh sách chạy trong policy):
# sót/tráo file trong policy vẫn bị test này bắt.
BANG_KY_VONG = [
    ("cast.apk", "vn.tivikit.cast", 6), ("go.apk", "vn.tivikit.go", 2),
    ("hengio.apk", "vn.tivikit.hengio", 8), ("iptv.apk", "vn.tivikit.iptv", 2),
    ("kenh.apk", "vn.tivikit.kenh", 7), ("kenh2.apk", "vn.tivikit.kenh2", 7),
    ("kenh3.apk", "vn.tivikit.kenh3", 7), ("kenh4.apk", "vn.tivikit.kenh4", 7),
    ("kenh5.apk", "vn.tivikit.kenh5", 7), ("kenh6.apk", "vn.tivikit.kenh6", 7),
    ("khoa.apk", "vn.tivikit.khoa", 10), ("mapvoice.apk", "vn.tivikit.mapvoice", 6),
    ("teleremote.apk", "vn.tivikit.teleremote", 5),
    ("tivikit-launcher.apk", "vn.tivikit.launcher", 9),
    ("tvhome.apk", "com.gathin.tvhome", 9), ("tvhome-xiaomi.apk", "com.ts.launcher", 9),
]


def cs_fixture():
    """Policy fixture: neo Home = SHA nội dung giả, scrcpy = SHA nội dung giả."""
    cs = copy.deepcopy(CS)
    cs["neo_home"] = {"tvhome.apk": hashlib.sha256(b"noi-dung-tvhome.apk").hexdigest(),
                      "tvhome-xiaomi.apk": hashlib.sha256(b"noi-dung-tvhome-xiaomi.apk").hexdigest()}
    cs["scrcpy"] = {"ten": "scrcpy-server.jar",
                    "sha256": hashlib.sha256(b"noi-dung-scrcpy-server.jar").hexdigest()}
    return cs


def lam_apk_ngoai(thu_muc, bo=(), them=None, doi_noi_dung=None):
    duong = os.path.join(thu_muc, "MTVkit-9.9.9.apk")
    ten_ds = [t for t, _, _ in BANG_KY_VONG] + ["tren-tv.jar", "scrcpy-server.jar"]
    with zipfile.ZipFile(duong, "w") as z:
        for ten in ten_ds:
            if ten in bo:
                continue
            noi = (doi_noi_dung or {}).get(ten, f"noi-dung-{ten}".encode())
            z.writestr("assets/" + ten, noi)
        for ten, noi in (them or {}).items():
            z.writestr("assets/" + ten, noi)
    return duong


def chay_ky_gia(pin=PIN, sai_o=None):
    def chay(duong):
        ten = os.path.basename(duong)
        fp = "a" * 64 if ten == sai_o else pin
        return f"Signer #1 certificate SHA-256 digest: {fp}\n"
    return chay


def chay_badging_gia(doi=None):
    bang = {t: (p, v) for t, p, v in BANG_KY_VONG}
    bang["tren-tv.jar"] = ("vn.tivikit.trentv", 1)
    bang["MTVkit-9.9.9.apk"] = ("vn.tivikit", 90909)
    bang.update(doi or {})

    def chay(duong):
        ten = os.path.basename(duong)
        p, v = bang[ten]
        return f"package: name='{p}' versionCode='{v}' versionName='x'\n"
    return chay


class TestBangKyVongDocLap(unittest.TestCase):
    def test_policy_khop_bang_doc_lap(self):
        thuc = [(m["ten"], m["package"], m["versionCode"]) for m in CS["apk_dong_bang"]]
        self.assertEqual(BANG_KY_VONG, thuc)
        self.assertEqual(("tren-tv.jar", "vn.tivikit.trentv", 1),
                         (CS["tren_tv"]["ten"], CS["tren_tv"]["package"], CS["tren_tv"]["versionCode"]))
        self.assertEqual(16, len(thuc))  # + app chính = 17 APK trong manifest


class TestManifest(unittest.TestCase):
    def _chay(self, **kw):
        with tempfile.TemporaryDirectory() as d:
            apk = lam_apk_ngoai(d, bo=kw.get("bo", ()), them=kw.get("them"),
                                doi_noi_dung=kw.get("doi_noi_dung"))
            return x.tao_manifest(apk, ban="9.9.9", cs=cs_fixture(),
                                  chay_ky=chay_ky_gia(sai_o=kw.get("sai_ky_o")),
                                  chay_badging=chay_badging_gia(kw.get("doi_badging")))

    def test_du_17_apk_tren_tv_scrcpy_dat(self):
        manifest, loi_ds = self._chay()
        self.assertEqual([], loi_ds)
        self.assertEqual(16, len(manifest["apk_phu"]))
        self.assertEqual(PIN, manifest["app_chinh"]["fingerprint"])
        self.assertEqual(PIN, manifest["tren_tv"]["fingerprint"])

    def test_thieu_mot_apk_phu_bi_chan_neu_ten(self):
        _, loi_ds = self._chay(bo=("cast.apk",))
        self.assertTrue(any("cast.apk" in l for l in loi_ds), loi_ds)

    def test_sai_signer_mot_apk_phu_bi_chan_neu_ten(self):
        _, loi_ds = self._chay(sai_ky_o="khoa.apk")
        self.assertTrue(any("khoa.apk" in l and "pin" in l for l in loi_ds), loi_ds)

    def test_trao_package_kenh2_kenh3_bi_bat(self):
        _, loi_ds = self._chay(doi_badging={"kenh2.apk": ("vn.tivikit.kenh3", 7),
                                            "kenh3.apk": ("vn.tivikit.kenh2", 7)})
        self.assertTrue(any("kenh2.apk" in l for l in loi_ds), loi_ds)

    def test_trao_home_bi_bat_package_va_neo(self):
        _, loi_ds = self._chay(doi_noi_dung={"tvhome.apk": b"noi-dung-tvhome-xiaomi.apk"})
        self.assertTrue(any("tvhome.apk" in l and "neo" in l for l in loi_ds), loi_ds)

    def test_lech_version_code_bi_chan(self):
        _, loi_ds = self._chay(doi_badging={"hengio.apk": ("vn.tivikit.hengio", 9)})
        self.assertTrue(any("hengio.apk" in l and "versionCode" in l for l in loi_ds), loi_ds)

    def test_scrcpy_lech_sha_bi_chan(self):
        _, loi_ds = self._chay(doi_noi_dung={"scrcpy-server.jar": b"khac"})
        self.assertTrue(any("scrcpy" in l for l in loi_ds), loi_ds)

    def test_asset_la_bi_chan(self):
        _, loi_ds = self._chay(them={"la.apk": b"x"})
        self.assertTrue(any("la.apk" in l for l in loi_ds), loi_ds)

    def test_asset_long_thu_muc_bi_chan(self):
        _, loi_ds = self._chay(them={"sub/la.apk": b"x"})
        self.assertTrue(any("lồng" in l and "sub/la.apk" in l for l in loi_ds), loi_ds)

    def test_asset_trung_entry_bi_chan(self):
        import warnings
        with tempfile.TemporaryDirectory() as d:
            apk = lam_apk_ngoai(d)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                with zipfile.ZipFile(apk, "a") as z:
                    z.writestr("assets/cast.apk", b"ban-trung-khac")
            _, loi_ds = x.tao_manifest(apk, ban="9.9.9", cs=cs_fixture(),
                                       chay_ky=chay_ky_gia(), chay_badging=chay_badging_gia())
            self.assertTrue(any("trùng" in l and "cast.apk" in l for l in loi_ds), loi_ds)


class Test0A04UrlOta(unittest.TestCase):
    def _fixture(self, url):
        data = b"APK-GIA"
        app = {"versionCode": 12701, "versionName": "1.27.1", "apk": url,
               "sha256": hashlib.sha256(data).hexdigest(), "co": len(data)}
        d = tempfile.mkdtemp()
        pj, pa = os.path.join(d, "cap-nhat.json"), os.path.join(d, "MTVkit-1.27.1.apk")
        json.dump({"app": app}, open(pj, "w"))
        open(pa, "wb").write(data)
        return pj, pa

    def test_dung_host_repo_tag(self):
        pj, pa = self._fixture("https://github.com/maptoan/tivikit/releases/download/v1.27.1/MTVkit-1.27.1.apk")
        self.assertEqual(0, x.kiem_cap_nhat(pj, "1.27.1", pa))

    def test_sai_host(self):
        pj, pa = self._fixture("https://evil.example/maptoan/tivikit/releases/download/v1.27.1/MTVkit-1.27.1.apk")
        self.assertEqual(1, x.kiem_cap_nhat(pj, "1.27.1", pa))

    def test_sai_repo(self):
        pj, pa = self._fixture("https://github.com/fork/tivikit/releases/download/v1.27.1/MTVkit-1.27.1.apk")
        self.assertEqual(1, x.kiem_cap_nhat(pj, "1.27.1", pa))

    def test_sai_tag(self):
        pj, pa = self._fixture("https://github.com/maptoan/tivikit/releases/download/v9.9.9/MTVkit-1.27.1.apk")
        self.assertEqual(1, x.kiem_cap_nhat(pj, "1.27.1", pa))

    def test_tien_to_gia_dang_endswith(self):
        pj, pa = self._fixture("https://github.com.evil.example/maptoan/tivikit/releases/download/v1.27.1/MTVkit-1.27.1.apk")
        self.assertEqual(1, x.kiem_cap_nhat(pj, "1.27.1", pa))


class TestDraftDigest(unittest.TestCase):
    def _fixture(self, sua_digest=False, bo_asset=False):
        d = tempfile.mkdtemp()
        assets = []
        for mau in CS["assets_release"]:
            ten = mau.format(ban="1.27.4")
            data = f"noi-dung-{ten}".encode()
            open(os.path.join(d, ten), "wb").write(data)
            digest = "sha256:" + ("0" * 64 if sua_digest else hashlib.sha256(data).hexdigest())
            assets.append({"name": ten, "digest": digest})
        if bo_asset:
            assets = assets[:2]
        pj = os.path.join(d, "assets.json")
        json.dump({"assets": assets}, open(pj, "w"))
        return pj, d

    def test_dung_ten_digest(self):
        pj, d = self._fixture()
        self.assertEqual(0, x.kiem_draft(pj, "1.27.4", d))

    def test_sai_digest(self):
        pj, d = self._fixture(sua_digest=True)
        self.assertEqual(1, x.kiem_draft(pj, "1.27.4", d))

    def test_thieu_asset(self):
        pj, d = self._fixture(bo_asset=True)
        self.assertEqual(1, x.kiem_draft(pj, "1.27.4", d))

    def test_trung_ten_asset(self):
        pj, d = self._fixture()
        du_lieu = json.load(open(pj))
        du_lieu["assets"].append(dict(du_lieu["assets"][0]))
        json.dump(du_lieu, open(pj, "w"))
        self.assertEqual(1, x.kiem_draft(pj, "1.27.4", d))


def du_lieu_fixture():
    mau = [{"id": "mau-1", "ten": "TV Mau 1", "header": "TV Mau 1",
            "goi": [{"p": "com.example.a", "g": "", "n": ""}],
            "phim": {"app_keys": ["190:com.example.a"], "key_filter": False}}]
    return {"mau": mau, "goi": {"com.example.a": {"c": 1, "giu": 0}}}


class TestInvariantDuLieu(unittest.TestCase):
    def test_fixture_dat_va_549_that_dat(self):
        self.assertEqual([], cm.kiem_bat_bien(du_lieu_fixture(), 100))
        duong = os.path.join(GOC, "app", "src", "main", "assets", "du-lieu.json")
        with open(duong, encoding="utf-8") as f:
            that = json.load(f)
        self.assertEqual(549, len(that["mau"]))
        self.assertEqual([], cm.kiem_bat_bien(that, os.path.getsize(duong)))

    def test_trung_id(self):
        d = du_lieu_fixture()
        d["mau"].append(copy.deepcopy(d["mau"][0]))
        d["goi"]["com.example.a"]["c"] = 2
        self.assertTrue(any("trùng id" in l for l in cm.kiem_bat_bien(d)))

    def test_thieu_truong_va_truong_la(self):
        d = du_lieu_fixture(); del d["mau"][0]["header"]
        self.assertTrue(cm.kiem_bat_bien(d))
        d = du_lieu_fixture(); d["mau"][0]["la"] = 1
        self.assertTrue(cm.kiem_bat_bien(d))
        d = du_lieu_fixture(); d["khoa_la"] = {}
        self.assertTrue(cm.kiem_bat_bien(d))

    def test_goi_sai_regex_va_phim_la(self):
        d = du_lieu_fixture(); d["mau"][0]["goi"][0]["p"] = "khong-phai-goi!!"
        self.assertTrue(any("regex" in l for l in cm.kiem_bat_bien(d)))
        d = du_lieu_fixture(); d["mau"][0]["phim"] = {"phim_la": True}
        self.assertTrue(any("phím" in l for l in cm.kiem_bat_bien(d)))

    def test_bang_goi_lech_dem(self):
        d = du_lieu_fixture(); d["goi"]["com.example.a"]["c"] = 5
        self.assertTrue(any("c=5" in l for l in cm.kiem_bat_bien(d)))

    def test_tran_so_mau_va_co(self):
        d = du_lieu_fixture()
        self.assertTrue(cm.kiem_bat_bien(d, cm.CO_DU_LIEU_TOI_DA + 1))

    def test_bool_khong_thay_so(self):
        d = du_lieu_fixture(); d["goi"]["com.example.a"]["c"] = True
        self.assertTrue(cm.kiem_bat_bien(d))
        d = du_lieu_fixture(); d["goi"]["com.example.a"]["giu"] = True
        self.assertTrue(any("giu" in l for l in cm.kiem_bat_bien(d)))
        d = du_lieu_fixture(); d["mau"][0]["phim"]["app_keys"] = [True]
        self.assertTrue(any("phím" in l for l in cm.kiem_bat_bien(d)))

    def test_lam_sach_chu(self):
        self.assertEqual("TV Mau lienket code", cm.lam_sach_chu("TV\x00 Mau [lien](ket) `code`"))
        self.assertNotIn("\n", cm.lam_sach_chu("a\nb"))


class TestCongTinh(unittest.TestCase):
    def test_repo_hien_tai_dat(self):
        self.assertEqual([], x.kiem_tinh(GOC))

    def test_fallback_debug_bi_bat(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "cast"))
            open(os.path.join(d, "cast", "build.gradle.kts"), "w").write(
                'signingConfig = signingConfigs.findByName("vgs") ?: signingConfigs.getByName("debug")\n')
            self.assertTrue(any("fallback" in l for l in x.kiem_tinh(d)))

    def _workflow_fixture(self, noi_dung):
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, ".github", "workflows"))
        open(os.path.join(d, ".github", "workflows", "fixture.yml"), "w",
             encoding="utf-8").write(noi_dung)
        return d

    def test_secret_trong_khoi_run_nhieu_dong_bi_bat(self):
        d = self._workflow_fixture(
            "jobs:\n  a:\n    steps:\n      - run: |\n          echo ${{ secrets.FOO }}\n")
        self.assertTrue(any("secret" in l for l in x.kiem_tinh(d)), x.kiem_tinh(d))

    def test_mat_khau_dang_bang_bi_bat(self):
        d = self._workflow_fixture(
            "jobs:\n  a:\n    steps:\n      - run: apksigner sign --ks-pass=pass:matkhau app.apk\n")
        self.assertTrue(any("mật khẩu" in l for l in x.kiem_tinh(d)), x.kiem_tinh(d))

    def test_secret_qua_env_va_ks_pass_env_dat(self):
        d = self._workflow_fixture(
            "jobs:\n  a:\n    steps:\n"
            "      - env:\n          MAT_KHAU: ${{ secrets.MAT_KHAU_KHO }}\n"
            "        run: |\n"
            "          apksigner sign --ks-pass env:MAT_KHAU --key-pass=env:MAT_KHAU app.apk\n")
        self.assertEqual([], x.kiem_tinh(d))


class TestPhatHanhNotes(unittest.TestCase):
    def test_fingerprint_thuc_va_manifest_sha(self):
        with tempfile.TemporaryDirectory() as d:
            apk = os.path.join(d, "app.apk")
            open(apk, "wb").write(b"APK-GIA")
            ra_cu, nhat_ky_cu = ph.RA, ph.nhat_ky
            ph.RA, ph.nhat_ky = d, lambda: ([], [])
            try:
                ph.dong_goi("9.9.9", apk, fingerprint=PIN)
                ph.them_manifest("c" * 64)
                ph.them_manifest("c" * 64)  # idempotent
            finally:
                ph.RA, ph.nhat_ky = ra_cu, nhat_ky_cu
            chu = open(os.path.join(d, "nhat-ky.md"), encoding="utf-8").read()
            self.assertIn("`" + PIN + "`", chu)
            self.assertEqual(1, chu.count("Manifest 17 APK"))
            self.assertIn("`" + "c" * 64 + "`", chu)

    def test_fingerprint_lech_pin_dung_truoc_ghi(self):
        with tempfile.TemporaryDirectory() as d:
            apk = os.path.join(d, "app.apk")
            open(apk, "wb").write(b"APK-GIA")
            ra_cu, nhat_ky_cu = ph.RA, ph.nhat_ky
            ph.RA, ph.nhat_ky = d, lambda: ([], [])
            try:
                with self.assertRaises(SystemExit):
                    ph.dong_goi("9.9.9", apk, fingerprint="b" * 64)
            finally:
                ph.RA, ph.nhat_ky = ra_cu, nhat_ky_cu
            self.assertFalse(os.path.exists(os.path.join(d, "nhat-ky.md")))

    def test_thieu_fingerprint_dung(self):
        with tempfile.TemporaryDirectory() as d:
            apk = os.path.join(d, "app.apk")
            open(apk, "wb").write(b"APK-GIA")
            cu = os.environ.pop("FINGERPRINT_KY", None)
            try:
                with self.assertRaises(SystemExit):
                    ph.dong_goi("9.9.9", apk)
            finally:
                if cu is not None:
                    os.environ["FINGERPRINT_KY"] = cu


class TestKhoaKyVaBangChung(unittest.TestCase):
    def test_trich_fingerprint_keytool(self):
        out = "Certificate fingerprints:\n\t SHA256: " + ":".join(["AB"] * 32) + "\n"
        self.assertEqual("ab" * 32, x.trich_fingerprint_keytool(out))
        self.assertIsNone(x.trich_fingerprint_keytool("khong co"))

    def test_bang_chung_chi_ten_secret(self):
        def gh_gia(duong):
            if duong.endswith("/actions/workflows"):
                return {"workflows": [{"name": "Cập nhật mẫu tivi", "path": ".github/workflows/cap-nhat-mau.yml",
                                        "state": "disabled_manually"}]}, None
            if "/environments/" in duong and duong.endswith("/secrets"):
                return {"secrets": [{"name": "KHOA_KY_BASE64", "updated_at": "2026-12-25T00:00:00Z"}]}, None
            if duong.endswith("/actions/secrets"):
                return {"secrets": [{"name": "PAT_WORKFLOW", "updated_at": "2026-12-01T00:00:00Z"}]}, None
            if "/environments/" in duong and duong.endswith("deployment-branch-policies"):
                return {"branch_policies": [{"name": "main"}]}, None
            if "/environments/" in duong:
                return {"protection_rules": [{"type": "required_reviewers", "prevent_self_review": False,
                                               "reviewers": [{"reviewer": {"login": "maptoan"}}]}],
                        "deployment_branch_policy": {"custom_branch_policies": True}}, None
            if duong.endswith("/branches/main/protection"):
                return None, "Branch not protected"
            if "actions/runs" in duong:
                return {"workflow_runs": []}, None
            return {"default_workflow_permissions": "read"}, None
        bang = bc.lay_bang_chung("maptoan/tivikit", "phat-hanh", gh=gh_gia)
        self.assertEqual("disabled_manually", bang["workflows"][0]["trang_thai"])
        self.assertEqual(["maptoan"], bang["environment_chi_tiet"]["reviewers"])
        self.assertEqual("KHOA_KY_BASE64", bang["secret_environment"][0]["ten"])
        self.assertIn("loi", bang["protection_main"])
        self.assertNotIn("value", json.dumps(bang).lower().replace("updated_at", ""))

    def test_script_chuyen_secret_khong_body(self):
        chu = open(os.path.join(GOC, "scripts", "chuyen_secret_phat_hanh.py"), encoding="utf-8").read()
        self.assertNotIn('"--body"', chu)
        self.assertIn('"--env"', chu)
        self.assertIn("dau_vao=gia_tri", chu)


class TestChanDoanManifest(unittest.TestCase):
    """Lỗi verify phải hiện trong log: workflow bắt stdout bằng command
    substitution (SHA_MANIFEST=$(... manifest ...)) nên ::error:: in ra
    stdout bị nuốt vào biến. Lỗi thuộc stderr, stdout chỉ còn SHA."""

    def _chay_main(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            ma = x.main(argv)
        return ma, out.getvalue(), err.getvalue()

    def test_manifest_fail_loi_ra_stderr_stdout_rong(self):
        ma, out, err = self._chay_main(
            ["xac_minh", "manifest", "/khong-ton-tai/MTVkit-9.9.9.apk",
             "--ban", "9.9.9"])
        self.assertEqual(1, ma)
        self.assertEqual("", out)
        self.assertIn("::error::", err)
        self.assertIn("MTVkit-9.9.9.apk", err)

    def test_tham_so_manifest_sai_loi_ra_stderr(self):
        ma, out, err = self._chay_main(
            ["xac_minh", "manifest", "a.apk", "--la"])
        self.assertEqual(1, ma)
        self.assertEqual("", out)
        self.assertIn("::error::", err)


if __name__ == "__main__":
    unittest.main()
