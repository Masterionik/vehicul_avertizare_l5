# Phase 2.6 · Repository and deployment readiness

28 December 2026 · `feature/avs-finalization` · baseline `774a284` · submission target 4 January 2027

**Ready for the local SIMULATED demonstration. Physical acceptance remains blocked.** See the [academic index](INDEX.md) and [walkthrough](DEMO_SCRIPT.md). No external PDF, DOCX, PPT or PPTX was present in the checkout. No substitute was generated.

## Reviewed changes and commits

| Local commit | Files and decisions |
| --- | --- |
| `e77e138` | Reviewed PIANO.md replacement of old task history, retained existing non-executable modes on scripts/install-service.sh, scripts/kiosk.sh and scripts/ui_screenshots.py. Added local editor, environment, cache and temporary exclusions to .gitignore |
| `1f88324` | Preserved tests/test_system.py checks for both GPIO availability outcomes and isolated diagnostic timing |
| `f433160` | Preserved web/static/web/css/app.css, web/templates/web/base.html and tests/test_web.py changes. Six legacy dashboard PNGs under docs/screenshots cover clear and recovered at 800×480 plus danger and offline at both 800×480 and 390×844. README uses the later Phase 2.5 evidence |
| `da7eaab` | Updated .env.example to safe simulation defaults. Created [installation](INSTALLATION_GUIDE.md), [execution profiles](RUN_PROFILES.md) and [troubleshooting](TROUBLESHOOTING.md) guides |
| `2721f44` | Updated HARDWARE_INTEGRATION.md, GPIO_PIN_MAPPING.md, BREADBOARD_ACCEPTANCE_CHECKLIST.md and RADIO_IMPLEMENTATION.md. Created [radio configuration guide](RADIO_CONFIGURATION_GUIDE.md). Added supersession notices to DOCKER.md, architecture.md, hardware.md, meshtastic_setup_guide.md, setup_guide.md and testing.md under docs |
| `a2871a4` | Rewrote README.md, created docs/INDEX.md and corrected two summary counts in docs/rte_api.md. The existing 32 public definitions, 32 function tables and test assertion agree. AGENTS.md still describes an earlier 26/27 baseline. No RTE implementation, function table or test changed |

This report is the final documentation commit. Resolve its own hash with `git log -1 --format=%h -- docs/PHASE_2_6_REPORT.md`. No other changes pending at handoff. The local .env, .venv, data, caches and .vscode remain outside Git. No push, merge, history rewrite, package installation or service activation.

## Verification

The host reported Raspberry Pi 5 Model B Rev 1.0, Debian 13 aarch64, dialout and gpio membership and both expected USB by-id symlinks. No serial session was opened. Existing venv versions were Python 3.13.5, Django 5.2.20, pyserial 3.5, meshtastic 2.7.11, whitenoise 6.12.0 and lgpio 0.2.2.0. Node 24.22.3 came from the existing VS Code server installation and was added to the test process PATH only.

Use [the test environment](INSTALLATION_GUIDE.md#automated-checks) with MCD_SIMULATE=1, MCD_HW_TESTS=0 and DJANGO_DEBUG=1. Unset MCD_GPIO_ENABLED and MCD_RADIO_SIMULATE. The initial Django run inherited the demo radio override, masking missing-device and ambiguity cases (four failures). Node was also absent from PATH. Correcting the environment yielded two green full runs without changing those tests.

| Command or inspection | Result |
| --- | --- |
| `python -m mcd.test` | 79 discovered, 75 passed, four physical skips |
| `python -m rte.test` | 81 passed. Non-fatal swigvarlink deprecation warning |
| `python manage.py test -v 2` | 510 discovered, 505 passed, five skips (four physical checks and one requiring non-simulated sensors) |
| `python manage.py check` | Zero issues |
| `node --test tests/test*js` | Four files passed |
| `node --check` per file | 12 web scripts and four test files passed |
| [Profile A command](RUN_PROFILES.md) | HTTP 200 on /, /overview/, /simulation/ and app.css. State running, VALID 300 cm, SIMULATED output and both links simulated. Foreground server stopped |
| Configuration and shell checks | Six BCM values matched, validate_gpio passed. Tested profile flags with disconnected link constructors and no device opens. Bash syntax checked for installer, kiosk and guide snippets. Generated and sourced an example in a temporary directory |
| Documentation | Checked local Markdown paths and heading links, decoded all 60 PNGs and checked git diff whitespace |

The venv inherits system packages. `python -m pip check` reported unrelated missing dependencies for apt-listchanges and type stubs. AVS imports and tests passed. A fresh OS install, SSH forwarding, service, kiosk and physical profiles were reviewed only. Browser screenshots are prior evidence.

## Execution boundaries

| Profile | Status |
| --- | --- |
| A · all SIMULATED | Verified locally |
| B · physical USB, SIMULATED GPIO | Supported selection, untested combination on hardware |
| C · GPIO, SIMULATED radio links | Gated by electrical approval |
| D · one USB modem, GPIO disabled | Local protocol inspection only |
| E · two USB sessions, GPIO disabled | Prior USB VERIFIED for XIAO S3 and Wireless Paper. No new handshake |
| F · physical integration | PLANNED after acceptance. Dashboard RF sends remain blocked |

## Phase 3A handoff

Follow the [breadboard record](BREADBOARD_ACCEPTANCE_CHECKLIST.md) and stop at the first discrepancy.

1. With power isolated, obtain the assembly, actual sensor and buzzer model numbers, ratings, module diagrams and operator sign-off. Photograph wiring and check continuity, resistance, polarity, common ground and driver off bias.
2. With Pi inputs disconnected verify worst-case ECHO and vibration levels, including pulse peaks. Never apply 5 V directly. Verify buzzer transistor, diode and current limits before activation.
3. Check group access and compare gpiodetect pinctrl-rp1 with the PCS resolver. Confirm VIB2 presence and one owner. Leave radio boards disconnected.
4. After sign-off start C. Verify quiet startup, individual LED and buzzer expiry and cancellation, then each vibration input and impact response. Record physical observations independently of dashboard commands.
5. Collect 20 settled GPIO samples each at 50 and 100 cm. Record invalid count, spread and ±2 cm acceptance. Use sensor history when alert priority preempts a burst. Verify loss and recovery, stop and release. Return to A.
6. Defer radio and service acceptance to separate approval. Confirm band variants, antenna, region, preset, slot, primary name and private key match. RF BLOCKED persists until cleared. XBee serial and peer reception remain unverified. Service reboot, shutdown and touchscreen checks remain open.
