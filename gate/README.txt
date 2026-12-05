Shado Tech 1.9.55 - gate + screenshots, one run

WHAT IT DOES
  1. Gets the installer (public release URL, or -ExePath if it is already on the machine).
  2. Checks its size and sha256, and prints certutil's own hash.
  3. Launches it, waits for it to unpack, and finds payload\runtime\python.exe.
  4. Runs gate_update_check.py with the app's own interpreter: embedded owner key,
     a test keypair accepted, the owner key refusing a foreign signature, a tampered
     manifest refused, installer size+sha256 matching, a wrong sha256 refused.
  5. Drives the open window over the DevTools port (no desktop needed) and saves the
     screenshots listed in steps.json, Arabic first then English.
  6. Writes gate.log and shots\report.txt, and lists the PNGs.

HOW TO RUN
  Double-click ShadoTechGate.cmd
  or: powershell -NoProfile -ExecutionPolicy Bypass -File run.ps1
  options: -Out <folder>  -CdpPort 9222  -NoCapture  -ExePath <path to exe>

WHAT YOU GET
  %TEMP%\shado-gate\gate.log          the full run, one line per step
  %TEMP%\shado-gate\shots\*.png       the screens
  %TEMP%\shado-gate\shots\report.txt  OK/FAIL for every step of the capture

NOTES
  - The capture opens a DevTools port on 127.0.0.1 only, for this run, and only
    because the window has to be read without a visible desktop. Nothing in the
    program is modified. Use -NoCapture to skip it.
  - The data typed into the app is invented (see steps.json). Nothing real.
  - If a step fails, report.txt names it; fixing a selector means editing steps.json,
    not the script.
