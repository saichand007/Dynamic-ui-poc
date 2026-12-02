import { Box, Stack, Tab, Tabs, TextField } from "@mui/material";
import { useEffect, useState } from "react";
import { getPath } from "../binding";
import { MarkdownView } from "../shared";
import ActionButton from "./ActionButton";

/** Config: { bind, editable, save_action, min_rows }. Editable only while save_action is allowed. */
export default function MarkdownWidget({ widget, ctx, card }) {
  const value = String(getPath(ctx, widget.bind) ?? "");
  const editable = widget.editable && widget.save_action && card.isAllowed(widget.save_action);
  const [draft, setDraft] = useState(value);
  const [tab, setTab] = useState("write");
  useEffect(() => setDraft(value), [value]); // new data from the server -> reset the editor

  if (!editable) return <MarkdownView text={value} />;
  return (
    <Stack spacing={1}>
      <Tabs value={tab} onChange={(_, t) => setTab(t)} sx={{ minHeight: 32, "& .MuiTab-root": { minHeight: 32 } }}>
        <Tab value="write" label="Write" />
        <Tab value="preview" label="Preview" />
      </Tabs>
      {tab === "write" ? (
        <TextField multiline fullWidth minRows={widget.min_rows ?? 10} value={draft} onChange={(e) => setDraft(e.target.value)}
          slotProps={{ htmlInput: { style: { fontFamily: "monospace", fontSize: 13 } } }} />
      ) : <MarkdownView text={draft} />}
      <Box sx={{ textAlign: "right" }}>
        <ActionButton id={widget.save_action} card={card} disabled={draft === value}
          onClick={() => card.run(widget.save_action, { source_widget: widget.id, values: { value: draft } })} />
      </Box>
    </Stack>
  );
}
