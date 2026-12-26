[app]

title = Drone Control

package.name = dronecontrol
package.domain = org.saadat

source.dir = .
source.include_exts = py,kv,png,jpg,wav

version = 1.0

requirements = python3,kivy,plyer

orientation = all

fullscreen = 0

android.permissions = INTERNET,ACCESS_NETWORK_STATE,ACCESS_WIFI_STATE

android.api = 35
android.minapi = 23

android.archs = arm64-v8a, armeabi-v7a

[buildozer]

log_level = 2
warn_on_root = 1
