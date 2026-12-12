package vn.tivikit.dulieu

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * G4 nhịp 1A: bộ lọc dùng chung thuần + chẩn đoán mục bỏ qua. Chưa nối caller sống (tuJson/khoiPhuc/
 * CaiDatTv.dat/ghiFileTheme là nhịp 1B/2); P2-01 chưa đóng.
 */
class BoLocAnToanTest {
    private fun slHopLe() = BanSaoLuu(
        khoa = "tcl-1", ten = "TCL Smart TV Pro", ip = "192.168.1.20", luc = 123,
        daTatTruoc = setOf("com.tcl.ad", "org.droidtv.channels"),
        homeTruoc = "com.google.android.apps.tv.launcherx/.home.HomeActivity",
        dnsModeTruoc = "hostname", dnsHostTruoc = "Tivi-abc123.dns.nextdns.io",
        truyCapTruoc = "com.example.access/.Svc:com.sony.dtv.braviax/com.sony.dtv.braviax.Svc\$Inner",
        getprop = "[ro.product.model]: [55C645]",
        goiTruoc = listOf("com.tcl.ttvs", "com.mediatek.wwtv.tvcenter"),
        daTatBoiApp = linkedSetOf("com.tcl.ttvs", "com.google.android.apps.tv.launcherx", "com.example_oem.tv_home"),
        launcherDaCai = true, homeGocDaTat = "com.tcl.home/.MainActivity", dnsDaDoi = true, homeDaDoi = true,
    )

    @Test fun tenGoiOemThatVaDoc() {
        listOf(
            "com.tcl.ttvs", "com.google.android.apps.tv.launcherx", "com.sony.dtv.braviax",
            "com.mediatek.wwtv.tvcenter", "org.droidtv.channels", "com.example_oem.tv_home", "vn.tivikit.kenh3",
        ).forEach { assertTrue(it, BoLocAnToan.tenGoiHopLe(it)) }
        listOf(
            "com.tcl.ttvs; reboot", "com.tcl.ttvs' ; reboot", "\$(reboot)", "com.tcl ttvs",
            "com.tcl.ttvs\nreboot", "com.tcl.ttvs\rreboot", "", "com.tcl-ttvs", "com.tcl/ttvs", "com.tcl.ttvs`reboot`",
        ).forEach { assertFalse(it, BoLocAnToan.tenGoiHopLe(it)) }
    }

    @Test fun thanhPhanHomeTuongDoiVaLong() {
        listOf(
            "com.tcl.home/.MainActivity",
            "com.google.android.apps.tv.launcherx/.home.HomeActivity",
            "com.example/.ui.Home\$Inner",
            "com.example/com.example.ui.Home\$Inner\$Deep",
            "android/com.android.internal.app.ResolverActivity",
        ).forEach { assertTrue(it, BoLocAnToan.thanhPhanHopLe(it)) }
        listOf(
            "com.tcl.home/.Main; reboot", "com.tcl.home/.Main' ; reboot", "com.tcl.home/\$(reboot)",
            "com.tcl.home/ .Main", "com.tcl.home/.Main\nreboot", "com.tcl.home", "/.Main", "com.tcl.home/",
            "com.tcl.home/.Main/Extra", "",
        ).forEach { assertFalse(it, BoLocAnToan.thanhPhanHopLe(it)) }
    }

    @Test fun truyCapNhieuDichVuVaSentinelCu() {
        val nhieu = BoLocAnToan.locTruyCap("com.a/.Svc:com.b/com.b.Svc\$Inner:com.c/.Svc")
        assertEquals(BoLocAnToan.TrangThaiTruyCap.HOP_LE, nhieu.trangThai)
        assertEquals("com.a/.Svc:com.b/com.b.Svc\$Inner:com.c/.Svc", nhieu.giaTri)
        assertTrue(nhieu.mucBoQua.isEmpty())
        // Sentinel rỗng/null cũ giữ nguyên nghĩa và nguyên văn.
        listOf("", "null", "   ").forEach {
            val kq = BoLocAnToan.locTruyCap(it)
            assertEquals(it, BoLocAnToan.TrangThaiTruyCap.RONG_HOAC_NULL, kq.trangThai)
            assertEquals(it, kq.giaTri)
            assertTrue(kq.mucBoQua.isEmpty())
        }
        assertEquals(BoLocAnToan.TrangThaiTruyCap.RONG_HOAC_NULL, BoLocAnToan.locTruyCap(null).trangThai)
    }

    @Test fun truyCapHongMotPhanVaHongToanBoPhanBietDuoc() {
        val motPhan = BoLocAnToan.locTruyCap("com.a/.Svc:bad;reboot:com.b/.Svc")
        assertEquals(BoLocAnToan.TrangThaiTruyCap.HONG_MOT_PHAN, motPhan.trangThai)
        assertEquals("com.a/.Svc:com.b/.Svc", motPhan.giaTri)
        assertEquals(listOf("truyCapTruoc"), motPhan.mucBoQua.map { it.truong })
        // Thành phần không phải component (thiếu lớp) cũng hỏng, dù regex toàn chuỗi cũ cho qua.
        assertEquals(
            BoLocAnToan.TrangThaiTruyCap.HONG_MOT_PHAN,
            BoLocAnToan.locTruyCap("com.a/.Svc:chi-ten-goi").trangThai,
        )
        assertEquals(
            BoLocAnToan.TrangThaiTruyCap.HONG_MOT_PHAN,
            BoLocAnToan.locTruyCap("com.a/.Svc:").trangThai,
        )
        val toanBo = BoLocAnToan.locTruyCap("'; reboot #")
        assertEquals(BoLocAnToan.TrangThaiTruyCap.HONG_TOAN_BO, toanBo.trangThai)
        assertEquals("", toanBo.giaTri)
        assertEquals(1, toanBo.mucBoQua.size)
        // Hỏng toàn bộ phân biệt được với rỗng/null thật qua kiểu kết quả (nhịp 2 cần).
        assertTrue(toanBo.trangThai != BoLocAnToan.locTruyCap("").trangThai)
        assertTrue(toanBo.trangThai != BoLocAnToan.locTruyCap("null").trangThai)
    }

    @Test fun danhSachGoiPhanTuKhongPhaiChuoi() {
        val (giu, bo) = BoLocAnToan.locDanhSachGoi(
            "daTatBoiApp",
            listOf("com.tcl.ttvs", 123, null, true, listOf("com.a.b"), "com.x; reboot"),
        )
        assertEquals(listOf("com.tcl.ttvs"), giu)
        assertEquals(5, bo.size)
        assertTrue(bo.all { it.truong == "daTatBoiApp" })
        assertTrue(bo.any { it.giaTriRutGon.contains("không phải chuỗi") })
        assertTrue(bo.any { it.giaTriRutGon == "<null>" })
    }

    @Test fun fixtureHopLeDayDuGiuNguyen100() {
        val goc = slHopLe()
        val kq = BoLocAnToan.locBanSaoLuu(goc)
        assertTrue(kq.mucBoQua.isEmpty())
        assertEquals(BoLocAnToan.TrangThaiTruyCap.HOP_LE, kq.trangThaiTruyCap)
        assertEquals(goc, kq.banSaoLuu)
    }

    @Test fun duLieuDocTungTruongBiBoQuaDungMuc() {
        val doc = listOf("; reboot", "' ; reboot", "\$(reboot)", "co khoang trang", "xuong\ndong")
        doc.forEach { d ->
            val kq = BoLocAnToan.locBanSaoLuu(
                slHopLe().copy(
                    daTatBoiApp = linkedSetOf("com.tcl.ttvs", "com.x$d"),
                    daTatTruoc = setOf("com.tcl.ad", "com.y$d"),
                    goiTruoc = listOf("com.tcl.ttvs", "com.z$d"),
                    homeTruoc = "com.tcl.home/.Main$d",
                    homeGocDaTat = "com.tcl.home/.Main$d",
                    truyCapTruoc = "com.a/.Svc$d",
                ),
            )
            assertEquals(d, setOf("com.tcl.ttvs"), kq.banSaoLuu.daTatBoiApp)
            assertEquals(d, setOf("com.tcl.ad"), kq.banSaoLuu.daTatTruoc)
            assertEquals(d, listOf("com.tcl.ttvs"), kq.banSaoLuu.goiTruoc)
            assertEquals(d, "", kq.banSaoLuu.homeTruoc)
            assertEquals(d, "", kq.banSaoLuu.homeGocDaTat)
            assertEquals(d, BoLocAnToan.TrangThaiTruyCap.HONG_TOAN_BO, kq.trangThaiTruyCap)
            assertEquals(
                d,
                listOf("daTatBoiApp", "daTatTruoc", "goiTruoc", "homeTruoc", "homeGocDaTat", "truyCapTruoc"),
                kq.mucBoQua.map { it.truong },
            )
            // Chẩn đoán không chứa xuống dòng nguyên văn.
            assertTrue(kq.mucBoQua.none { it.giaTriRutGon.contains('\n') })
        }
    }

    @Test fun chanDoanRutGonKhongInNguyenVanDai() {
        val dai = "com.x;" + "a".repeat(200)
        val (_, bo) = BoLocAnToan.locDanhSachGoi("goiTruoc", listOf(dai))
        assertEquals(1, bo.size)
        assertTrue(bo[0].giaTriRutGon.length <= 41)
        assertTrue(bo[0].giaTriRutGon.endsWith("…"))
    }

    @Test fun mienGiaTriTheoKhoa() {
        // 3 khoá hiệu ứng: thập phân không âm.
        CaiDatNhanh.HIEU_UNG.forEach { k ->
            listOf("0", "0.5", "1", "1.0", "2").forEach { assertTrue("$k $it", BoLocAnToan.giaTriHopLe(k, it)) }
            listOf("-0.5", "-1", ".5", "1.", "+1", " 1", "1 ", "1; reboot", "", "abc")
                .forEach { assertFalse("$k $it", BoLocAnToan.giaTriHopLe(k, it)) }
            assertTrue(BoLocAnToan.giaTriHopLe(k, null))
        }
        // attentive_timeout: nguyên >= -1.
        listOf("-1", "0", "14400000").forEach { assertTrue(it, BoLocAnToan.giaTriHopLe(CaiDatNhanh.TU_TAT, it)) }
        listOf("-2", "-100", "0.5", "-1.0", "1.5", "", "99999999999999999999")
            .forEach { assertFalse(it, BoLocAnToan.giaTriHopLe(CaiDatNhanh.TU_TAT, it)) }
        assertTrue(BoLocAnToan.giaTriHopLe(CaiDatNhanh.TU_TAT, null))
        // screen_off_timeout: nguyên dương, chặn 0.
        listOf("1", "300000", "3600000").forEach { assertTrue(it, BoLocAnToan.giaTriHopLe(CaiDatNhanh.MAN_CHO, it)) }
        listOf("0", "-1", "0.5", "", "abc").forEach { assertFalse(it, BoLocAnToan.giaTriHopLe(CaiDatNhanh.MAN_CHO, it)) }
        assertTrue(BoLocAnToan.giaTriHopLe(CaiDatNhanh.MAN_CHO, null))
        // sound_effects_enabled: chỉ 0/1.
        listOf("0", "1").forEach { assertTrue(it, BoLocAnToan.giaTriHopLe(CaiDatNhanh.TIENG_BAM, it)) }
        listOf("-1", "2", "00", "01", "0.0", "", "true")
            .forEach { assertFalse(it, BoLocAnToan.giaTriHopLe(CaiDatNhanh.TIENG_BAM, it)) }
        assertTrue(BoLocAnToan.giaTriHopLe(CaiDatNhanh.TIENG_BAM, null))
        // Khoá lạ không hợp lệ kể cả null.
        val la = CaiDatNhanh.Khoa("global", "khoa_la")
        assertFalse(BoLocAnToan.giaTriHopLe(la, "1"))
        assertFalse(BoLocAnToan.giaTriHopLe(la, null))
    }

    @Test fun duongThemeCallerThatVaDoc() {
        // Tên file hợp lệ thật từ caller ghiFileTheme.
        listOf(
            "config.json", "wallpaper.jpg", "theme_revision",
            "wallpapers/01-dusk-peaks.jpg", "wallpapers/02-golden-coast.jpg", "wallpapers/14-autumn-valley.jpg",
            "kenh-vtv1.jpg", "kenh-vtv3hd.jpg", "kenh-o1.jpg", "kenh-o12.jpg", "kenh-.jpg",
        ).forEach { assertTrue(it, BoLocAnToan.duongThemeHopLe(it)) }
        listOf(
            "../config.json", "wallpapers/../../etc/passwd", "/sdcard/config.json", "wallpapers//01.jpg",
            "wallpapers/", "", ".", "./config.json", "a..b", "config.json ", "anh nen.jpg",
            "kenh-vtv1'.jpg", "kenh-\$(reboot).jpg", "config.json;reboot", "a\\b.jpg", "wallpapers/01\n.jpg",
        ).forEach { assertFalse(it, BoLocAnToan.duongThemeHopLe(it)) }
    }

    @Test fun ipKichBanVaModeDns() {
        listOf("192.168.1.20", "192.168.1.20:5555", "10.0.0.1", "255.255.255.255", "0.0.0.0:1")
            .forEach { assertTrue(it, BoLocAnToan.ipHopLe(it)) }
        listOf(
            "192.168.1.256", "192.168.1", "192.168.01.20", "192.168.1.20:0", "192.168.1.20:65536",
            "192.168.1.20; reboot", "192.168.1.20' ; reboot", "\$(reboot)", "192.168.1.20 ",
            "tivi.local", "::1", "", "192.168.1.20:5555:1",
        ).forEach { assertFalse(it, BoLocAnToan.ipHopLe(it)) }
        listOf("off", "opportunistic", "hostname").forEach { assertTrue(it, BoLocAnToan.modeDnsHopLe(it)) }
        listOf("", "null", "hostname; reboot", "HOSTNAME", "auto", "opportunistic ")
            .forEach { assertFalse(it, BoLocAnToan.modeDnsHopLe(it)) }
    }

    /** Kịch bản máy tính dùng bộ lọc chung: trợ năng hỏng một thành phần thì xoá, hợp lệ nhiều dịch vụ thì ghi nguyên. */
    @Test fun kichBanDungBoLocChungChoTruyCap() {
        val hopLe = KichBanKhoiPhuc.tao(
            slHopLe().copy(truyCapTruoc = "com.a/.Svc:com.b/com.b.Svc\$Inner"), vi = true,
        )
        assertTrue(hopLe.contains("adb shell settings put secure enabled_accessibility_services com.a/.Svc:com.b/com.b.Svc\$Inner"))
        val hong = KichBanKhoiPhuc.tao(slHopLe().copy(truyCapTruoc = "com.a/.Svc:chi-ten-goi"), vi = true)
        assertTrue(hong.contains("adb shell settings delete secure enabled_accessibility_services"))
        assertFalse(hong.contains("chi-ten-goi"))
    }
}
