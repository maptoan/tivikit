package vn.tivikit.dulieu

/**
 * Bộ lọc dùng chung một chỗ cho các chuỗi sẽ nối vào shell (G4 nhịp 1A, 13/12/2026): tên gói, thành phần
 * Home/trợ năng, miền giá trị cài đặt nhanh, đường file theme, IP kịch bản máy tính, mode DNS riêng.
 *
 * Nhịp 1A thuần: chỉ hàm thuần + chẩn đoán mục bỏ qua, CHƯA nối caller sống nào ngoài
 * [KichBanKhoiPhuc.tao] dùng lại đúng regex cũ cho gói/Home (và xét trợ năng từng thành phần).
 * Chưa áp vào `BanSaoLuu.tuJson`, `khoiPhuc`, `CaiDatTv.dat`, `ghiFileTheme` — đó là nhịp 1B/2,
 * P2-01 chưa đóng.
 */
object BoLocAnToan {
    // Regex gốc của KichBanKhoiPhuc (trước đây ở KichBanKhoiPhuc.kt:14-15), chuyển về đây làm một chỗ duy nhất.
    private val TEN_GOI = Regex("^[A-Za-z0-9_.]+$")
    // Lớp tương đối (gói/.Lớp) và lớp lồng $ đều hợp lệ: vd com.tcl.home/.Main, com.example/.ui.Home$Inner.
    private val THANH_PHAN = Regex("^[A-Za-z0-9_.]+/[A-Za-z0-9_.$]+$")

    /** Tên gói dạng chặt: chỉ chữ/số/gạch dưới/chấm, không khoảng trắng, nháy, `;`, `$(...)`, xuống dòng. */
    fun tenGoiHopLe(s: String): Boolean = TEN_GOI.matches(s)

    /** Thành phần `gói/lớp` hợp lệ (Home, dịch vụ trợ năng, mở thử). */
    fun thanhPhanHopLe(s: String): Boolean = THANH_PHAN.matches(s)

    /** Một mục bị lọc bỏ: [truong] là tên trường, [giaTriRutGon] đã rút gọn an toàn để báo (không nguyên văn dài). */
    data class MucBoQua(val truong: String, val giaTriRutGon: String)

    /** Rút gọn giá trị để chẩn đoán: tối đa 40 ký tự, ký tự điều khiển (xuống dòng…) thay bằng `?`. */
    fun rutGon(s: String): String {
        val sach = s.map { if (it.isISOControl()) '?' else it }.joinToString("")
        return if (sach.length <= 40) sach else sach.take(40) + "…"
    }

    private fun rutGonTho(v: Any?): String = when (v) {
        is String -> rutGon(v)
        null -> "<null>"
        // Phần tử không phải chuỗi: chỉ ghi kiểu, không in giá trị thô.
        else -> "<không phải chuỗi: ${v.javaClass.simpleName}>"
    }

    /**
     * Lọc danh sách tên gói từ trường thô (phần tử có thể không phải chuỗi ở tầng JSON):
     * chỉ giữ chuỗi là tên gói hợp lệ, phần còn lại vào danh sách bỏ qua đúng trường.
     */
    fun locDanhSachGoi(truong: String, tho: List<Any?>): Pair<List<String>, List<MucBoQua>> {
        val giu = mutableListOf<String>()
        val bo = mutableListOf<MucBoQua>()
        tho.forEach { v ->
            if (v is String && tenGoiHopLe(v)) giu += v else bo += MucBoQua(truong, rutGonTho(v))
        }
        return giu to bo
    }

    /**
     * Trạng thái trường trợ năng sau lọc. Nhịp 2 cần phân biệt [HONG_TOAN_BO] (bỏ qua ghi, giữ nguyên TV)
     * với [RONG_HOAC_NULL] thật (xoá như cũ) — hai trạng thái này không được nhập thành một sentinel.
     */
    enum class TrangThaiTruyCap { RONG_HOAC_NULL, HOP_LE, HONG_MOT_PHAN, HONG_TOAN_BO }

    data class KetQuaTruyCap(val giaTri: String, val trangThai: TrangThaiTruyCap, val mucBoQua: List<MucBoQua>)

    /**
     * Lọc `truyCapTruoc` xét TỪNG thành phần ngăn `:` (mỗi thành phần phải là component hợp lệ).
     * Rỗng/trắng/`"null"` giữ nguyên nghĩa cũ ([TrangThaiTruyCap.RONG_HOAC_NULL], giá trị nguyên văn).
     * Hỏng một phần: giữ các thành phần hợp lệ nối lại bằng `:`. Hỏng toàn bộ: [KetQuaTruyCap.giaTri] rỗng
     * nhưng trạng thái [TrangThaiTruyCap.HONG_TOAN_BO] phân biệt được với rỗng/`null` thật.
     */
    fun locTruyCap(tho: String?): KetQuaTruyCap {
        if (tho.isNullOrBlank() || tho == "null") {
            return KetQuaTruyCap(tho ?: "", TrangThaiTruyCap.RONG_HOAC_NULL, emptyList())
        }
        val phan = tho.split(":")
        val giu = phan.filter { thanhPhanHopLe(it) }
        val bo = phan.filterNot { thanhPhanHopLe(it) }.map { MucBoQua("truyCapTruoc", rutGon(it)) }
        return when {
            bo.isEmpty() -> KetQuaTruyCap(tho, TrangThaiTruyCap.HOP_LE, emptyList())
            giu.isEmpty() -> KetQuaTruyCap("", TrangThaiTruyCap.HONG_TOAN_BO, bo)
            else -> KetQuaTruyCap(giu.joinToString(":"), TrangThaiTruyCap.HONG_MOT_PHAN, bo)
        }
    }

    /** Lọc một trường thành phần Home: hợp lệ giữ nguyên, rỗng/trắng giữ rỗng, còn lại thành rỗng + mục bỏ qua. */
    fun locThanhPhanHome(truong: String, tho: String): Pair<String, List<MucBoQua>> = when {
        tho.isBlank() -> "" to emptyList()
        thanhPhanHopLe(tho) -> tho to emptyList()
        else -> "" to listOf(MucBoQua(truong, rutGon(tho)))
    }

    data class KetQuaLocSaoLuu(
        val banSaoLuu: BanSaoLuu,
        val mucBoQua: List<MucBoQua>,
        val trangThaiTruyCap: TrangThaiTruyCap,
    )

    /**
     * Lọc thuần một bản sao lưu: `daTatBoiApp`/`daTatTruoc`/`goiTruoc` chỉ giữ tên gói hợp lệ,
     * `homeTruoc`/`homeGocDaTat` chỉ giữ thành phần hợp lệ hoặc rỗng, `truyCapTruoc` xét từng thành phần.
     * Trường khác (khoa/ten/ip/DNS/getprop/cờ) giữ nguyên. KHÔNG gọi từ `tuJson`/`khoiPhuc` ở nhịp 1A.
     */
    fun locBanSaoLuu(sl: BanSaoLuu): KetQuaLocSaoLuu {
        val bo = mutableListOf<MucBoQua>()
        fun goi(truong: String, ds: Collection<String>): List<String> =
            locDanhSachGoi(truong, ds.toList()).also { bo += it.second }.first
        val daTatBoiApp = goi("daTatBoiApp", sl.daTatBoiApp)
        val daTatTruoc = goi("daTatTruoc", sl.daTatTruoc)
        val goiTruoc = goi("goiTruoc", sl.goiTruoc)
        val (homeTruoc, _) = locThanhPhanHome("homeTruoc", sl.homeTruoc).also { bo += it.second }
        val (homeGocDaTat, _) = locThanhPhanHome("homeGocDaTat", sl.homeGocDaTat).also { bo += it.second }
        val tc = locTruyCap(sl.truyCapTruoc).also { bo += it.mucBoQua }
        return KetQuaLocSaoLuu(
            banSaoLuu = sl.copy(
                daTatTruoc = daTatTruoc.toSet(),
                homeTruoc = homeTruoc,
                truyCapTruoc = tc.giaTri,
                goiTruoc = goiTruoc,
                daTatBoiApp = daTatBoiApp.toCollection(linkedSetOf()),
                homeGocDaTat = homeGocDaTat,
            ),
            mucBoQua = bo,
            trangThaiTruyCap = tc.trangThai,
        )
    }

    private val SO_THAP_PHAN_KHONG_AM = Regex("""^\d+(\.\d+)?$""")
    private val SO_NGUYEN = Regex("""^-?\d+$""")

    /**
     * Miền giá trị ghi theo khoá cài đặt nhanh (hàm thuần, chưa nối `CaiDatTv.dat` — nhịp 1B).
     * `null` = xoá khoá (mặc định hãng) luôn hợp lệ. Khoá ngoài [CaiDatNhanh.TAT_CA] không hợp lệ.
     * - 3 khoá hiệu ứng: số thập phân không âm (`0`, `0.5`, `1`).
     * - `attentive_timeout`: số nguyên >= -1 (`-1`/`0` = không tự tắt), cấm thập phân, cấm âm < -1.
     * - `screen_off_timeout`: số nguyên dương, chặn `0`.
     * - `sound_effects_enabled`: chỉ `0` hoặc `1`.
     */
    fun giaTriHopLe(khoa: CaiDatNhanh.Khoa, gt: String?): Boolean {
        if (gt == null) return khoa in CaiDatNhanh.TAT_CA
        return when (khoa) {
            in CaiDatNhanh.HIEU_UNG -> SO_THAP_PHAN_KHONG_AM.matches(gt)
            CaiDatNhanh.TU_TAT -> SO_NGUYEN.matches(gt) && (gt.toLongOrNull()?.let { it >= -1 } ?: false)
            CaiDatNhanh.MAN_CHO -> SO_NGUYEN.matches(gt) && (gt.toLongOrNull()?.let { it > 0 } ?: false)
            CaiDatNhanh.TIENG_BAM -> gt == "0" || gt == "1"
            else -> false
        }
    }

    private val DUONG_THEME = Regex("^[A-Za-z0-9._/-]+$")

    /**
     * Đường file theme tương đối an toàn cho `ghiFileTheme` (hàm thuần, chưa nối caller — nhịp 1B):
     * chỉ chữ/số/`._/-`, cấm `..`, cấm bắt đầu `/`, cấm `//`, cấm đoạn `.`/rỗng, cấm nháy/khoảng trắng/ký tự shell.
     * Caller thật: `config.json`, `wallpaper.jpg`, `wallpapers/<tên>` (assets theme/phong-canh),
     * `kenh-<slug>.jpg` (ảnh kênh VTVgo), `kenh-o<số>.jpg` (KenhNhanh.tenAnh), `theme_revision`.
     */
    fun duongThemeHopLe(ten: String): Boolean =
        ten.isNotEmpty() && DUONG_THEME.matches(ten) && !ten.contains("..") &&
            !ten.startsWith("/") && !ten.contains("//") &&
            ten.split("/").none { it.isEmpty() || it == "." }

    /**
     * IP cho trường `ip` của kịch bản khôi phục máy tính (hàm thuần, chưa nối `KichBanKhoiPhuc.tao` — nhịp 2):
     * IPv4 bốn octet 0–255 (không số 0 dẫn đầu thừa), tuỳ chọn `:cổng` 1–65535 như dạng `adb connect` hiện dùng.
     * Tên máy/IPv6 không nhận ở đây; nhịp 2 phải đối chiếu giá trị `ip` thật trước khi áp.
     */
    fun ipHopLe(ip: String): Boolean {
        val phan = ip.split(":")
        if (phan.size > 2) return false
        if (phan.size == 2) {
            val cong = phan[1]
            if (cong.isEmpty() || cong.any { !it.isDigit() } || (cong.length > 1 && cong.startsWith("0"))) return false
            val so = cong.toIntOrNull() ?: return false
            if (so !in 1..65535) return false
        }
        val octet = phan[0].split(".")
        if (octet.size != 4) return false
        return octet.all { o ->
            o.isNotEmpty() && o.length <= 3 && o.all { it.isDigit() } &&
                !(o.length > 1 && o.startsWith("0")) && (o.toIntOrNull()?.let { it in 0..255 } ?: false)
        }
    }

    /** Mode DNS riêng đúng 3 giá trị của Android (hàm thuần, chưa nối kịch bản/`datDnsTho` — nhịp 2). */
    fun modeDnsHopLe(mode: String): Boolean = mode in setOf("off", "opportunistic", "hostname")
}
