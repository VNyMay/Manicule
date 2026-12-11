import math
from statistics import NormalDist

STANDARD = NormalDist()


def gamma_series(a, x):
    term = total = 1.0 / a
    n = a
    for _ in range(1000):
        n += 1
        term *= x / n
        total += term
        if abs(term) < abs(total) * 1e-16:
            break
    return total * math.exp(-x + a * math.log(x) - math.lgamma(a))


def gamma_fraction(a, x):
    tiny = 1e-300
    b = x + 1 - a
    c = 1 / tiny
    d = 1 / b
    h = d
    for i in range(1, 1000):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = tiny if abs(d) < tiny else d
        c = b + an / c
        c = tiny if abs(c) < tiny else c
        d = 1 / d
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-16:
            break
    return math.exp(-x + a * math.log(x) - math.lgamma(a)) * h


def gamma_p(a, x):
    if x <= 0:
        return 0.0
    if x < a + 1:
        return gamma_series(a, x)
    return 1 - gamma_fraction(a, x)


def beta_fraction(a, b, x):
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = tiny if abs(d) < tiny else d
    d = 1 / d
    h = d
    for m in range(1, 1000):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d
        d = tiny if abs(d) < tiny else d
        c = 1 + aa / c
        c = tiny if abs(c) < tiny else c
        d = 1 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d
        d = tiny if abs(d) < tiny else d
        c = 1 + aa / c
        c = tiny if abs(c) < tiny else c
        d = 1 / d
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-16:
            break
    return h


def beta_i(a, b, x):
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return front * beta_fraction(a, b, x) / a
    return 1 - front * beta_fraction(b, a, 1 - x) / b


def normal_pdf(x, mean=0.0, sd=1.0):
    return math.exp(-0.5 * ((x - mean) / sd) ** 2) / (sd * math.sqrt(2 * math.pi))


def normal_cdf(x, mean=0.0, sd=1.0):
    return NormalDist(mean, sd).cdf(x)


def normal_inv(p, mean=0.0, sd=1.0):
    return NormalDist(mean, sd).inv_cdf(p)


def t_pdf(t, df):
    return math.exp(math.lgamma((df + 1) / 2) - math.lgamma(df / 2) - 0.5 * math.log(df * math.pi) - (df + 1) / 2 * math.log1p(t * t / df))


def t_cdf(t, df):
    tail = 0.5 * beta_i(df / 2, 0.5, df / (df + t * t))
    return 1 - tail if t > 0 else tail


def chi2_pdf(x, df):
    if x < 0:
        return 0.0
    if x == 0:
        return 0.5 if df == 2 else (math.inf if df < 2 else 0.0)
    return math.exp((df / 2 - 1) * math.log(x) - x / 2 - (df / 2) * math.log(2) - math.lgamma(df / 2))


def chi2_cdf(x, df):
    return gamma_p(df / 2, x / 2)


def invert(cdf, p, low, high):
    while cdf(low) > p:
        low = low * 2 if low < 0 else low - 1
    while cdf(high) < p:
        high = high * 2 if high > 0 else high + 1
    for _ in range(200):
        mid = (low + high) / 2
        if cdf(mid) < p:
            low = mid
        else:
            high = mid
    return (low + high) / 2


def t_inv(p, df):
    return invert(lambda t: t_cdf(t, df), p, -10.0, 10.0)


def chi2_inv(p, df):
    return invert(lambda x: chi2_cdf(x, df), p, 0.0, max(10.0, 4 * df))


def binomial_pmf(k, n, p):
    if k < 0 or k > n:
        return 0.0
    if p in (0, 1):
        return 1.0 if (p == 0 and k == 0) or (p == 1 and k == n) else 0.0
    return math.exp(math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1) + k * math.log(p) + (n - k) * math.log1p(-p))


def poisson_pmf(k, mean):
    if k < 0:
        return 0.0
    if mean == 0:
        return 1.0 if k == 0 else 0.0
    return math.exp(k * math.log(mean) - mean - math.lgamma(k + 1))


def mean(values):
    return math.fsum(values) / len(values)


def variance(values, sample=True):
    centre = mean(values)
    count = len(values) - (1 if sample else 0)
    return math.fsum((v - centre) ** 2 for v in values) / count if count > 0 else 0.0


def median(values):
    data = sorted(values)
    mid = len(data) // 2
    return data[mid] if len(data) % 2 else (data[mid - 1] + data[mid]) / 2


def quartiles(values):
    data = sorted(values)
    if len(data) < 2:
        return data[0], data[0]
    lower, upper = data[: len(data) // 2], data[(len(data) + 1) // 2 :]
    return median(lower), median(upper)


def ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    out = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return out


def pearson(xs, ys):
    mx, my = mean(xs), mean(ys)
    sxy = math.fsum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sxx = math.fsum((x - mx) ** 2 for x in xs)
    syy = math.fsum((y - my) ** 2 for y in ys)
    if sxx == 0 or syy == 0:
        return None
    return sxy / math.sqrt(sxx * syy)


def linear_fit(xs, ys):
    mx, my = mean(xs), mean(ys)
    sxx = math.fsum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        return None
    slope = math.fsum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    return slope, my - slope * mx


def solve_linear(matrix, vector):
    size = len(vector)
    rows = [list(matrix[i]) + [vector[i]] for i in range(size)]
    for col in range(size):
        pivot = max(range(col, size), key=lambda r: abs(rows[r][col]))
        if abs(rows[pivot][col]) < 1e-14:
            return None
        rows[col], rows[pivot] = rows[pivot], rows[col]
        for r in range(size):
            if r != col:
                factor = rows[r][col] / rows[col][col]
                rows[r] = [a - factor * b for a, b in zip(rows[r], rows[col])]
    return [rows[i][size] / rows[i][i] for i in range(size)]


def poly_fit(xs, ys, degree):
    power = [[math.fsum(x ** (i + j) for x in xs) for j in range(degree + 1)] for i in range(degree + 1)]
    right = [math.fsum(y * x**i for x, y in zip(xs, ys)) for i in range(degree + 1)]
    return solve_linear(power, right)


def r_squared(xs, ys, fn):
    my = mean(ys)
    total = math.fsum((y - my) ** 2 for y in ys)
    if total == 0:
        return None
    return 1 - math.fsum((y - fn(x)) ** 2 for x, y in zip(xs, ys)) / total
