# Kiến trúc Hệ thống & Phân tích Module MTVkit

Tài liệu này mô tả chi tiết kiến trúc tổng thể, mô hình giao tiếp liên tiến trình (IPC), các giao thức mạng và trách nhiệm của từng module trong dự án **MTVkit**.

---

## 1. Mô hình Kiến trúc Tổng thể

MTVkit được thiết kế theo kiến trúc **Bộ điều khiển Trung tâm (Controller)** kết hợp **Dịch vụ Tiện ích Nhúng (Embedded Helpers)**:

```mermaid
flowchart TD
    subgraph Client ["Thiết bị Điều khiển (Điện thoại Android / TV Box chạy Local)"]
        App[":app (vn.tivikit)"]
        UI["Giao diện Jetpack Compose\n(Quản lý TV, Launcher, Remote, Khoá)"]
        AdbEngine["ADB Engine\n(libadb-android + Conscrypt TLS 1.3)"]
        ScrcpyClient["Scrcpy Client\n(H.264 Video Decoder + Touch Stream)"]
        LGClient["LG Client\n(WebSocket SSAP 3000/3001 TOFU + SSH TOFU)"]
        App --> UI
        UI --> AdbEngine
        UI --> ScrcpyClient
        UI --> LGClient
    end

    subgraph Network ["Kênh Truyền thông (Wi-Fi LAN)"]
        ADB_TCP["ADB qua TCP 5555 / Wireless Debugging (Mã 6 số)"]
        WS_SSH["LG SSAP (Port 3000/3001) / SSH (Port 22)"]
    end

    subgraph TargetTV ["Android TV / Google TV / Fire TV Cube"]
        Adblister["adbd (Daemon hệ thống Android)"]
        
        subgraph Helpers ["Các module tiện ích độc lập (Cài từ assets)"]
            Launcher[":launcher (MTVkit Launcher 1.5)\nKính mờ, D-pad, MediaSession"]
            HomeSach["tvhome.apk (Home sạch CleanYourTV)"]
            Khoa[":khoa (Khoá trẻ em)\nOverlay FLAG_SECURE, OTP RFC 6238"]
            HenGio[":hengio (Hẹn giờ & Auto Reboot)"]
            Cast[":cast (Cast SmartTube DIAL Receiver)"]
            MapVoice[":mapvoice (Chuyển hướng giọng nói Remote)"]
            IPTV[":iptv (Trình phát M3U Media3)"]
            Kenh[":kenh (Kênh nhanh 1..6)"]
            Tele[":teleremote (Bot Telegram TV)"]
            Go[":go (Bộ gõ tiếng Việt TV)"]
        end

        subgraph Headless ["Công cụ không cài đặt"]
            TrenTV["tren-tv.jar\n(app_process: tên + ảnh app)"]
        end
    end

    AdbEngine --> ADB_TCP
    ScrcpyClient --> ADB_TCP
    LGClient --> WS_SSH
    ADB_TCP --> Adblister
    Adblister --> Helpers
    Adblister --> Headless
```

---

## 2. Phân tích Chi tiết 11 Module Gradle

### 2.1. Module `:app` (Ứng dụng Điều khiển Trung tâm)
- **Tên gói:** `vn.tivikit`
- **Công nghệ:** Kotlin 2.0, Jetpack Compose, Coroutines/Flow, AndroidX WorkManager.
- **Nhiệm vụ chính:**
  - Giao diện người dùng trên điện thoại hoặc TV Box (thích ứng màn hình cảm ứng lẫn D-pad TV).
  - Quản lý vòng đời kết nối ADB qua TCP (`libadb-android`) và Wireless Debugging (ghép đôi TLS mã 6 số qua `AdbKeyPair` tạo bằng Bouncy Castle).
  - Quản lý dữ liệu mẫu thiết bị (`app/src/main/assets/du-lieu.json` với **537 mẫu TV** đồng bộ từ CleanYourTV).
  - Điều khiển màn hình thời gian thực qua kênh Scrcpy (nhúng `scrcpy-server.jar v5.0.1`).
  - Hỗ trợ điều khiển TV LG webOS qua giao thức WebSocket SSAP và SSH root tự động cài LG TV Vibehack.

### 2.2. Module `:launcher` (MTVkit Launcher 1.5)
- **Tên gói:** `vn.tivikit.launcher`
- **Nhiệm vụ chính:**
  - Giao diện Home màn hình lớn chuẩn TV (Leanback / TV Focus API).
  - Hiệu ứng kính mờ (Frosted glass) với Box Blur 3 lượt tách chiều ngang/dọc xấp xỉ Gauss (`LamMo.kt`, ảnh nền thu nhỏ 1/8) chạy mượt trên Android 8 đến 14.
  - Dock ứng dụng thông minh: Tự động phân tách app đã ghim và app mở gần đây thông qua `UsageStatsManager`.
  - Thẻ **Đang phát**: Bắt sóng `MediaSessionManager` để hiển thị bài nhạc/video đang phát của SmartTube/YouTube Music, hỗ trợ tạm dừng và phát tiếp trực tiếp từ remote.
  - Tích hợp Lịch âm Việt Nam (thuật toán Hồ Ngọc Đức), thời tiết Open-Meteo và Kinh Pháp Cú hàng ngày.

### 2.3. Module `:khoa` (Khóa Trẻ Em & Bảo mật Phụ huynh)
- **Tên gói:** `vn.tivikit.khoa`
- **Nhiệm vụ chính:**
  - Dịch vụ trợ năng (`KhoaDichVu`) chạy ngầm giám sát gói ứng dụng đang hiển thị trên cùng (`AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED`).
  - Tạo cửa sổ lớp phủ hệ thống (`WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY`) kèm cờ `FLAG_SECURE` để che màn hình khi đến giờ khóa hoặc khi mở app bị giới hạn.
  - Xác thực hai lớp: Mã OTP 6 số biến đổi mỗi 30 giây theo chuẩn **RFC 6238** (tương thích Google Authenticator) cùng 10 mã dự phòng 8 số băm muối SHA-256.
  - Cơ chế **Fail-closed**: Nếu dịch vụ trợ năng bị ngắt kết nối mà khóa đang bật, hệ thống tự động từ chối truy cập cho đến khi xác thực thành công.

### 2.4. Module `:cast` (Cast SmartTube DIAL Receiver)
- **Tên gói:** `vn.tivikit.cast`
- **Nhiệm vụ chính:**
  - Triển khai giao thức DIAL 1.7 (Discovery and Launch) qua HTTP SSDP multicast `239.255.255.250:1900`.
  - Giả lập máy chủ Lounge pairing của YouTube, cho phép ứng dụng YouTube trên iPhone/Android tìm thấy TV và truyền video sang SmartTube mà không cần mã TV thủ công.
  - Quản lý danh sách điện thoại đã ghép đôi, cấp quyền theo phiên (cho phép luôn, 24 giờ, hoặc chặn thiết bị lạ).

### 2.5. Module `:mapvoice` (Chuyển Hướng Giọng Nói Remote)
- **Tên gói:** `vn.tivikit.mapvoice`
- **Nhiệm vụ chính:**
  - Kết nối vào ADB nội bộ của chính TV (`127.0.0.1:5555`) để lắng nghe luồng logcat từ Trợ lý Google (`katniss_interactor_StreamingTextView`).
  - Bắt các khẩu lệnh tiếng Việt như *"mở nhạc piano"*, *"xem VTV3"* để chuyển hướng tự động mở bằng SmartTube hoặc các ứng dụng truyền hình (VTVgo, TV360, FPT Play, IPTV) thay vì mở YouTube gốc có quảng cáo.

### 2.6. Module `:hengio` (Hẹn Giờ Bật Tắt & Auto Reboot)
- **Tên gói:** `vn.tivikit.hengio`
- **Nhiệm vụ chính:**
  - Lập lịch bật/tắt TV và mở kênh truyền hình tự động bằng `AlarmManager`.
  - **Auto Reboot**: Tự động khởi động lại TV vào ban đêm (mặc định 04:00 sáng) khi TV đang tắt màn hình thông qua lệnh `reboot` gửi tới ADB loopback, giúp dọn dẹp RAM và giữ TV luôn mượt mà.

### 2.7. Module `:iptv` & `:kenh` (Trình Phát IPTV & Kênh Nhanh)
- **Tên gói:** `vn.tivikit.iptv` & `vn.tivikit.kenh*`
- **Nhiệm vụ chính:**
  - `:iptv`: Trình phát luồng video Media3 (ExoPlayer) tối ưu riêng cho TV, chỉ tải playlist M3U/M3U8 từ URL đã lưu (bản lưu trong thư mục riêng của app), không đọc bộ nhớ ngoài, không tự chuyển luồng dự phòng (chọn nguồn dự phòng là việc của `:mapvoice`).
  - `:kenh`: Các shortcut độc lập (tối đa 6 ô kênh) gán trực tiếp lên thanh Dock hoặc nút số remote để mở đài truyền hình yêu thích chỉ bằng 1 thao tác.

### 2.8. Module `:teleremote` (Bot Telegram Điều Khiển TV)
- **Tên gói:** `vn.tivikit.teleremote`
- **Nhiệm vụ chính:**
  - Chạy một Telegram Long-polling Bot trực tiếp trên TV, cho phép người dùng điều khiển TV từ bất kỳ đâu qua Telegram mà không cần mở cổng modem (NAT/Port Forwarding).
  - Hỗ trợ gửi tin nhắn lên màn hình TV, chụp ảnh màn hình, kiểm tra mạng, dọn RAM và hẹn giờ tắt từ xa.

### 2.9. Module `:go` & `:trentv` (Tiện Ích Nhập Liệu & Công Cụ Hệ Thống)
- **Module `:go` (`vn.tivikit.go`):** Bộ gõ trung gian không hiện bàn phím: MTVkit bật tạm nó, gửi chữ có dấu qua `ChuProvider` (chỉ nhận từ ADB), nó đưa chữ vào ô nhập đang chọn rồi trả bàn phím cũ của TV. Không phải bộ gõ Telex/VNI cho người dùng gõ bằng remote.
- **Module `:trentv` (`tren-tv.jar`):** Được biên dịch thành file DEX/JAR đóng gói sẵn trong assets. Khi app điều khiển cần lấy thông tin chi tiết (tên app chuẩn, icon bitmap chất lượng cao), nó đẩy file này vào `/data/local/tmp` và gọi qua `app_process / vn.tivikit.trentv.TenApp` để lấy tên + ảnh app tốc độ cao mà không cần cài thêm package nào vào Android (không đọc RAM).

---

## 3. Giao thức Kết nối & An toàn Hệ thống

### 3.1. ADB qua Wi-Fi
- **Port 5555:** Sử dụng cho các thiết bị Android TV truyền thống (Android 8 - 10) hoặc TV Box đã kích hoạt `setprop service.adb.tcp.port 5555`.
- **Wireless Debugging (Mã ghép đôi 6 số):** Dành cho Google TV đời mới (Android 11+). App sử dụng `AdbKeyPair` tạo khoá RSA-2048 động kết hợp giao thức mDNS để tự động quét cổng ngẫu nhiên và hoàn tất bắt tay TLS.

### 3.2. Cơ chế Canh gác (Watchdog) Bảo vệ TV
Khi người dùng thay đổi Launcher mặc định, MTVkit tự động thiết lập một tiến trình giám sát nền (`watchdog`) trong 3 phút trên TV:
1. Ghi kịch bản canh gác `/data/local/tmp/cleantv-gac.sh` kèm token (`cleantv-gac-token`) và hạn bảo vệ (`cleantv-gac-han`, 180 giây, gia hạn khi còn nối).
2. Nếu hết hạn mà điện thoại mất kết nối, hết pin hoặc TV gặp sự cố crash, tiến trình watchdog sẽ tự động khôi phục Launcher gốc của nhà sản xuất, đảm bảo TV không bao giờ bị rơi vào tình trạng màn hình đen hoặc mất launcher.

### 3.3. Kiến trúc Bảo mật Chiều sâu (5 lớp Defense-in-Depth)
1. **Cách ly IPC & Quyền chữ ký số nội bộ (`vn.tivikit.permission.NOI_BO`):**
   - 9 `ContentProvider` ở các module phụ kiểm UID người gọi: phần lớn chỉ nhận `SHELL_UID` (ADB), `root` hoặc chính UID của app; riêng `ChuProvider` (`:go`) chặt hơn, chỉ `SHELL_UID`/`root`; riêng `:teleremote` cho app phụ cùng khoá ký gọi 3 method báo tin (`xin-them-gio`, `sap-tat`, `auto-reboot` — chỉ làm bot nhắn chủ TV).
   - Các Activity điều phối nội bộ (`XacNhan`, `KhoaNgay`, `MoTuDong`, `PhatKenh`) gắn quyền `signature` dùng chung chứng chỉ MTVkit trong manifest; trong code, `XacNhan`/`KhoaNgay` kiểm `callingPackage` + `checkSignatures`, còn `MoTuDong`/`PhatKenh` kiểm `launchedFromPackage` + `checkSignatures` trên Android 14+ (SDK 34, bỏ qua gói `android`/`com.android.shell`).
2. **Bảo vệ luồng tải & Cập nhật OTA (`CapNhat.kt`, `TaiLink`):**
   - Tự cập nhật MTVkit tải qua `https://` (GitHub Releases), kiểm tra kích thước byte và mã băm SHA-256 trước khi cài. Kiểm khớp chữ ký số của APK tải về trước khi cài là cam kết **chưa làm** (gói G3 sẽ làm) — hiện chưa có bước này trong code.
   - `TaiLink` bắt buộc `https://` cho kho gợi ý `GoiY`, cấm tuyệt đối chuyển hướng hạ cấp `HTTPS → HTTP`, chặn DNS rebinding nội bộ và giới hạn dung lượng tải tối đa 1,5 GB.
3. **Chống SSRF nội bộ trên M3U & Map Voice:**
   - Lọc bỏ địa chỉ loopback (`127.0.0.0/8`, `::1`, dạng số nguyên/hex), `localhost`, link-local (`169.254.0.0/16`) và giao thức ngoài `http/https` khi đọc danh sách kênh M3U và khi kiểm tra luồng sống (vẫn hỗ trợ máy chủ NAS / `udpxy` mạng LAN gia đình).
4. **Ghim chứng chỉ lần đầu (TOFU) cho TV LG webOS:**
   - Lưu và đối chiếu dấu vân tay SHA-256 của chứng chỉ TLS cổng 3001 (`KetNoiLg.kt`) và khóa máy chủ SSH cổng 22 (`SshLg.kt`) trước khi gửi mật khẩu root. Lưu ý trạng thái hiện tại: kết nối SSAP thử `ws://` cổng 3000 (không mã hoá) trước, TV từ chối mới sang `wss://` cổng 3001 có ghim TOFU; bỏ đường `ws` chỉ dùng `wss` là cam kết **chưa làm** (gói G5 sẽ làm).
5. **Mã hoá dữ liệu nhạy cảm (`MaHoaKho.kt`):**
   - Mã hoá hạt giống TOTP Khoá trẻ em, Bot Token Telegram, `client-key` và mật khẩu SSH TV LG bằng **AES-256-GCM qua `AndroidKeyStore`** (khoá do hệ thống giữ; code không kiểm `isInsideSecureHardware`/StrongBox nên không khẳng định khoá nằm trong phần cứng bảo mật; IV ngẫu nhiên 12 byte, tự động nâng cấp từ dữ liệu cũ và duy trì `android:allowBackup="false"` trên toàn bộ 11 module).
