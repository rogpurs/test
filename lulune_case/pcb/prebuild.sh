#!/bin/sh
# 基板を作る → 先に配線しておく線 → GND のつなぎ → 残りの先配線（EasyEDA の自動配線がつなぎ損ねるもの）
set -e
cd "$(dirname "$0")"
python3 build_pcb.py place 2>&1 | grep -v leak | grep "saved\|置けない"
python3 route_extra.py BTN_E PROX_E +3V3 TOUCH_BTN 2>&1 | grep -v leak
python3 gnd_tie.py 2>&1 | grep -v leak
python3 route_extra.py VBUS NFC_SW_G BST_FB BST_IN NFC_PWR USB_DP USB_DN LED_R IO9 NFC_TXD_M 2>&1 | grep -v leak
