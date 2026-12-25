import hashlib, json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import xac_minh_phat_hanh as x

class TestMoiTruong(unittest.TestCase):
    def test_dung(self): self.assertEqual(0, x.kiem_moi_truong("maptoan/tivikit", "refs/heads/main"))
    def test_sai_repo(self): self.assertEqual(1, x.kiem_moi_truong("fork/tivikit", "refs/heads/main"))
    def test_tag_thay_nhanh(self): self.assertEqual(1, x.kiem_moi_truong("maptoan/tivikit", "refs/tags/v1.2.3"))

class TestSigner(unittest.TestCase):
    def test_dung_mot_pin(self):
        self.assertEqual(0, x.kiem_signer(f"Signer #1 certificate SHA-256 digest: {x.doc_chinh_sach()["signer_sha256"]}"))
    def test_sai_khoa(self):
        self.assertEqual(1, x.kiem_signer("Signer #1 certificate SHA-256 digest: " + "a"*64))
    def test_hai_signer_co_pin(self):
        out = f"Signer #1 certificate SHA-256 digest: {x.doc_chinh_sach()["signer_sha256"]}\nSigner #2 certificate SHA-256 digest: {'b'*64}"
        self.assertEqual(1, x.kiem_signer(out))
    def test_khong_signer(self): self.assertEqual(1, x.kiem_signer(""))

class TestCapNhat(unittest.TestCase):
    def _fixture(self, **sua):
        data = b"APK-GIA"
        app = {"versionCode": 12701, "versionName": "1.27.1",
               "apk": "https://github.com/maptoan/tivikit/releases/download/v1.27.1/MTVkit-1.27.1.apk",
               "sha256": hashlib.sha256(data).hexdigest(), "co": len(data)}
        app.update(sua)
        d = tempfile.mkdtemp()
        pj, pa = os.path.join(d, "cap-nhat.json"), os.path.join(d, "MTVkit-1.27.1.apk")
        json.dump({"app": app}, open(pj, "w")); open(pa, "wb").write(data)
        return pj, pa
    def test_dung(self):
        pj, pa = self._fixture(); self.assertEqual(0, x.kiem_cap_nhat(pj, "1.27.1", pa))
    def test_hash_lech(self):
        pj, pa = self._fixture(sha256="0"*64); self.assertEqual(1, x.kiem_cap_nhat(pj, "1.27.1", pa))
    def test_url_sai_kho(self):
        pj, pa = self._fixture(apk="https://github.com/fork/tivikit/releases/download/v1.27.1/MTVkit-1.27.1.apk")
        self.assertEqual(1, x.kiem_cap_nhat(pj, "1.27.1", pa))
    def test_version_code_lech(self):
        pj, pa = self._fixture(versionCode=12700); self.assertEqual(1, x.kiem_cap_nhat(pj, "1.27.1", pa))

if __name__ == "__main__":
    unittest.main()
