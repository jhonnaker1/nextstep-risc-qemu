#!/usr/bin/env python3
"""Bridge QEMU pipe chardevs to plain files.
   serial:  cmd.txt  -> con.in   (typed into ttya)     con.out -> console.log
   monitor: mon.txt  -> mon.in   (QEMU monitor input)  mon.out -> monitor.log
"""
import os, time, select
d = os.path.dirname(os.path.abspath(__file__))
P = lambda n: os.path.join(d, n)
chans = []
for src, fin, fout, log, delay in (('cmd.txt', 'con.in', 'con.out', 'console.log', 0.02),
                                   ('mon.txt', 'mon.in', 'mon.out', 'monitor.log', 0.0)):
    if not os.path.exists(P(fin)):
        continue
    open(P(src), 'a').close()
    chans.append(dict(src=P(src), pos=os.path.getsize(P(src)), delay=delay,
                      fin=os.open(P(fin), os.O_RDWR), fout=os.open(P(fout), os.O_RDWR),
                      log=open(P(log), 'ab', buffering=0)))
while True:
    r, _, _ = select.select([c['fout'] for c in chans], [], [], 0.1)
    for c in chans:
        if c['fout'] in r:
            data = os.read(c['fout'], 65536)
            if data:
                c['log'].write(data)
        size = os.path.getsize(c['src'])
        if size > c['pos']:
            with open(c['src'], 'rb') as f:
                f.seek(c['pos']); data = f.read()
            c['pos'] = size
            if c['delay']:
                for b in data:
                    os.write(c['fin'], bytes([b])); time.sleep(c['delay'])
            else:
                os.write(c['fin'], data)
