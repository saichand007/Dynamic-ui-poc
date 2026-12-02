/**
 * Turns the JSON Schema the backend generates from its Pydantic models into the
 * field list <PropertyEditor> draws. This is why adding a property to a widget
 * in Python is enough to make it editable in the designer.
 *
 * Schema keys used:
 *   title / description / default / enum / minimum / maximum / type / items / $ref
 *   x-editor   path | action | status | textarea | actionList | statusList | stringList | dataSourceList
 *   x-show-if  { "otherField": [values...] }  -> only show when the sibling has one of these values
 *   x-summary  "{label} ← {bind}"             -> one-line summary for list rows
 *   examples   first example = what "Add" inserts in a list
 */
const deref = (node, root) => (node?.$ref ? root.$defs?.[node.$ref.split("/").pop()] : node);

function defaultsFor(objSchema, root) {
  const out = {};
  for (const [name, p] of Object.entries(objSchema.properties ?? {})) {
    if (p.default !== undefined) out[name] = structuredClone(p.default);
    else if ((objSchema.required ?? []).includes(name)) {
      const t = deref(p, root)?.type;
      out[name] = t === "array" ? [] : t === "object" ? {} : t === "integer" || t === "number" ? 0 : "";
    }
  }
  return out;
}

function toField(name, prop, root, required) {
  const p = deref(prop, root);
  const base = {
    name,
    label: prop.title ?? p?.title ?? name,
    help: prop.description ?? p?.description,
    required,
    default: prop.default ?? p?.default,
    showIf: prop["x-show-if"],
  };
  const editor = prop["x-editor"];
  if (editor) return { ...base, type: editor };
  if (prop.enum) return { ...base, type: "select", options: prop.enum, allowNone: !required && prop.default === undefined };
  if (prop.type === "boolean") return { ...base, type: "checkbox" };
  if (prop.type === "integer" || prop.type === "number") return { ...base, type: "number", min: prop.minimum, max: prop.maximum };
  if (prop.type === "array") {
    const items = deref(prop.items, root);
    if (items?.properties) {
      return {
        ...base,
        type: "list",
        fields: schemaToFields(items, root),
        summary: items["x-summary"],
        newItem: () => structuredClone(items.examples?.[0] ?? defaultsFor(items, root)),
      };
    }
    return { ...base, type: "stringList" };
  }
  if (p?.properties) return { ...base, type: "group", fields: schemaToFields(p, root) };
  return { ...base, type: "text" };
}

export function schemaToFields(schema, root = schema, skip = ["type", "schema_version", "widgets"]) {
  const required = new Set(schema.required ?? []);
  const fields = Object.entries(schema.properties ?? {})
    .filter(([name, p]) => !skip.includes(name) && p.const === undefined)
    .map(([name, p]) => toField(name, p, root, required.has(name)));
  // Keep "Show only when" at the bottom: it's the least used.
  return [...fields.filter((f) => f.name !== "visible_when"), ...fields.filter((f) => f.name === "visible_when")];
}

/** "{label} ← {bind}" with item values filled in. */
export const summarize = (template, item) =>
  template ? template.replace(/\{(\w+)\}/g, (_, k) => (item?.[k] ?? "").toString()).replace(/\s+→\s*$/, "") : "";
