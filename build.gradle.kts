plugins {
    id("com.android.application") version "8.7.2" apply false
    id("org.jetbrains.kotlin.android") version "2.0.21" apply false
    id("org.jetbrains.kotlin.plugin.compose") version "2.0.21" apply false
}

// Đợt 1 khép G1: fail-fast đóng gói release khi thiếu khoá ký. Một móc duy nhất ở gốc: task graph có
// task đóng gói release (assemble/bundle/package/install *Release, gồm flavor kenh assembleO1Release…
// và aggregate chứa chúng như build/assemble) mà ky.properties không tồn tại/thiếu trường thì dừng
// trước khi task nào chạy, không sinh APK ký debug/unsigned. testReleaseUnitTest, build debug và
// fork test/debug không khoá không bị chặn; ./gradlew build không khoá fail là hành vi có chủ đích.
gradle.taskGraph.whenReady {
    val mauDongGoi = Regex("^(assemble|bundle|package|install).*Release$")
    val dongGoi = allTasks.filter { mauDongGoi.matches(it.name) }
    if (dongGoi.isNotEmpty()) {
        val kyFile = rootProject.file("ky.properties")
        if (!kyFile.exists()) {
            throw GradleException(
                "Thiếu ky.properties (khoá ký) nên không đóng gói release được: " +
                    dongGoi.joinToString(", ") { it.path } +
                    ". Bản ký chính thức chỉ dựng qua workflow Phát hành (environment phat-hanh); " +
                    "không khoá thì chỉ chạy unit test/build debug."
            )
        }
        val ky = java.util.Properties().apply { kyFile.inputStream().use { load(it) } }
        val thieu = listOf("storeFile", "storePassword", "keyAlias", "keyPassword")
            .filter { ky.getProperty(it).isNullOrBlank() }
        if (thieu.isNotEmpty()) {
            throw GradleException("ky.properties thiếu trường: " + thieu.joinToString(", "))
        }
        val store = ky.getProperty("storeFile")
        val storeFile = if (java.io.File(store).isAbsolute) java.io.File(store) else rootProject.file(store)
        if (!storeFile.exists()) {
            throw GradleException("ky.properties: storeFile không tồn tại: $store")
        }
    }
}
