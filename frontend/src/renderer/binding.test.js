import { describe, expect, test } from "vitest";
import { checkCondition, formatValue, getPath, isVisible } from "./binding";

const ctx = { item: { status: "failed" }, data: { n: 3, flag: true, list: [] }, sources: { c: { open: 4 } } };

describe("binding", () => {
  test("getPath reads item, data and sources", () => {
    expect(getPath(ctx, "item.status")).toBe("failed");
    expect(getPath(ctx, "sources.c.open")).toBe(4);
    expect(getPath(ctx, "data.missing.deep")).toBeUndefined();
  });
  test("conditions match the backend semantics", () => {
    expect(checkCondition({ path: "item.status", op: "in", value: "queued, failed" }, ctx)).toBe(true);
    expect(checkCondition({ path: "data.n", op: "gt", value: "2" }, ctx)).toBe(true);
    expect(checkCondition({ path: "data.flag", op: "eq", value: "true" }, ctx)).toBe(true);
    expect(checkCondition({ path: "data.list", op: "empty" }, ctx)).toBe(true);
    expect(isVisible([{ path: "item.status", value: "failed" }, { path: "data.n", op: "lt", value: "1" }], ctx)).toBe(false);
  });
  test("formatValue", () => {
    expect(formatValue(0.874, "percent")).toBe("87.4%");
    expect(formatValue(null)).toBe("—");
  });
});
