export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const mix = (a, b, k) => a + (b - a) * k;
export const seg = (t, a, b) => clamp((t - a) / (b - a));

export const E = {
  out: (x) => (x >= 1 ? 1 : 1 - Math.pow(2, -10 * x)),
  inn: (x) => (x <= 0 ? 0 : x >= 1 ? 1 : Math.pow(2, 10 * x - 10)),
  soft: (x) => x * x * (3 - 2 * x),
  cubo: (x) => 1 - Math.pow(1 - x, 3),
  cubi: (x) => x * x * x,
  cio: (x) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2),
};

export const spring = (t, f = 2.6, z = 0.55) => {
  if (t <= 0) return 0;
  const w = 2 * Math.PI * f;
  const d = w * Math.sqrt(1 - z * z);
  return 1 - Math.exp(-z * w * t) * (Math.cos(d * t) + ((z * w) / d) * Math.sin(d * t));
};
