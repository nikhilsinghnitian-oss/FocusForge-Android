# FocusForge — Feature status 0.2.0

| Area | Status | Notes |
|---|---|---|
| Native Compose shell/navigation | Implemented | Home, Focus, Block, Planner, Insights, More |
| Focus timer and local history | Implemented | Presets, pause/resume/stop, Room persistence |
| Background completion fallback | Implemented | WorkManager; Android may defer work |
| Screen-time analytics | Implemented | UsageStatsManager; Usage Access required |
| Selected-app blocking | Implemented | User-authorized AccessibilityService foreground-package overlay |
| Per-app daily allowance | Implemented | UsageStatsManager totals; device validation pending |
| Recurring block schedules | Implemented | Daily schedule with overnight-window support |
| Strict Mode | Implemented | Persisted, time-limited commitment; not uninstall/force-stop proof |
| Website/domain filtering | Implemented | Local DNS-only IPv4 VPN, exact/subdomain matching |
| Reels/Shorts path filtering | Not implemented | DNS cannot distinguish encrypted URL paths |
| Study planner | Basic | Local task CRUD, subjects and due dates |
| XP/levels/streaks | Implemented | Awarded on completed focus sessions |
| Offline productivity coach | Implemented | Uses local aggregate progress |
| Remote AI coach | Implemented in source | Supabase Auth, Keystore-encrypted session, aggregate-only Edge Function request; credentials and deployment required |
| Community authentication | Not implemented | Separate from coach authentication |
| Multiplayer rooms/realtime presence | Not implemented | Cloud schema only |
| Leaderboards/server-validated XP | Not implemented | Client/backend integration pending |
| Play Billing | Not implemented | Pending |
| Music/themes | Not implemented | Pending |
| APK/device validation | Pending | No Android SDK or Gradle 9.6.0 in this execution environment |

## Blocking limitations

AccessibilityService is user controlled and can be disabled, force-stopped or uninstalled. Strict Mode provides commitment friction, not device-owner/kiosk enforcement. OEM background restrictions may affect enforcement timing.

The VPN is DNS-only: it does not proxy all device traffic or inspect HTTPS pages. DNS-over-HTTPS, DNS-over-TLS, IPv6, hard-coded IPs, browser secure DNS and app-specific resolver implementations may bypass it.

## Validation performed

- `BlockingRules.kt` compiled independently with `kotlinc`.
- Seven policy/domain smoke assertions passed.
- SQLite schema DDL smoke test passed.
- Android manifest XML parsed successfully.
- Full Android Gradle tests, APK assembly and physical-device Accessibility/VPN tests were not run: this environment lacks the Android SDK and Gradle 9.6.0 distribution.
