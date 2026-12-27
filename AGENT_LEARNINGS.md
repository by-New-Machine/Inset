# Test environment

## When launching Chromium for offline browser tests on macOS
Use a disposable browser profile and a mock keychain together.
Evidence: A temporary user directory alone leaves Chromium free to request the login keychain. The launch regression fails without the mock-keychain switch.
Enforced by: `tests/test_process.py` in `test_browser_uses_disposable_keychain_and_profile`.

## When testing chart labels after a resize
Measure visible labels after the SVG viewBox matches the narrow width. Include wide y-axis numbers and a long final caption.
Evidence: The first x-axis label disappeared at 260 px. A stale viewBox let the same test pass at the previous width.
Enforced by: `checkPlots` in `tests/browser_smoke.mjs` checks the 232 px viewBox and an 8 px gap between labels.
