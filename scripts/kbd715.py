#!/usr/bin/env python3
"""Type text on the HP 715 keyboard via QEMU monitor sendkey (appends to monitor.cmd)."""
import sys, time, os
M = {' ': 'spc', '\n': 'ret', '\r': 'ret', '-': 'minus', '/': 'slash', '.': 'dot',
     '=': 'equal', ',': 'comma', ';': 'semicolon', "'": 'apostrophe', '\t': 'tab',
     '_': 'shift-minus', '>': 'shift-dot', '<': 'shift-comma', '|': 'shift-backslash',
     '"': 'shift-apostrophe', '*': 'shift-8', '&': 'shift-7', ':': 'shift-semicolon',
     '!': 'shift-1', '$': 'shift-4', '#': 'shift-3', '~': 'shift-grave_accent', '\\': 'backslash'}
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'monitor.cmd')
for ch in sys.argv[1].encode().decode('unicode_escape'):
    k = M.get(ch) or (('shift-' + ch.lower()) if ch.isupper() else ch)
    with open(path, 'a') as f:
        f.write(f'sendkey {k} 10\n')
    time.sleep(0.08)
