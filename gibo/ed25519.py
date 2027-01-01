"""Ed25519 (RFC 8032): who has the key has signed. Keys and signatures are bytes.

It takes about two milliseconds to check a signature. How long it takes to make one depends on the
key, so this is not for a computer where others can measure that."""

from functools import cache
from hashlib import sha512

P = 2**255 - 19
L = 2**252 + 27742317777372353535851937790883648493         # how many points there are
D = -121665 * pow(121666, -1, P) % P
ROOT = pow(2, (P - 1) // 4, P)                              # of -1

# A point is x, y, z and t: x/z and y/z are where it is on the curve, and t is xy/z.
ZERO = 0, 1, 1, 0


def add(p, q):
    a, b = (p[1] - p[0]) * (q[1] - q[0]), (p[1] + p[0]) * (q[1] + q[0])
    c, d = 2 * D * p[3] % P * q[3], 2 * p[2] * q[2]
    e, f, g, h = (b - a) % P, (d - c) % P, (d + c) % P, (b + a) % P
    return e * f % P, g * h % P, f * g % P, e * h % P


def double(p):
    x, y, z, _ = p
    a, b = x * x, y * y
    e, g, h = (a + b - (x + y) ** 2) % P, (a - b) % P, (a + b) % P
    f = (2 * z * z + g) % P
    return e * f % P, g * h % P, f * g % P, e * h % P


def multiples(point):
    """0 to 15 times the point."""
    found = [ZERO]
    for _ in range(15):
        found.append(add(found[-1], point))
    return found


def times(n, point):
    """n times the point, by four bits of n after the other."""
    table, sum = multiples(point), ZERO
    for shift in range(252, -4, -4):
        sum = double(double(double(double(sum))))
        sum = add(sum, table[n >> shift & 15])
    return sum


@cache
def _base():
    """The multiples of the point that all begin with, for each four bits of a number."""
    tables, point = [], read((4 * pow(5, -1, P) % P).to_bytes(32, "little"))
    for _ in range(64):
        tables.append(multiples(point))
        point = double(tables[-1][8])
    return tables


def times_base(n):
    sum = ZERO
    for i, table in enumerate(_base()):
        sum = add(sum, table[n >> 4 * i & 15])
    return sum


def write(point):
    x, y, z, _ = point
    back = pow(z, -1, P)
    return (y * back % P | (x * back % P & 1) << 255).to_bytes(32, "little")


def read(data):
    """None: it is no point, or written in another way than `write` does."""
    y = int.from_bytes(data, "little")
    odd, y = y >> 255, y & 2**255 - 1
    u, v = y * y - 1, D * y * y + 1
    x = u * v**3 * pow(u * v**7, (P - 5) // 8, P) % P
    if (v * x * x - u) % P:
        x = x * ROOT % P
    if y >= P or (v * x * x - u) % P or not x and odd:
        return None
    x = x if x & 1 == odd else P - x
    return x, y, 1, x * y % P


def _number(*parts):
    return int.from_bytes(sha512(b"".join(parts)).digest(), "little")


def _secret(seed):
    half = sha512(seed).digest()
    return int.from_bytes(half[:32], "little") & 2**254 - 8 | 2**254, half[32:]


def public(seed):
    """The key that others know, of the 32 random bytes that only one does."""
    return write(times_base(_secret(seed)[0]))


def sign(seed, data):
    secret, prefix = _secret(seed)
    once = _number(prefix, data) % L
    begin = write(times_base(once))
    proof = (once + _number(begin, public(seed), data) * secret) % L
    return begin + proof.to_bytes(32, "little")


def signed(key, data, signature):
    point, proof = read(key), int.from_bytes(signature[32:], "little")
    if not point or proof >= L or len(signature) != 64:
        return False
    x, y, z, t = times(_number(signature[:32], key, data) % L, point)
    return write(add(times_base(proof), (-x, y, z, -t))) == signature[:32]
