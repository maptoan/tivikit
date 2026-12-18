package vn.tivikit.dulieu

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Trạng thái tivi TRƯỚC khi app đụng vào, cộng những gì app đã làm. Ghi xuống máy trước lệnh
 * đầu tiên; lần chạy sau trên cùng tivi giữ nguyên ảnh "trước" của lần đầu (như recovery.py).
 */
data class BanSaoLuu(
    val khoa: String,
    val ten: String,
    var ip: String,
    val luc: Long,
    val daTatTruoc: Set<String>,
    val homeTruoc: String,
    val dnsModeTruoc: String,
    val dnsHostTruoc: String,
    val truyCapTruoc: String,
    val getprop: String,
    val goiTruoc: List<String>,
    val daTatBoiApp: MutableSet<String> = linkedSetOf(),
    var launcherDaCai: Boolean = false,
    var homeGocDaTat: String = "",
    var dnsDaDoi: Boolean = false,
    /** Home mặc định đã đổi ở màn Quản lý launcher (27/10/2026): Khôi phục đặt lại [homeTruoc]. */
    var homeDaDoi: Boolean = false,
) {
    fun toJson(): JSONObject = JSONObject().apply {
        put("khoa", khoa); put("ten", ten); put("ip", ip); put("luc", luc)
        put("daTatTruoc", JSONArray(daTatTruoc.toList()))
        put("homeTruoc", homeTruoc); put("dnsModeTruoc", dnsModeTruoc); put("dnsHostTruoc", dnsHostTruoc)
        put("truyCapTruoc", truyCapTruoc); put("getprop", getprop)
        put("goiTruoc", JSONArray(goiTruoc))
        put("daTatBoiApp", JSONArray(daTatBoiApp.toList()))
        put("launcherDaCai", launcherDaCai); put("homeGocDaTat", homeGocDaTat); put("dnsDaDoi", dnsDaDoi)
        put("homeDaDoi", homeDaDoi)
    }

    companion object {
        fun tuJson(o: JSONObject): BanSaoLuu {
            fun list(k: String) = o.optJSONArray(k)?.let { a -> (0 until a.length()).map { a.getString(it) } } ?: emptyList()
            return BanSaoLuu(
                khoa = o.getString("khoa"), ten = o.optString("ten"), ip = o.optString("ip"), luc = o.optLong("luc"),
                daTatTruoc = list("daTatTruoc").toSet(), homeTruoc = o.optString("homeTruoc"),
                dnsModeTruoc = o.optString("dnsModeTruoc"), dnsHostTruoc = o.optString("dnsHostTruoc"),
                truyCapTruoc = o.optString("truyCapTruoc"), getprop = o.optString("getprop"),
                goiTruoc = list("goiTruoc"), daTatBoiApp = list("daTatBoiApp").toMutableSet(),
                launcherDaCai = o.optBoolean("launcherDaCai"), homeGocDaTat = o.optString("homeGocDaTat"),
                dnsDaDoi = o.optBoolean("dnsDaDoi"), homeDaDoi = o.optBoolean("homeDaDoi"),
            )
        }
    }
}

class KhoSaoLuu(private val context: Context) {
    private val thuMuc = File(context.filesDir, "sao-luu").apply { mkdirs() }

    private fun file(khoa: String) = File(thuMuc, "$khoa.json")

    fun doc(khoa: String): BanSaoLuu? = (docTrangThai(khoa) as? DocSaoLuu.Co)?.ban

    /** T01: phân biệt không có mốc / mốc hỏng / có mốc; lỗi đọc không suy diễn thành không có. */
    fun docTrangThai(khoa: String): DocSaoLuu {
        val f = file(khoa)
        if (!f.exists()) return DocSaoLuu.KhongCo
        return runCatching { DocSaoLuu.Co(BanSaoLuu.tuJson(JSONObject(f.readText()))) }
            .getOrElse { DocSaoLuu.Hong(it.message ?: "không đọc được") }
    }

    /** Ghi qua file tạm rồi đổi tên, để mất điện giữa chừng không làm hỏng bản cũ. */
    @Synchronized fun ghi(b: BanSaoLuu) {
        val dich = file(b.khoa)
        val tam = File(thuMuc, "${b.khoa}.json.tam")
        tam.writeText(b.toJson().toString(1))
        // T01: không xóa file đích để thử lại — rename lỗi thì giữ nguyên bản cũ, báo lỗi.
        if (!tam.renameTo(dich)) {
            runCatching {
                java.nio.file.Files.move(tam.toPath(), dich.toPath(),
                    java.nio.file.StandardCopyOption.ATOMIC_MOVE, java.nio.file.StandardCopyOption.REPLACE_EXISTING)
            }.getOrElse { tam.delete(); error("Không ghi được bản sao lưu, bản cũ vẫn giữ nguyên") }
        }
    }

    fun tatCa(): List<BanSaoLuu> = thuMuc.listFiles { f -> f.name.endsWith(".json") }
        ?.mapNotNull { runCatching { BanSaoLuu.tuJson(JSONObject(it.readText())) }.getOrNull() }
        ?.sortedByDescending { it.luc } ?: emptyList()

    fun xoa(khoa: String) { file(khoa).delete() }

    fun duongDan(khoa: String): File = file(khoa)

    /**
     * T01 đợt 2: kho tiến độ/biên bản khôi phục ở thư mục riêng `khoi-phuc/`, tách khỏi file mốc gốc.
     * Ghi nguyên tử qua file tạm + rename, không xóa file đích để thử lại; lỗi ghi trả false
     * để bộ điều phối chặn lệnh ghi tương ứng / không gắn nhãn đã xác minh.
     */
    fun khoTienDo(khoa: String): KhoTienDoKhoiPhuc {
        val dir = File(context.filesDir, "khoi-phuc").apply { mkdirs() }
        fun sach(s: String) = s.replace(Regex("[^A-Za-z0-9._-]"), "_")
        fun ghiNguyenTu(ten: String, noiDung: String): Boolean = runCatching {
            val dich = File(dir, ten)
            val tam = File(dir, "$ten.tam")
            tam.writeText(noiDung)
            if (!tam.renameTo(dich)) {
                java.nio.file.Files.move(tam.toPath(), dich.toPath(),
                    java.nio.file.StandardCopyOption.ATOMIC_MOVE,
                    java.nio.file.StandardCopyOption.REPLACE_EXISTING)
            }
            true
        }.getOrDefault(false)
        return object : KhoTienDoKhoiPhuc {
            override fun luu(idKeHoach: String, trangThai: Map<String, TrangThaiBuoc>): Boolean {
                val o = JSONObject().apply {
                    put("khoa", khoa); put("idKeHoach", idKeHoach)
                    put("luc", System.currentTimeMillis())
                    put("trangThai", JSONObject(trangThai.mapValues { it.value.name }))
                }
                return ghiNguyenTu("${sach(khoa)}-${sach(idKeHoach)}.tien-do.json", o.toString(1))
            }
            override fun luuBienBan(ketQua: KetQuaKhoiPhuc): Boolean {
                val o = JSONObject().apply {
                    put("khoa", khoa); put("idKeHoach", ketQua.idKeHoach)
                    put("luc", System.currentTimeMillis())
                    put("daXacMinh", ketQua.daXacMinh); put("daHuy", ketQua.daHuy)
                    put("trangThai", JSONObject(ketQua.trangThai.mapValues { it.value.name }))
                }
                return ghiNguyenTu("${sach(khoa)}-${sach(ketQua.idKeHoach)}.bien-ban.json", o.toString(1))
            }
        }
    }
}
