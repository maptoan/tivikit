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
            // Chỉ hai group lấy từ JitPack (libadb-android, jsch ở app/build.gradle.kts); group khác không
            // được JitPack phục vụ, tránh dependency lạ trùng tên chen vào (G12 nhịp S).
            content {
                includeGroup("com.github.MuntashirAkon")
                includeGroup("com.github.mwiede")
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
