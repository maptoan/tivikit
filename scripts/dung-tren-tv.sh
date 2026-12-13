#!/usr/bin/env bash
# Dựng các lớp Java chạy trên tivi bằng app_process (module trentv/: tên + ảnh app, bài đang phát) rồi chép vào assets của
# TiviKit (tren-tv.jar). Không cài lên tivi: app đặt file vào /data/local/tmp khi cần (adb/TrenTv.kt).
set -euo pipefail
cd "$(dirname "$0")/.."
# JAVA_HOME: đã đặt thì giữ nguyên; chưa đặt mà JDK 17 Homebrew (macOS) có trên máy thì dùng như cũ;
# còn lại dùng java trong PATH. Thiếu Java 17 thì báo rõ thay vì để Gradle fail khó hiểu.
if [ -z "${JAVA_HOME:-}" ] && [ -d /opt/homebrew/opt/openjdk@17 ]; then
  export JAVA_HOME=/opt/homebrew/opt/openjdk@17
fi
java_bin="${JAVA_HOME:+$JAVA_HOME/bin/java}"
java_bin="${java_bin:-java}"
if [ ! -x "$java_bin" ] && ! command -v "$java_bin" >/dev/null 2>&1; then
  echo "Thiếu Java 17: đặt JAVA_HOME trỏ tới JDK 17 hoặc đưa java (JDK 17) vào PATH." >&2
  exit 1
fi
java_major=$("$java_bin" -version 2>&1 | sed -n 's/.*version "\([0-9][0-9]*\).*/\1/p' | head -n 1)
if [ -z "$java_major" ] || [ "$java_major" -lt 17 ]; then
  echo "Cần Java 17 trở lên (đang thấy bản ${java_major:-không rõ} từ $java_bin): đặt JAVA_HOME trỏ tới JDK 17." >&2
  exit 1
fi
./gradlew -q :trentv:testReleaseUnitTest :trentv:assembleRelease --console=plain
cp trentv/build/outputs/apk/release/trentv-release.apk app/src/main/assets/tren-tv.jar
echo "Xong: tren-tv.jar $(du -h app/src/main/assets/tren-tv.jar | cut -f1)"
