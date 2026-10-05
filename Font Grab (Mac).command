#!/bin/bash
# Font Grab for macOS - just double-click this file.
cd "$(dirname "$0")" || exit 1

echo
echo " ============================================"
echo "   FONT GRAB"
echo "   Copy fonts out of Adobe Fonts and macOS"
echo " ============================================"
echo

if [ ! -f fontgrab.py ]; then
    echo " PROBLEM: the file \"fontgrab.py\" is not next to this file."
    echo " Keep everything from the download together in one folder,"
    echo " then double-click this file again."
    echo
    read -n 1 -s -r -p " Press any key to close."
    exit 1
fi

# On a Mac that has never used developer tools, running python3 makes macOS
# show an "install the command line developer tools" window.
if ! python3 -c "import sys; sys.exit(0 if sys.version_info[:2] >= (3, 8) else 1)" 2>/dev/null; then
    echo " Font Grab needs Python, which is part of Apple's free"
    echo " \"Command Line Developer Tools\". This is a one-time setup."
    echo
    echo "   1. A window from macOS should have appeared. Click \"Install\"."
    echo "      (No window? Run this in Terminal:  xcode-select --install)"
    echo "   2. Wait for it to finish. It can take 5-10 minutes."
    echo "   3. Double-click \"Font Grab (Mac).command\" again."
    echo
    read -n 1 -s -r -p " Press any key to close."
    exit 1
fi

python3 fontgrab.py "$@"
echo
read -n 1 -s -r -p " Font Grab has closed. Press any key to close this window."
echo
