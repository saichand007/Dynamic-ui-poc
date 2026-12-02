import { Box, Typography } from "@mui/material";
import { formatValue, getPath } from "../binding";

/** Config: { items: [{label, bind, color, format}] } */
export default function StatsWidget({ widget, ctx }) {
  return (
    <Box sx={{ display: "flex", gap: 3, flexWrap: "wrap" }}>
      {widget.items.map((s, i) => (
        <Box key={i} sx={{ flex: 1, minWidth: 100 }}>
          <Typography variant="h4" sx={{ color: !s.color || s.color === "default" ? "text.primary" : `${s.color}.main` }}>
            {formatValue(getPath(ctx, s.bind), s.format ?? "number")}
          </Typography>
          <Typography variant="body2" color="text.secondary">{s.label}</Typography>
        </Box>
      ))}
    </Box>
  );
}
