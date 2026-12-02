import { Box } from "@mui/material";
import ActionButton from "./ActionButton";

/** Config: { actions: [actionId...], align } */
export default function ActionsWidget({ widget, card }) {
  return (
    <Box sx={{ display: "flex", gap: 1, flexWrap: "wrap", height: "100%", alignItems: "flex-end",
      justifyContent: widget.align === "left" ? "flex-start" : "flex-end" }}>
      {widget.actions.map((id) => <ActionButton key={id} id={id} card={card} />)}
    </Box>
  );
}
