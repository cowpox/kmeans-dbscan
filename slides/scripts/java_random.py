"""Port de ``java.util.Random``, para o k-means++ sortear os mesmos centros do Java."""

_MULTIPLICADOR = 0x5DEECE66D
_MASCARA = (1 << 48) - 1


class JavaRandom:
    def __init__(self, seed):
        self._seed = (seed ^ _MULTIPLICADOR) & _MASCARA

    def _next(self, bits):
        self._seed = (self._seed * _MULTIPLICADOR + 0xB) & _MASCARA
        return self._seed >> (48 - bits)

    def next_int(self, bound):
        if bound <= 0:
            raise ValueError("bound deve ser positivo")
        r = self._next(31)
        m = bound - 1
        if bound & m == 0:
            return (bound * r) >> 31
        u = r
        r = u % bound
        # No Java, u - r + m estoura o int de 32 bits quando o sorteio deve ser rejeitado.
        while u - r + m >= 1 << 31:
            u = self._next(31)
            r = u % bound
        return r

    def next_double(self):
        return ((self._next(26) << 27) + self._next(27)) * (1.0 / (1 << 53))
