/**
 * THE REGISTRY: widget "type" in a config -> React component.
 *
 * Must contain every type in backend/app/catalog.py. registry.contract.test.js
 * checks this against src/generated/widget-types.json (written by the backend).
 * Heavy widgets can be lazy-loaded so they're only downloaded when used.
 */
import { lazy } from "react";
import ActionsWidget from "./widgets/ActionsWidget";
import AlertWidget from "./widgets/AlertWidget";
import FormWidget from "./widgets/FormWidget";
import InfoWidget from "./widgets/InfoWidget";
import StatsWidget from "./widgets/StatsWidget";
import StatusWidget from "./widgets/StatusWidget";

export const registry = {
  status: StatusWidget,
  stats: StatsWidget,
  info: InfoWidget,
  markdown: lazy(() => import("./widgets/MarkdownWidget")),
  form: FormWidget,
  actions: ActionsWidget,
  alert: AlertWidget,
};

/** Widgets drawn without a frame/title around them. */
export const FRAMELESS = new Set(["actions", "alert"]);
