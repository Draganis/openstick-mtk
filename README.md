# OpenStick-MTK laboratory
Local research on the HiLAN UFI6735W_V1.1 USB LTE stick, MT6735/MT6737M (hardware code 0x335, DA code 0x6735).
Goal: independently boot Linux and diagnose hardware; no unverified firmware flashing.
Upstream MTKClient: f591dcffa90684ea6e6973c373dd06a8a0a5c640, checkout ~/opt/mtkclient, Python venv .venv.
Raw dumps and original logs remain in ~/opt/mtkclient/recovery-ufi; do not commit modem identifiers, credentials, or raw flash.
See docs/lab-notes.md for observations and patches/ for reproducible changes.
