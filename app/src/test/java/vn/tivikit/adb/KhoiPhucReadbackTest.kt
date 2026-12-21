package vn.tivikit.adb

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import vn.tivikit.dulieu.BanSaoLuu
import vn.tivikit.dulieu.DieuPhoiKhoiPhuc
import vn.tivikit.dulieu.KetQuaKhoiPhuc
import vn.tivikit.dulieu.KhoTienDoKhoiPhuc
import vn.tivikit.dulieu.TrangThaiBuoc
import vn.tivikit.dulieu.TrangThaiDocLai

/** T01 đợt 2: parser đọc lại nghiêm ngặt + adapter qua fake shell + bộ điều phối. */
class KhoiPhucReadbackTest {

    private fun sl(
        goiTruoc: List<String> = listOf("android", "com.stock.home", "com.tat.boi.app", "com.co.truoc"),
    ) = BanSaoLuu(
        khoa = "tvA", ten = "TV", ip = "192.168.1.2", luc = 1L,
        daTatTruoc = emptySet(), homeTruoc = "com.stock.home/.MainActivity",
        dnsModeTruoc = "opportunistic", dnsHostTruoc = "null", truyCapTruoc = "null",
        getprop = "", goiTruoc = goiTruoc,
        daTatBoiApp = mutableSetOf("com.tat.boi.app"),
        launcherDaCai = true, dnsDaDoi = true,
    )

    /** Fake TV: trạng thái gói/Home/trợ năng/DNS đổi theo lệnh ghi, đọc lại từ trạng thái. */
    private class FakeTv {
        val cai = mutableSetOf("android", "com.stock.home", "com.tat.boi.app",
            "com.gathin.tvhome", "vn.tivikit.hengio", "com.co.truoc")
        val tat = mutableSetOf("com.tat.boi.app")
        var home = "com.gathin.tvhome/com.gathin.tvhome.MainActivity"
        var troNang = "com.gathin.tvhome/com.gathin.tvhome.HomeKeyService"
        var dnsMode = "hostname"; var dnsHost = "dns.adguard-dns.com"
        var hongDanhSach = false
        val lenhGhi = mutableListOf<String>()
        fun sh(cmd: String): String = when {
            cmd == "pm list packages" ->
                if (hongDanhSach) "Error: service dead"
                else cai.sorted().joinToString("\n") { "package:$it" }
            cmd == "pm list packages -d" -> tat.sorted().joinToString("\n") { "package:$it" }
            cmd.startsWith("pm enable --user 0 ") -> {
                val p = cmd.removePrefix("pm enable --user 0 "); lenhGhi += cmd
                if (p in cai) { tat -= p; "Package $p new state: enabled" } else "Error: package not found"
            }
            cmd.startsWith("pm uninstall ") -> {
                val p = cmd.removePrefix("pm uninstall "); lenhGhi += cmd
                if (cai.remove(p)) "Success" else "Failure"
            }
            cmd == ThaoTacTv.HOME_QUERY -> "priority=0 preferredOrder=0 match=0x108000\n$home"
            cmd.startsWith("cmd package set-home-activity") -> {
                lenhGhi += cmd; home = cmd.substringAfterLast(' '); ""
            }
            cmd == "settings get secure enabled_accessibility_services" -> troNang
            cmd == "settings delete secure enabled_accessibility_services" -> { lenhGhi += cmd; troNang = "null"; "" }
            cmd.startsWith("settings put secure enabled_accessibility_services") -> {
                lenhGhi += cmd; troNang = cmd.substringAfter('\'').substringBefore('\''); ""
            }
            cmd == "settings get global private_dns_mode" -> dnsMode
            cmd == "settings get global private_dns_specifier" -> dnsHost
            cmd == "settings delete global private_dns_specifier" -> { lenhGhi += cmd; dnsHost = "null"; "" }
            cmd.startsWith("settings put global private_dns_specifier") -> {
                lenhGhi += cmd; dnsHost = cmd.substringAfterLast(' '); ""
            }
            cmd.startsWith("settings put global private_dns_mode") -> {
                lenhGhi += cmd; dnsMode = cmd.substringAfterLast(' '); ""
            }
            else -> ""
        }
    }

    private class FakeKho : KhoTienDoKhoiPhuc {
        var bienBan = 0
        override fun luu(idKeHoach: String, trangThai: Map<String, TrangThaiBuoc>) = true
        override fun luuBienBan(ketQua: KetQuaKhoiPhuc): Boolean { bienBan++; return true }
    }

    private fun chay(tv: FakeTv, ban: BanSaoLuu, goLauncher: Boolean, phu: List<String>,
                     idTv: String? = "tvA"): Pair<KetQuaKhoiPhuc, List<String>> {
        val (keHoach, chan) = LapKeHoachKhoiPhuc.lap(ban, goLauncher, "com.gathin.tvhome", phu)
        val chong = ChongKhoiPhucAdb(
            sh = tv::sh, dinhDanhTv = { idTv }, sl = ban, bao = {},
            goPhu = { pkg -> tv.sh("pm uninstall $pkg") },
            boDichHome = {},
            docCauHinhHome = { mapOf("home_target" to null, "stock_home_redirect" to null) },
        )
        return DieuPhoiKhoiPhuc(chong, FakeKho()).chay(keHoach) to chan
    }

    @Test fun parserNghiemNgat() {
        // Danh sách gói không có android => không chứng minh được đã đọc đúng.
        assertEquals(TrangThaiDocLai.KHONG_RO,
            DocLaiKhoiPhuc.goiDaBat("com.x", "package:com.x", ""))
        assertEquals(TrangThaiDocLai.KHOP,
            DocLaiKhoiPhuc.goiDaBat("com.x", "package:android\npackage:com.x", ""))
        assertEquals(TrangThaiDocLai.KHONG_KHOP,
            DocLaiKhoiPhuc.goiDaBat("com.x", "package:android\npackage:com.x", "package:com.x"))
        assertEquals(TrangThaiDocLai.KHONG_RO,
            DocLaiKhoiPhuc.goiDaBat("com.x", "package:android\npackage:com.x", "Error"))
        // Có mốc vẫn phải từ chối dòng sai, kể cả trong danh sách tắt.
        assertEquals(TrangThaiDocLai.KHONG_RO,
            DocLaiKhoiPhuc.goiDaVang("com.x", "package:android\nError: service dead"))
        assertEquals(TrangThaiDocLai.KHONG_RO,
            DocLaiKhoiPhuc.goiDaVang("com.x", "package:android\npackage:other"))
        assertEquals(TrangThaiDocLai.KHONG_RO,
            DocLaiKhoiPhuc.goiDaBat("com.x", "package:android\npackage:com.x", "package:com..x"))
        assertEquals(TrangThaiDocLai.KHONG_RO,
            DocLaiKhoiPhuc.goiDaVang("com..x", "package:android"))
        // Home: component ngắn/dài là một; resolver chung không phải bằng chứng.
        assertEquals(TrangThaiDocLai.KHOP,
            DocLaiKhoiPhuc.homeKhop("com.stock.home/.MainActivity", "com.stock.home/com.stock.home.MainActivity"))
        assertEquals(TrangThaiDocLai.KHONG_RO,
            DocLaiKhoiPhuc.homeKhop("com.stock.home/.MainActivity", "android/com.android.internal.app.ResolverActivity"))
        assertEquals(TrangThaiDocLai.KHONG_RO,
            DocLaiKhoiPhuc.homeKhop("com.stock.home/.MainActivity", "No activity found"))
        // DNS phải khớp cả hai trường.
        assertEquals(TrangThaiDocLai.KHONG_KHOP,
            DocLaiKhoiPhuc.dnsKhop("opportunistic", "null", "opportunistic", "dns.example"))
        assertEquals(TrangThaiDocLai.KHOP,
            DocLaiKhoiPhuc.dnsKhop("hostname", "dns.example", "hostname", "dns.example"))
        assertEquals(TrangThaiDocLai.KHONG_RO,
            DocLaiKhoiPhuc.dnsKhop("hostname", "null", "hostname", "dns.example"))
        // Trợ năng: so tập, lỗi đọc không suy diễn thành rỗng.
        assertEquals(TrangThaiDocLai.KHOP,
            DocLaiKhoiPhuc.troNangKhop("null", "null"))
        assertEquals(TrangThaiDocLai.KHONG_RO,
            DocLaiKhoiPhuc.troNangKhop("null", "Exception occurred"))
    }

    @Test fun khoiPhucDayDuXacMinh() {
        val tv = FakeTv()
        val (kq, chan) = chay(tv, sl(), goLauncher = true, phu = listOf("vn.tivikit.hengio"))
        assertTrue(chan.isEmpty())
        assertTrue(kq.daXacMinh)
        assertTrue("com.tat.boi.app" !in tv.tat)
        assertEquals("com.stock.home/com.stock.home.MainActivity",
            DocLaiKhoiPhuc.chuanComponent(tv.home))
        assertTrue("com.gathin.tvhome" !in tv.cai)
        assertTrue("vn.tivikit.hengio" !in tv.cai)
        assertEquals("opportunistic", tv.dnsMode); assertEquals("null", tv.dnsHost)
    }

    @Test fun appPhuKhongProvenanceThiGiuNguyen() {
        val tv = FakeTv()
        // com.co.truoc nằm trong goiTruoc => không gỡ; bản sao lưu thiếu danh sách gói => chặn tất cả.
        val (kq, chan) = chay(tv, sl(), goLauncher = false, phu = listOf("com.co.truoc"))
        assertEquals(listOf("com.co.truoc"), chan)
        assertTrue("com.co.truoc" in tv.cai)
        assertFalse("pm uninstall com.co.truoc" in tv.lenhGhi)
        assertTrue(kq.daXacMinh) // phần trong phạm vi vẫn xác minh, phần chặn báo riêng ở caller

        val tv2 = FakeTv()
        val (_, chan2) = chay(tv2, sl(goiTruoc = emptyList()), goLauncher = false,
            phu = listOf("vn.tivikit.hengio"))
        assertEquals(listOf("vn.tivikit.hengio"), chan2)
        assertTrue("vn.tivikit.hengio" in tv2.cai)
        assertFalse("pm uninstall vn.tivikit.hengio" in tv2.lenhGhi)
    }

    @Test fun saiTvKhongMotLenhGhi() {
        val tv = FakeTv()
        val (kq, _) = chay(tv, sl(), goLauncher = true, phu = listOf("vn.tivikit.hengio"), idTv = "tvB")
        assertFalse(kq.daXacMinh)
        assertEquals(0, tv.lenhGhi.size)
    }

    @Test fun docHongThiKhongGhiMuKhongXacMinh() {
        val tv = FakeTv().apply { hongDanhSach = true }
        val (kq, _) = chay(tv, sl(), goLauncher = true, phu = emptyList())
        assertFalse(kq.daXacMinh)
        // Bước bật gói đọc KHONG_RO => không ghi; các bước phụ thuộc không chạy.
        assertEquals(0, tv.lenhGhi.size)
    }

    @Test fun ghiBaoXongNhungTrangThaiKhongDoiThiKhongXacMinh() {
        val tv = FakeTv()
        // TV từ chối đổi Home (Fire OS): lệnh ghi chạy nhưng resolve vẫn Home sạch.
        val shGoc = tv::sh
        val (keHoach, _) = LapKeHoachKhoiPhuc.lap(sl(), true, "com.gathin.tvhome", emptyList())
        val chong = ChongKhoiPhucAdb(
            sh = { cmd -> if (cmd.startsWith("cmd package set-home-activity")) "" else shGoc(cmd) },
            dinhDanhTv = { "tvA" }, sl = sl(), bao = {}, goPhu = {}, boDichHome = {},
            docCauHinhHome = { null },
        )
        val kq = DieuPhoiKhoiPhuc(chong, FakeKho()).chay(keHoach)
        assertFalse(kq.daXacMinh)
        assertEquals(TrangThaiBuoc.LOI, kq.trangThai["home"])
        // Home chưa xác minh => không gỡ Home sạch.
        assertTrue("com.gathin.tvhome" in tv.cai)
    }
}
