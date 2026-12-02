import { describe, expect, test } from "vitest";
import widgetTypes from "../generated/widget-types.json";
import { registry } from "./registry";

describe("widget registry", () => {
  test("has a React component for every widget type the backend accepts", () => {
    expect(Object.keys(registry).sort()).toEqual([...widgetTypes].sort());
  });
});
