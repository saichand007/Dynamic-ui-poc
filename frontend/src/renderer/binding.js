/**
 * Data binding. A config stores PATHS, never values:
 *   "data.tests.failed"            -> ctx.data.tests.failed
 *   "sources.access_counts.open"   -> ctx.sources.access_counts.open
 *   "item.status"                  -> ctx.item.status
 * Same rules as backend/app/engine.py. No eval anywhere.
 */
export const getPath = (obj, path) =>
  path ? path.split(".").reduce((cur, key) => (cur == null ? undefined : cur[key]), obj) : undefined;

export function checkCondition({ path, op = "eq", value = "" }, ctx) {
  const actual = getPath(ctx, path);
  const text = actual == null ? "" : typeof actual === "boolean" ? String(actual) : String(actual);
  const list = () => value.split(",").map((s) => s.trim());
  switch (op) {
    case "eq": return text === value;
    case "neq": return text !== value;
    case "in": return list().includes(text);
    case "not_in": return !list().includes(text);
    case "gt": return actual != null && Number(actual) > Number(value);
    case "lt": return actual != null && Number(actual) < Number(value);
    case "exists": return actual != null;
    case "empty": return actual == null || actual === "" || (Array.isArray(actual) && !actual.length);
    default: return false;
  }
}

/** visible_when: every condition must match. */
export const isVisible = (conditions = [], ctx) => conditions.every((c) => checkCondition(c, ctx));

export function formatValue(value, format = "text") {
  if (value == null || value === "") return "—";
  switch (format) {
    case "number": return Number(value).toLocaleString();
    case "percent": return `${(Number(value) * 100).toFixed(1)}%`;
    case "date": return new Date(value).toLocaleDateString(undefined, { dateStyle: "medium" });
    case "datetime": return new Date(value).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
    default: return typeof value === "object" ? JSON.stringify(value) : String(value);
  }
}

/** Every path in a context, for the designer's binding autocomplete. */
export function collectPaths(ctx) {
  const out = [];
  const walk = (node, prefix) => {
    if (!node || typeof node !== "object" || Array.isArray(node)) return;
    for (const [k, v] of Object.entries(node)) {
      const p = prefix ? `${prefix}.${k}` : k;
      if (prefix) out.push(p);
      walk(v, p);
    }
  };
  walk(ctx, "");
  return out.sort();
}
