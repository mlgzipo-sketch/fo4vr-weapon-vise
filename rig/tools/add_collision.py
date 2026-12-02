#!/usr/bin/env python3
"""Give the mannequin model a collision, so it can be built, selected and scrapped in the workshop.

  add_collision.py <Mannequin.nif> <donor.nif> <out.nif>

The donor is a vanilla static with a simple collision (Dlc05WrhsPost02.nif from DLCworkshop02 - Main.ba2: a box
about 19 x 19 x 111 units standing on its origin). Its bhkNPCollisionObject + bhkPhysicsSystem and BSXFlags are
appended to the mannequin and hung on its root node. FO4 NIF (20.2.0.7, BS 130) only.
"""
import struct
import sys


def parse(b):
    o = b.index(b'\n') + 1
    head_start = 0
    ver, = struct.unpack_from('<I', b, o); o += 4
    o += 1  # endian
    user, nblocks, bsver = struct.unpack_from('<III', b, o); o += 12
    meta_start = o
    for _ in range(4 if bsver >= 103 else 3):
        o += 1 + b[o]
    meta = b[meta_start:o]
    nt, = struct.unpack_from('<H', b, o); o += 2
    types = []
    for _ in range(nt):
        l, = struct.unpack_from('<I', b, o); o += 4
        types.append(b[o:o + l].decode()); o += l
    bt = list(struct.unpack_from('<%dH' % nblocks, b, o)); o += 2 * nblocks
    sizes = struct.unpack_from('<%dI' % nblocks, b, o); o += 4 * nblocks
    ns, maxl = struct.unpack_from('<II', b, o); o += 8
    strings = []
    for _ in range(ns):
        l, = struct.unpack_from('<I', b, o); o += 4
        strings.append(b[o:o + l]); o += l
    ng, = struct.unpack_from('<I', b, o); o += 4
    groups = b[o:o + 4 * ng]; o += 4 * ng
    blocks = []
    for i in range(nblocks):
        blocks.append([types[bt[i]], b[o:o + sizes[i]]]); o += sizes[i]
    footer = b[o:]
    return dict(types=types, prefix=b[:b.index(b'\n') + 1], ver=ver, user=user, bsver=bsver, meta=meta, blocks=blocks,
                strings=strings, groups=(ng, groups), footer=footer)


def write(n):
    types = list(n.get('types', []))
    for t, _ in n['blocks']:
        if t not in types:
            types.append(t)
    out = bytearray(n['prefix'])
    out += struct.pack('<I', n['ver']) + b'\x01' + struct.pack('<III', n['user'], len(n['blocks']), n['bsver'])
    out += n['meta']
    out += struct.pack('<H', len(types))
    for t in types:
        out += struct.pack('<I', len(t)) + t.encode()
    out += struct.pack('<%dH' % len(n['blocks']), *[types.index(t) for t, _ in n['blocks']])
    out += struct.pack('<%dI' % len(n['blocks']), *[len(d) for _, d in n['blocks']])
    out += struct.pack('<II', len(n['strings']), max([len(s) for s in n['strings']] + [0]))
    for s in n['strings']:
        out += struct.pack('<I', len(s)) + s
    out += struct.pack('<I', n['groups'][0]) + n['groups'][1]
    for _, d in n['blocks']:
        out += d
    # footer: roots
    out += struct.pack('<Ii', 1, 0)
    return bytes(out)


def main(src, donor, dst):
    m = parse(open(src, 'rb').read())
    d = parse(open(donor, 'rb').read())
    assert m['blocks'][0][0] in ('NiNode', 'BSFadeNode'), m['blocks'][0][0]
    phys = next(x for t, x in d['blocks'] if t == 'bhkPhysicsSystem')
    bsx_value = next(struct.unpack_from('<I', x, 4)[0] for t, x in d['blocks'] if t == 'BSXFlags')
    i_col = len(m['blocks'])
    i_phys = i_col + 1
    i_bsx = i_col + 2
    if b'BSX' not in m['strings']:
        m['strings'].append(b'BSX')
    s_bsx = m['strings'].index(b'BSX')
    m['blocks'].append(['bhkNPCollisionObject', struct.pack('<iHiI', 0, 0x80, i_phys, 0)])
    m['blocks'].append(['bhkPhysicsSystem', phys])
    m['blocks'].append(['BSXFlags', struct.pack('<iI', s_bsx, bsx_value)])
    # root: name, extra data list (+BSX), controller, flags, transform, collision (-> the new object), children..
    root = bytearray(m['blocks'][0][1])
    ne, = struct.unpack_from('<I', root, 4)
    extras = list(struct.unpack_from('<%di' % ne, root, 8))
    rest = root[8 + 4 * ne:]
    root = bytearray(root[:4]) + struct.pack('<I', ne + 1) + struct.pack('<%di' % (ne + 1), *(extras + [i_bsx])) + rest
    o = 8 + 4 * (ne + 1) + 4 + 4 + 12 + 36 + 4   # controller, flags, translate, rotate, scale
    struct.pack_into('<i', root, o, i_col)
    m['blocks'][0][1] = bytes(root)
    open(dst, 'wb').write(write(m))
    print('wrote', dst, len(m['blocks']), 'blocks')


if __name__ == '__main__':
    main(*sys.argv[1:4])
