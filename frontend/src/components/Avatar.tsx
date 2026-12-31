/** Circular avatar with the user's initial on a deterministic gradient. */
const GRADIENTS = [
  "from-violet-500 to-fuchsia-500",
  "from-sky-500 to-indigo-500",
  "from-emerald-500 to-teal-500",
  "from-rose-500 to-orange-500",
  "from-amber-500 to-pink-500",
];

export function Avatar({ name, size = 40 }: { name: string; size?: number }) {
  const initial = (name.trim()[0] ?? "?").toUpperCase();
  const grad = GRADIENTS[name.charCodeAt(0) % GRADIENTS.length] ?? GRADIENTS[0];
  return (
    <span
      className={`grid shrink-0 place-items-center rounded-full bg-gradient-to-br ${grad} font-bold text-white`}
      style={{ width: size, height: size, fontSize: size * 0.42 }}
      aria-hidden
    >
      {initial}
    </span>
  );
}
