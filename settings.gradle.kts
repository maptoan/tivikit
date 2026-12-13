pluginManagement {
    repositories {
        google()
        maven("https://maven-central.storage-download.googleapis.com/maven2/")
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        maven("https://maven-central.storage-download.googleapis.com/maven2/")
        mavenCentral()
        maven("https://jitpack.io") {
            // Hai group + một module bắc cầu lấy từ JitPack (libadb-android, jsch ở app/build.gradle.kts;
            // spake2-android là dependency bắc cầu bắt buộc của libadb-android, module con nên group mang
            // tên repo spake2-java); tọa độ khác không được JitPack phục vụ, tránh dependency lạ trùng tên
            // chen vào (G12 nhịp S, phương án A Saint duyệt 13/12/2026).
            content {
                includeGroup("com.github.MuntashirAkon")
                includeGroup("com.github.mwiede")
                includeModule("com.github.MuntashirAkon.spake2-java", "spake2-android")
            }
        }
    }
}
rootProject.name = "tv-sach"
include(":app")
include(":khoa")
include(":kenh")
include(":hengio")
include(":cast")
include(":mapvoice")
include(":teleremote")
include(":go")
include(":launcher")
include(":trentv")
include(":iptv")
