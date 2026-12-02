import { Box, Chip, Typography } from "@mui/material";
import { formatValue, getPath } from "../binding";

/** Config: { columns, fields: [{label, bind, format}] } */
export default function InfoWidget({ widget, ctx }) {
  return (
    <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr", sm: `repeat(${widget.columns ?? 2}, minmax(0, 1fr))` } }}>
      {widget.fields.map((f, i) => {
        const text = formatValue(getPath(ctx, f.bind), f.format === "chip" ? "text" : f.format);
        return (
          <Box key={i} sx={{ minWidth: 0 }}>
            <Typography variant="caption" color="text.secondary">{f.label}</Typography>
            <Box sx={{ typography: "body2", overflowWrap: "anywhere" }}>
              {f.format === "chip" && text !== "—" ? <Chip size="small" label={text} /> : text}
            </Box>
          </Box>
        );
      })}
    </Box>
  );
}
