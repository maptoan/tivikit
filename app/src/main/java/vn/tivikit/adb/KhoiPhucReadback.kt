package vn.tivikit.adb

import vn.tivikit.dulieu.BanSaoLuu
import vn.tivikit.dulieu.BuocKhoiPhuc
import vn.tivikit.dulieu.ChongKhoiPhuc
import vn.tivikit.dulieu.KeHoachKhoiPhuc
import vn.tivikit.dulieu.TrangThaiDocLai
import java.security.MessageDigest

/**
 * T01 đợt 2: adapter ADB đọc lại từng bước cho [vn.tivikit.dulieu.DieuPhoiKhoiPhuc].
 * Nguyên tắc: phản hồi lệnh ghi không phải bằng chứng; chỉ read-back nghiêm ngặt mới KHOP.
 * Đọc lỗi / output lạ / thiếu mốc kiểm chứng danh sách gói => KHONG_RO (không ghi mù, không báo xong).
 */
object DocLaiKhoiPhuc {
    private val TEN_GOI = Regex("""^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+$""")

    /** Chỉ danh sách đầy đủ có mốc android. Một dòng sai làm mất giá trị của cả lần đọc. */
    private fun docDanhSach(out: String, dayDu: Boolean): Set<String>? {
        val ds = mutableSetOf<String>()
        for (dong in out.lineSequence()) {
            if (dong.isBlank()) continue
            if (!dong.startsWith("package:")) return null
            val ten = dong.removePrefix("package:")
            val laMoc = dayDu && ten == "android"
            if (!laMoc && !TEN_GOI.matches(ten)) return null
            ds += ten
        }
        return ds.takeIf { !dayDu || "android" in it }
    }

    fun dsGoi(out: String): Set<String>? = docDanhSach(out, dayDu = true)

    /** Gói [pkg] đã bật cho user 0: có mặt trong danh sách đầy đủ và không nằm trong danh sách tắt. */
    fun goiDaBat(pkg: String, dsDayDu: String, dsTat: String): TrangThaiDocLai {
        if (!TEN_GOI.matches(pkg)) return TrangThaiDocLai.KHONG_RO
        val dayDu = dsGoi(dsDayDu) ?: return TrangThaiDocLai.KHONG_RO
        // Danh sách tắt rỗng hợp lệ khi không có gói nào bị tắt.
        val tatSet = docDanhSach(dsTat, dayDu = false) ?: return TrangThaiDocLai.KHONG_RO
        return if (pkg in dayDu && pkg !in tatSet) TrangThaiDocLai.KHOP else TrangThaiDocLai.KHONG_KHOP
    }

    /** Gói [pkg] đã vắng hẳn (gỡ xong): chỉ tin khi danh sách đầy đủ đọc được. */
    fun goiDaVang(pkg: String, dsDayDu: String): TrangThaiDocLai {
        if (!TEN_GOI.matches(pkg)) return TrangThaiDocLai.KHONG_RO
        val dayDu = dsGoi(dsDayDu) ?: return TrangThaiDocLai.KHONG_RO
        return if (pkg !in dayDu) TrangThaiDocLai.KHOP else TrangThaiDocLai.KHONG_KHOP
    }

    /** Chuẩn hoá component ngắn/dài: `pkg/.Main` và `pkg/pkg.Main` là một. Null nếu không phải component. */
    fun chuanComponent(s: String): String? {
        val t = s.trim()
        val pkg = t.substringBefore('/', "")
        val lop = t.substringAfter('/', "")
        if (!TEN_GOI.matches(pkg) || lop.isBlank() || lop.contains(' ') || lop.contains(':')) return null
        val du = when {
            lop.startsWith(".") -> pkg + lop
            '.' in lop -> lop
            else -> "$pkg.$lop"
        }
        return "$pkg/$du"
    }

    /** Home hiện tại (dòng cuối output resolve) có đúng [mongDoi] không. Resolver chung/lỗi => KHONG_RO. */
    fun homeKhop(mongDoi: String, outResolve: String): TrangThaiDocLai {
        val md = chuanComponent(mongDoi) ?: return TrangThaiDocLai.KHONG_RO
        val dong = outResolve.lines().map { it.trim() }.filter { it.isNotEmpty() }
        val cuoi = dong.lastOrNull() ?: return TrangThaiDocLai.KHONG_RO
        if (cuoi.contains("No activity", true) || cuoi.startsWith("android/")) return TrangThaiDocLai.KHONG_RO
        val thuc = chuanComponent(cuoi) ?: return TrangThaiDocLai.KHONG_RO
        return if (thuc == md) TrangThaiDocLai.KHOP else TrangThaiDocLai.KHONG_KHOP
    }

    /** Tập dịch vụ trợ năng: so tập component đã chuẩn hoá; "null"/rỗng là tập rỗng hợp lệ của settings. */
    fun tapTroNang(out: String): Set<String>? {
        val t = out.trim()
        if (t.isEmpty() || t == "null") return emptySet()
        if (t.contains("Exception", true) || t.contains("Error", true)) return null
        val phan = t.split(':').map { it.trim() }.filter { it.isNotEmpty() }
        val chuan = phan.map { chuanComponent(it) }
        return if (chuan.any { it == null }) null else chuan.filterNotNull().toSet()
    }

    fun troNangKhop(mongDoi: String, out: String): TrangThaiDocLai {
        val md = tapTroNang(mongDoi) ?: return TrangThaiDocLai.KHONG_RO
        val thuc = tapTroNang(out) ?: return TrangThaiDocLai.KHONG_RO
        return if (thuc == md) TrangThaiDocLai.KHOP else TrangThaiDocLai.KHONG_KHOP
    }

    /** DNS: phải khớp cả mode lẫn specifier; absent ("null"/rỗng) khác lỗi đọc. Mode lạ => KHONG_RO. */
    fun dnsKhop(modeMd: String, hostMd: String, modeThuc: String, hostThuc: String): TrangThaiDocLai {
        fun chuanHost(h: String) = h.trim().takeIf { it.isNotEmpty() && it != "null" }
        val modes = setOf("off", "opportunistic", "hostname")
        val mm = modeMd.trim().takeIf { it in modes } ?: return TrangThaiDocLai.KHONG_RO
        val mt = modeThuc.trim().takeIf { it in modes } ?: return TrangThaiDocLai.KHONG_RO
        if (mm == "hostname" && chuanHost(hostMd) == null) return TrangThaiDocLai.KHONG_RO
        return if (mm == mt && chuanHost(hostMd) == chuanHost(hostThuc)) TrangThaiDocLai.KHOP
        else TrangThaiDocLai.KHONG_KHOP
    }
}

/** Kế hoạch + các app phụ bị chặn gỡ vì không có chứng cứ provenance (giữ nguyên, báo rõ). */
data class KeHoachVaChan(val keHoach: KeHoachKhoiPhuc, val appPhuBiChan: List<String>)

object LapKeHoachKhoiPhuc {
    /**
     * Lập bước từ bản sao lưu. [appPhuDangCo]: app phụ của app đang có mặt trên TV.
     * Chỉ gỡ app phụ khi bản sao lưu có danh sách gói trước ([BanSaoLuu.goiTruoc] không rỗng)
     * và gói không nằm trong đó (chứng cứ do phiên can thiệp tạo); còn lại chặn, không gỡ.
     */
    fun lap(sl: BanSaoLuu, goLauncher: Boolean, pkgHome: String, appPhuDangCo: List<String>): KeHoachVaChan {
        val buoc = mutableListOf<BuocKhoiPhuc>()
        val bat = sl.daTatBoiApp.filter { ThaoTacTv.TEN_GOI.matches(it) }.sorted()
        bat.forEach { buoc += BuocKhoiPhuc("bat:$it") }
        val coHome = sl.launcherDaCai || sl.homeDaDoi
        if (coHome) buoc += BuocKhoiPhuc("home", bat.map { "bat:$it" }.toSet())
        if (sl.launcherDaCai) buoc += BuocKhoiPhuc("tro-nang", if (coHome) setOf("home") else emptySet())
        if ((sl.launcherDaCai && !goLauncher) || sl.homeDaDoi)
            buoc += BuocKhoiPhuc("bo-dich-home", if (coHome) setOf("home") else emptySet())
        if (sl.launcherDaCai && goLauncher) {
            ThaoTacTv.HOME_SACH.filter { it == ThaoTacTv.PKG_HOME || it == pkgHome }.sorted().forEach {
                buoc += BuocKhoiPhuc("go-home-sach:$it", setOf("home", "tro-nang"))
            }
        }
        val chan = mutableListOf<String>()
        appPhuDangCo.distinct().sorted().forEach { pkg ->
            if (sl.goiTruoc.isNotEmpty() && pkg !in sl.goiTruoc)
                buoc += BuocKhoiPhuc("go-phu:$pkg", if (coHome) setOf("home") else emptySet())
            else chan += pkg
        }
        // DNS gần cuối: đổi DNS có thể ảnh hưởng kênh điều khiển.
        if (sl.dnsDaDoi) buoc += BuocKhoiPhuc("dns", buoc.map { it.id }.toSet())
        val dau = (sl.khoa + "|" + goLauncher + "|" + buoc.joinToString(",") { it.id }).toByteArray()
        val id = "kp-" + MessageDigest.getInstance("SHA-256").digest(dau)
            .joinToString("") { "%02x".format(it) }.take(16)
        return KeHoachVaChan(KeHoachKhoiPhuc(id, sl.khoa, buoc), chan)
    }
}

/**
 * Adapter thao tác thật qua seam [sh] (để test bằng fake shell). [dinhDanhTv] đọc lại định danh
 * TV đang nối mỗi lần bộ điều phối hỏi (chống đổi phiên giữa chừng). [goPhu]/[boDichHome]/
 * [docCauHinhHome] là helper sẵn có của ThaoTacTv; kết quả của chúng không tự thành verified.
 */
class ChongKhoiPhucAdb(
    private val sh: (String) -> String,
    private val dinhDanhTv: () -> String?,
    private val sl: BanSaoLuu,
    private val bao: (String) -> Unit,
    private val goPhu: (String) -> Unit,
    private val boDichHome: () -> Unit,
    private val docCauHinhHome: () -> Map<String, Any?>?,
) : ChongKhoiPhuc {

    override fun dinhDanh(): String? = runCatching { dinhDanhTv() }.getOrNull()

    private fun dsDayDu() = sh("pm list packages")
    private fun dsTat() = sh("pm list packages -d")

    override fun doc(buoc: BuocKhoiPhuc): TrangThaiDocLai = runCatching {
        val id = buoc.id
        when {
            id.startsWith("bat:") -> DocLaiKhoiPhuc.goiDaBat(id.removePrefix("bat:"), dsDayDu(), dsTat())
            id.startsWith("go-home-sach:") || id.startsWith("go-phu:") ->
                DocLaiKhoiPhuc.goiDaVang(id.substringAfter(':'), dsDayDu())
            id == "home" -> {
                val goc = sl.homeTruoc
                if (goc.isBlank() || goc.startsWith("android/") ||
                    ThaoTacTv.HOME_SACH.any { goc.startsWith("$it/") }) TrangThaiDocLai.KHONG_RO
                else DocLaiKhoiPhuc.homeKhop(goc, sh(ThaoTacTv.HOME_QUERY))
            }
            id == "tro-nang" ->
                DocLaiKhoiPhuc.troNangKhop(sl.truyCapTruoc, sh("settings get secure enabled_accessibility_services"))
            id == "bo-dich-home" -> {
                val cfg = docCauHinhHome()
                when {
                    cfg != null ->
                        if (cfg["home_target"] == null && cfg["stock_home_redirect"] == null)
                            TrangThaiDocLai.KHOP else TrangThaiDocLai.KHONG_KHOP
                    // Không đọc được config: chỉ KHOP khi Home sạch đã vắng hẳn (không còn gì để redirect).
                    ThaoTacTv.HOME_SACH.all {
                        DocLaiKhoiPhuc.goiDaVang(it, dsDayDu()) == TrangThaiDocLai.KHOP
                    } -> TrangThaiDocLai.KHOP
                    else -> TrangThaiDocLai.KHONG_RO
                }
            }
            id == "dns" -> DocLaiKhoiPhuc.dnsKhop(
                sl.dnsModeTruoc, sl.dnsHostTruoc,
                sh("settings get global private_dns_mode"), sh("settings get global private_dns_specifier"))
            else -> TrangThaiDocLai.KHONG_RO
        }
    }.getOrDefault(TrangThaiDocLai.KHONG_RO)

    override fun ghi(buoc: BuocKhoiPhuc): Boolean = runCatching {
        val id = buoc.id
        bao(id)
        when {
            id.startsWith("bat:") -> sh("pm enable --user 0 ${id.removePrefix("bat:")}").contains("enabled")
            id.startsWith("go-home-sach:") -> { sh("pm uninstall ${id.substringAfter(':')}"); true }
            id.startsWith("go-phu:") -> { goPhu(id.substringAfter(':')); true }
            id == "home" -> { sh("cmd package set-home-activity --user 0 ${sl.homeTruoc}"); true }
            id == "tro-nang" -> {
                val tc = sl.truyCapTruoc.trim()
                if (tc.isBlank() || tc == "null") sh("settings delete secure enabled_accessibility_services")
                else sh("settings put secure enabled_accessibility_services '$tc'")
                true
            }
            id == "bo-dich-home" -> { boDichHome(); true }
            id == "dns" -> {
                // Ghi đúng giá trị cũ, không tự đổi mode không biểu diễn được sang opportunistic.
                val host = sl.dnsHostTruoc.trim().takeIf { it.isNotEmpty() && it != "null" }
                if (host != null) sh("settings put global private_dns_specifier $host")
                else sh("settings delete global private_dns_specifier")
                sh("settings put global private_dns_mode ${sl.dnsModeTruoc.trim()}")
                true
            }
            else -> false
        }
    }.getOrDefault(false)
}
