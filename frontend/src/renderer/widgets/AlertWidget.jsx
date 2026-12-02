import { Alert } from "@mui/material";
import { getPath } from "../binding";

/** Config: { severity, text, bind? }. Hidden when there's nothing to say. */
export default function AlertWidget({ widget, ctx }) {
  const text = widget.bind ? getPath(ctx, widget.bind) : widget.text;
  if (!text) return null;
  return <Alert severity={widget.severity ?? "info"}>{String(text)}</Alert>;
}
