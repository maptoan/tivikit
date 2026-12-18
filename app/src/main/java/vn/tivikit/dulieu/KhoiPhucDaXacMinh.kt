package vn.tivikit.dulieu

/**
 * T01: bộ điều phối khôi phục có xác minh đọc lại (Kotlin thuần, không Android/ADB).
 * Nguyên tắc panel: chưa kiểm hậu điều kiện thì chưa báo xong, chưa bỏ bản tốt.
 * Bộ điều phối KHÔNG có cổng xóa mốc; biên bản lưu riêng, mốc gốc không bị ghi đè.
 */
enum class TrangThaiBuoc { CHO, DANG_GHI, CHUA_XAC_MINH, DA_XAC_MINH, LOI, BI_CHAN }
enum class TrangThaiDocLai { KHOP, KHONG_KHOP, KHONG_RO }

data class BuocKhoiPhuc(val id: String, val phuThuoc: Set<String> = emptySet(), val batBuoc: Boolean = true)
data class KeHoachKhoiPhuc(val id: String, val dinhDanh: String, val buoc: List<BuocKhoiPhuc>)
data class KetQuaKhoiPhuc(
    val idKeHoach: String,
    val trangThai: Map<String, TrangThaiBuoc>,
    val daXacMinh: Boolean,
    val daHuy: Boolean,
)

/** Cổng thao tác trên thiết bị. [ghi] chỉ là phản hồi kênh/lệnh, không phải bằng chứng đã đạt. */
interface ChongKhoiPhuc {
    fun dinhDanh(): String?
    fun doc(buoc: BuocKhoiPhuc): TrangThaiDocLai
    fun ghi(buoc: BuocKhoiPhuc): Boolean
}

/** Kho tiến độ/biên bản tách khỏi file mốc gốc. */
interface KhoTienDoKhoiPhuc {
    fun luu(idKeHoach: String, trangThai: Map<String, TrangThaiBuoc>): Boolean
    fun luuBienBan(ketQua: KetQuaKhoiPhuc): Boolean
}

class DieuPhoiKhoiPhuc(private val chong: ChongKhoiPhuc, private val kho: KhoTienDoKhoiPhuc) {
    fun chay(keHoach: KeHoachKhoiPhuc, daHuy: () -> Boolean = { false }): KetQuaKhoiPhuc {
        val tt = keHoach.buoc.associate { it.id to TrangThaiBuoc.CHO }.toMutableMap()
        fun ketQua(huy: Boolean): KetQuaKhoiPhuc {
            val du = keHoach.buoc.filter { it.batBuoc }.all { tt[it.id] == TrangThaiBuoc.DA_XAC_MINH }
            val kq = KetQuaKhoiPhuc(keHoach.id, tt.toMap(), daXacMinh = du && !huy, daHuy = huy)
            // Chỉ gắn nhãn đã xác minh khi biên bản lưu thành công.
            return if (kq.daXacMinh && !kho.luuBienBan(kq)) kq.copy(daXacMinh = false) else kq
        }
        // Sai TV / không xác minh được đích: không một lệnh ghi nào.
        if (chong.dinhDanh() != keHoach.dinhDanh) {
            keHoach.buoc.forEach { tt[it.id] = TrangThaiBuoc.BI_CHAN }
            kho.luu(keHoach.id, tt)
            return ketQua(false)
        }
        var conTien = true
        while (conTien) {
            conTien = false
            for (buoc in keHoach.buoc) {
                if (tt[buoc.id] == TrangThaiBuoc.DA_XAC_MINH) continue
                if (buoc.phuThuoc.any { tt[it] != TrangThaiBuoc.DA_XAC_MINH }) continue
                if (daHuy()) return ketQua(true)
                if (chong.dinhDanh() != keHoach.dinhDanh) { tt[buoc.id] = TrangThaiBuoc.BI_CHAN; kho.luu(keHoach.id, tt); continue }
                when (chong.doc(buoc)) {
                    TrangThaiDocLai.KHOP -> { tt[buoc.id] = TrangThaiBuoc.DA_XAC_MINH; kho.luu(keHoach.id, tt); conTien = true }
                    TrangThaiDocLai.KHONG_RO -> { tt[buoc.id] = TrangThaiBuoc.CHUA_XAC_MINH; kho.luu(keHoach.id, tt) }
                    TrangThaiDocLai.KHONG_KHOP -> {
                        tt[buoc.id] = TrangThaiBuoc.DANG_GHI
                        // Ghi intent bền vững TRƯỚC lệnh ghi; ghi intent lỗi => 0 lệnh ghi.
                        if (!kho.luu(keHoach.id, tt)) { tt[buoc.id] = TrangThaiBuoc.BI_CHAN; continue }
                        if (daHuy()) return ketQua(true)
                        chong.ghi(buoc) // phản hồi không quyết định verified
                        tt[buoc.id] = when (chong.doc(buoc)) {
                            TrangThaiDocLai.KHOP -> TrangThaiBuoc.DA_XAC_MINH
                            TrangThaiDocLai.KHONG_RO -> TrangThaiBuoc.CHUA_XAC_MINH
                            TrangThaiDocLai.KHONG_KHOP -> TrangThaiBuoc.LOI
                        }
                        kho.luu(keHoach.id, tt)
                        if (tt[buoc.id] == TrangThaiBuoc.DA_XAC_MINH) conTien = true
                    }
                }
            }
        }
        // Kiểm cuối toàn bộ bước bắt buộc trên cùng đích; lệch ở bước cũ => bỏ nhãn hoàn tất.
        if (keHoach.buoc.filter { it.batBuoc }.all { tt[it.id] == TrangThaiBuoc.DA_XAC_MINH }) {
            if (chong.dinhDanh() != keHoach.dinhDanh ||
                keHoach.buoc.filter { it.batBuoc }.any { chong.doc(it) != TrangThaiDocLai.KHOP }) {
                keHoach.buoc.filter { it.batBuoc }.forEach {
                    if (chong.doc(it) != TrangThaiDocLai.KHOP) tt[it.id] = TrangThaiBuoc.CHUA_XAC_MINH
                }
                kho.luu(keHoach.id, tt)
            }
        }
        return ketQua(daHuy())
    }
}

/** Trạng thái đọc mốc có kiểu: lỗi đọc/hỏng không đồng nghĩa "đã chứng minh không có mốc". */
sealed interface DocSaoLuu {
    data object KhongCo : DocSaoLuu
    data class Hong(val lyDo: String) : DocSaoLuu
    data class Co(val ban: BanSaoLuu) : DocSaoLuu
}
