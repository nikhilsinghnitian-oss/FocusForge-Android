# FocusForge Android

Native Android digital-wellbeing, focus and study-planning app built with Kotlin and Jetpack Compose.

## Latest development source: 0.2.0

The complete Android Studio project is published on this branch as an XZ source archive split into ordered Base64 text parts under `source-v2/`. This is a transport workaround for the connected GitHub uploader; the resulting archive reconstructs the full `FocusForgeAndroid/` directory.

### Reconstruct the source

Requirements: Python 3.9+.

```bash
python3 scripts/reconstruct_source_v2.py
```

The script checks the archive checksum, validates member paths, and extracts `FocusForgeAndroid/`. Open that directory in Android Studio.

Archive: `FocusForgeAndroid-0.2.0.tar.xz`  
SHA-256: `18da73f6cfffb4963df9edb6caaf4552fda121d4178f9db09a19ea9f70f34d2d`

## 0.2.0 milestone

- Per-app daily allowances and recurring schedules, including overnight windows.
- Time-limited Strict Mode with a persisted expiry.
- DNS-only IPv4 website/domain filter using Android VpnService.
- Optional authenticated Supabase AI coach; only aggregate focus/task/streak counters are sent.
- Encrypted Supabase coach session using Android Keystore.
- Offline policy evaluation and updated Room schema.

## Important limitations

- Accessibility blocking is user-authorized and can be disabled, force-stopped or uninstalled. It is not a kiosk/device-owner lock.
- Website filtering is DNS-only. DoH, DoT, IPv6, hard-coded IPs, browser secure DNS and other resolver paths can bypass it. It does not inspect HTTPS content or URL paths, so Reels/Shorts path filtering is not implemented.
- Multiplayer rooms, realtime presence, leaderboards, Play Billing and advanced calendar planning remain unfinished.
- The source has not yet been built as an APK or tested on a physical device in this environment. Follow the project README and run the Android unit/device tests before relying on it.

## Toolchain

The project currently declares Android Gradle Plugin 9.5.0, Gradle 9.6.0, JDK 17+, compile/target SDK 36 and minimum SDK 26. Android Studio must download the declared Gradle plugins and dependencies.

## Branches

- `main`: initial repository setup, untouched by this milestone.
- `development`: active FocusForge development source and milestone updates.
