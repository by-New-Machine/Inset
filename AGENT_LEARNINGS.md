# Test environment

## When launching Chromium for offline browser tests on macOS
Use a disposable browser profile and a mock keychain together.
Evidence: A temporary user directory alone leaves Chromium free to request the login keychain. The launch regression fails without the mock-keychain switch.
Enforced by: `tests/test_process.py` in `test_browser_uses_disposable_keychain_and_profile`.
