package vn.tivikit.dulieu

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class KhoiPhucDaXacMinhTest {
    private class FakeChong(var id: String? = "tvA") : ChongKhoiPhuc {
        val trangThai = mutableMapOf<String, TrangThaiDocLai>()
        val lenhGhi = mutableListOf<String>()
        var ghiXongThanhKhop = true
        override fun dinhDanh() = id
        override fun doc(buoc: BuocKhoiPhuc) = trangThai[buoc.id] ?: TrangThaiDocLai.KHONG_KHOP
        override fun ghi(buoc: BuocKhoiPhuc): Boolean {
            lenhGhi += buoc.id
            if (ghiXongThanhKhop) trangThai[buoc.id] = TrangThaiDocLai.KHOP
            return true
        }
    }
    private class FakeKho(var luuOk: Boolean = true, var bienBanOk: Boolean = true) : KhoTienDoKhoiPhuc {
        var soBienBan = 0
        override fun luu(idKeHoach: String, trangThai: Map<String, TrangThaiBuoc>) = luuOk
        override fun luuBienBan(ketQua: KetQuaKhoiPhuc): Boolean { soBienBan++; return bienBanOk }
    }
    private fun keHoach() = KeHoachKhoiPhuc("kh1", "tvA",
        listOf(BuocKhoiPhuc("home"), BuocKhoiPhuc("dns", setOf("home"))))

    @Test fun saiTvKhongGhi() {
        val c = FakeChong(id = "tvB"); val kq = DieuPhoiKhoiPhuc(c, FakeKho()).chay(keHoach())
        assertEquals(0, c.lenhGhi.size); assertFalse(kq.daXacMinh)
    }
    @Test fun docLaiKhopMoiXacMinh() {
        val c = FakeChong(); val kho = FakeKho()
        val kq = DieuPhoiKhoiPhuc(c, kho).chay(keHoach())
        assertTrue(kq.daXacMinh); assertEquals(listOf("home", "dns"), c.lenhGhi); assertEquals(1, kho.soBienBan)
    }
    @Test fun ghiBaoThanhCongNhungDocLaiLechThiKhongXacMinh() {
        val c = FakeChong().apply { ghiXongThanhKhop = false }
        val kq = DieuPhoiKhoiPhuc(c, FakeKho()).chay(keHoach())
        assertFalse(kq.daXacMinh); assertEquals(TrangThaiBuoc.LOI, kq.trangThai["home"])
        assertEquals(listOf("home"), c.lenhGhi) // bước phụ thuộc không chạy
    }
    @Test fun daKhopTuDauKhongGhi() {
        val c = FakeChong().apply { trangThai["home"] = TrangThaiDocLai.KHOP; trangThai["dns"] = TrangThaiDocLai.KHOP }
        val kq = DieuPhoiKhoiPhuc(c, FakeKho()).chay(keHoach())
        assertTrue(kq.daXacMinh); assertEquals(0, c.lenhGhi.size)
    }
    @Test fun khongRoKhongGhiMu() {
        val c = FakeChong().apply { trangThai["home"] = TrangThaiDocLai.KHONG_RO }
        val kq = DieuPhoiKhoiPhuc(c, FakeKho()).chay(keHoach())
        assertFalse(kq.daXacMinh); assertEquals(0, c.lenhGhi.size)
        assertEquals(TrangThaiBuoc.CHUA_XAC_MINH, kq.trangThai["home"])
    }
    @Test fun ghiIntentLoiThiKhongGhi() {
        val c = FakeChong()
        val kq = DieuPhoiKhoiPhuc(c, FakeKho(luuOk = false)).chay(keHoach())
        assertFalse(kq.daXacMinh); assertEquals(0, c.lenhGhi.size)
    }
    @Test fun bienBanLoiThiKhongGanNhanXacMinh() {
        val c = FakeChong()
        val kq = DieuPhoiKhoiPhuc(c, FakeKho(bienBanOk = false)).chay(keHoach())
        assertFalse(kq.daXacMinh)
    }
    @Test fun huyThiKhongXacMinh() {
        val c = FakeChong()
        val kq = DieuPhoiKhoiPhuc(c, FakeKho()).chay(keHoach()) { true }
        assertTrue(kq.daHuy); assertFalse(kq.daXacMinh); assertEquals(0, c.lenhGhi.size)
    }
}
