# µReticulum bz2 decompressor
# Ported from pyflate (pfalcon) — BSD/GPLv2
#
# Compressing uses the native C module (bz2_fast) where there is one.
# Decompressing is done here (1.0.0-beta.173), up to the size a resource may be.

import io
import sys

_native = None

def _try_native():
    global _native
    mod = None
    try:
        if sys.platform == "esp32":
            import bz2_fast_xtensawin
            mod = bz2_fast_xtensawin
        elif sys.platform == "rp2":
            import bz2_fast_armv6m
            mod = bz2_fast_armv6m
        else:
            import bz2_fast
            mod = bz2_fast
    except ImportError:
        pass
    if mod is None:
        try:
            import bz2_fast
            mod = bz2_fast
        except ImportError:
            pass
    _native = mod

_try_native()

if _native:
    from .log import log, LOG_VERBOSE
    log("bz2: native C module loaded", LOG_VERBOSE)


class _Bitfield:
    __slots__ = ('f', 'bits', 'bitfield')

    def __init__(self, f):
        self.f = f
        self.bits = 0
        self.bitfield = 0

    def readbits(self, n):
        while self.bits < n:
            c = self.f.read(1)
            if not c:
                raise ValueError("bz2: unexpected end of data")
            self.bitfield = (self.bitfield << 8) | c[0]
            self.bits += 8
        self.bits -= n
        r = (self.bitfield >> self.bits) & ((1 << n) - 1)
        self.bitfield &= (1 << self.bits) - 1
        return r

    def align(self):
        skip = self.bits & 7
        if skip:
            self.readbits(skip)


class _HL:
    __slots__ = ('code', 'bits', 'symbol')

    def __init__(self, code, bits):
        self.code = code
        self.bits = bits
        self.symbol = 0

    def __lt__(self, other):
        if self.bits == other.bits:
            return self.code < other.code
        return self.bits < other.bits


class _HuffTable:
    def __init__(self, lengths):
        t = []
        for i in range(len(lengths)):
            if lengths[i]:
                t.append(_HL(i, lengths[i]))
        t.sort()
        self.table = t

    def populate(self):
        bits = -1
        symbol = -1
        for x in self.table:
            symbol += 1
            if x.bits != bits:
                symbol <<= (x.bits - bits)
                bits = x.bits
            x.symbol = symbol

        # Build fast lookup: {bit_length: {canonical_symbol: code}}
        self._by_bits = {}
        for x in self.table:
            d = self._by_bits.get(x.bits)
            if d is None:
                d = {}
                self._by_bits[x.bits] = d
            d[x.symbol] = x.code
        self._bit_lengths = sorted(self._by_bits.keys())


def _mtf(l, c):
    l.insert(0, l.pop(c))


def _bwt_reverse(data, end):
    n = len(data)
    if n == 0:
        return b""

    counts = [0] * 256
    for b in data:
        counts[b] += 1

    base = [0] * 256
    total = 0
    for i in range(256):
        base[i] = total
        total += counts[i]
    del counts

    pointers = [0] * n
    for i in range(n):
        s = data[i]
        pointers[base[s]] = i
        base[s] += 1
    del base

    out = bytearray(n)
    for i in range(n):
        end = pointers[end]
        out[i] = data[end]
    del pointers
    return out


MOST = 16384             # resource.MAX_RESOURCE_SIZE: nothing bigger is ever taken
BLOCK = 100000           # the smallest block bzip2 cuts at: less than that is one block


def decompress(data, most=MOST):
    """Decompress bz2-compressed bytes, `most` at most. Returns bytes.
    ValueError for anything else: bigger, cut short, or not bz2."""
    try:
        return _decompress_python(data, most)
    except ValueError:
        raise
    except Exception as e:                 # (junk can trip any step)
        raise ValueError("bz2: " + type(e).__name__)


def compress(data):
    """Compress bytes with bz2. Requires native C module. Returns bytes or None."""
    if _native and hasattr(_native, 'compress'):
        return _native.compress(data)
    return None


def _decompress_python(data, most):
    # Before the last step (runs of 4 to 259 written in 5 bytes), a text is at
    # most a quarter longer than itself.
    held = most + most // 4 + 8
    blocks = 0
    f = io.BytesIO(data)

    magic = f.read(2)
    if magic != b'BZ':
        raise ValueError("bz2: bad magic")

    b = _Bitfield(f)

    method = b.readbits(8)
    if method != 0x68:  # 'h'
        raise ValueError("bz2: unknown method")

    blocksize = b.readbits(8)
    if not (0x31 <= blocksize <= 0x39):  # '1'-'9'
        raise ValueError("bz2: unknown blocksize")

    output = bytearray()

    while True:
        blocktype = b.readbits(48)
        _crc = b.readbits(32)

        if blocktype == 0x314159265359:  # data block
            blocks += 1
            if blocks > 1 + most // BLOCK:
                raise ValueError("bz2: more blocks than that much text has")
            if b.readbits(1):
                raise ValueError("bz2: randomised not supported")

            pointer = b.readbits(24)

            # Read used character map
            used_map = b.readbits(16)
            used = []
            mask = 1 << 15
            while mask > 0:
                if used_map & mask:
                    bitmap = b.readbits(16)
                    bit = 1 << 15
                    while bit > 0:
                        used.append(bool(bitmap & bit))
                        bit >>= 1
                else:
                    for _ in range(16):
                        used.append(False)
                mask >>= 1

            # Read selectors
            n_groups = b.readbits(3)
            n_selectors = b.readbits(15)
            if not 2 <= n_groups <= 6 or not 1 <= n_selectors <= held // 50 + 2:
                raise ValueError("bz2: bad table count")

            mtf_groups = list(range(n_groups))
            selectors = []
            for _ in range(n_selectors):
                c = 0
                while b.readbits(1):
                    c += 1
                _mtf(mtf_groups, c)
                selectors.append(mtf_groups[0])

            # Read Huffman tables
            n_symbols = sum(used) + 2
            tables = []
            for _ in range(n_groups):
                length = b.readbits(5)
                lengths = []
                for _s in range(n_symbols):
                    while b.readbits(1):
                        length -= (b.readbits(1) * 2) - 1
                    if not 1 <= length <= 20:
                        raise ValueError("bz2: bad code length")
                    lengths.append(length)
                t = _HuffTable(lengths)
                t.populate()
                tables.append(t)

            # Decode block. The bits are read right here, not with calls: it's
            # most of the work, and a board does it in Python (see above).
            favourites = [i for i in range(256) if used[i]]
            steps = []
            for t in tables:
                # [(bits, {code: symbol})], and the longest code
                steps.append([(n, t._by_bits[n]) for n in t._bit_lengths])
            buf = bytearray()
            last = n_symbols - 1
            sel_ptr = left = repeat = repeat_power = 0
            have, field = b.bits, b.bitfield
            size = len(data)
            at = f.tell()
            step = None
            while True:
                if not left:
                    if sel_ptr >= n_selectors:
                        raise ValueError("bz2: selectors used up")
                    step = steps[selectors[sel_ptr]]
                    sel_ptr += 1
                    left = 50
                left -= 1
                for n, codes in step:
                    while have < n:
                        if at >= size:
                            raise ValueError("bz2: unexpected end of data")
                        field = (field << 8) | data[at]
                        at += 1
                        have += 8
                    r = codes.get(field >> (have - n))
                    if r is not None:
                        have -= n
                        field &= (1 << have) - 1
                        break
                else:
                    raise ValueError("bz2: huffman symbol not found")
                if r <= 1:
                    if not repeat:
                        repeat_power = 1
                    repeat += repeat_power << r
                    repeat_power <<= 1
                    if len(buf) + repeat > held:
                        raise ValueError("bz2: too big")
                    continue
                if repeat:
                    buf.extend(bytes((favourites[0],)) * repeat)
                    repeat = 0
                if r == last:
                    break
                c = favourites.pop(r - 1)
                favourites.insert(0, c)
                buf.append(c)
                if len(buf) > held:
                    raise ValueError("bz2: too big")
            b.bits, b.bitfield = have, field
            f.seek(at)

            # Inverse BWT
            if pointer >= len(buf):
                raise ValueError("bz2: bad pointer")
            import gc; gc.collect()
            decoded_block = _bwt_reverse(buf, pointer)
            del buf
            gc.collect()

            # Inverse RLE: after four the same, a count of how many more. What
            # lies between two such runs is copied in one go.
            n = len(decoded_block)
            i = start = same = 0
            prev = -1
            while i < n:
                v = decoded_block[i]
                i += 1
                if v != prev:
                    prev = v
                    same = 1
                    continue
                same += 1
                if same == 4:
                    if i >= n:
                        break
                    count = decoded_block[i]
                    if len(output) + i - start + count > most:
                        raise ValueError("bz2: too big")
                    output.extend(decoded_block[start:i])
                    output.extend(bytes((v,)) * count)
                    i += 1
                    start = i
                    prev = -1
            if len(output) + n - start > most:
                raise ValueError("bz2: too big")
            output.extend(decoded_block[start:])

            del decoded_block
            import gc; gc.collect()

        elif blocktype == 0x177245385090:  # end of stream
            b.align()
            break
        else:
            raise ValueError("bz2: unknown blocktype")

    return bytes(output)
