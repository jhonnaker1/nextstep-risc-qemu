#!/usr/bin/env python3
"""Type text on the emulated Sun keyboard via QEMU monitor sendkey: kbd.py 'text'  (\\r = Return)"""
import sys, os
keys = {' ': 'spc', '\r': 'ret', '\n': 'ret', '-': 'minus', '=': 'equal', '/': 'slash',
        '.': 'dot', ',': 'comma', ';': 'semicolon', "'": 'apostrophe', '\\': 'backslash',
        '_': 'shift-minus', '"': 'shift-apostrophe', ':': 'shift-semicolon', '?': 'shift-slash',
        '>': 'shift-dot', '<': 'shift-comma', '#': 'shift-3', '|': 'shift-backslash',
        '*': 'shift-8', '&': 'shift-7', '!': 'shift-1', '$': 'shift-4'}
out = []
for ch in sys.argv[1].encode().decode('unicode_escape'):
    if ch.isalpha():
        out.append(('shift-' if ch.isupper() else '') + ch.lower())
    elif ch.isdigit():
        out.append(ch)
    else:
        out.append(keys[ch])
import time
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mon.txt')
for k in out:
    with open(path, 'a') as f:      # one key at a time: the Sun keyboard drops fast input
        f.write(f'sendkey {k} 10\n')
    time.sleep(0.1)
