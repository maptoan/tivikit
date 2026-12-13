#!/usr/bin/env bash
# Dựng TiviKit Launcher (module launcher/) rồi chép vào assets của TiviKit (app cài nó lên tivi ở màn Quản lý launcher).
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
./gradlew -q :launcher:testReleaseUnitTest :launcher:assembleRelease --console=plain
cp launcher/build/outputs/apk/release/launcher-release.apk app/src/main/assets/tivikit-launcher.apk
echo "Xong: tivikit-launcher.apk $(du -h app/src/main/assets/tivikit-launcher.apk | cut -f1)"
