# FocusForge Android

Native Android digital-wellbeing and focus application built with Kotlin and Jetpack Compose.

## Source bundle

The complete project source is included on this branch as ordered base64 text chunks under `source/`. This is a transport workaround for the connected GitHub uploader; the reconstructed archive contains the original project files.

### Reconstruct the project

Requirements: Python 3.9+.

```bash
python3 scripts/reconstruct_source.py
```

The script rebuilds `FocusForgeAndroid.tar.gz` and extracts the `FocusForgeAndroid/` project directory.

Then open `FocusForgeAndroid/` in Android Studio and follow its README for SDK and Gradle setup.

## Project stack

- Kotlin
- Jetpack Compose / Material 3
- Room / SQLite
- Android UsageStatsManager and AccessibilityService
- Supabase backend scaffolding

## Branch

Development work is published on `development`. The `main` branch remains untouched by the source-bundle commit.

## Build verification

The source bundle is published, but an Android APK has not been built or verified in this environment. Build it locally in Android Studio before using it on a device.
