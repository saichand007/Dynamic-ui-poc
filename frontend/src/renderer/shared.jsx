/** Small MUI pieces used by several widgets. */
import { Box, Button, CircularProgress, Dialog, DialogActions, DialogContent, DialogTitle, Typography } from "@mui/material";
import { useState } from "react";
import ReactMarkdown from "react-markdown";
import rehypeSanitize from "rehype-sanitize";
import remarkGfm from "remark-gfm";

export const muiColor = (c) => (!c || c === "default" ? "primary" : c);

/** A button that asks for confirmation first when `confirm` text is given. */
export function ConfirmButton({ label, color, variant = "contained", confirm, onClick, disabled, busy, type = "button" }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button type={type} variant={variant} color={muiColor(color)} disabled={disabled || busy}
        onClick={confirm ? () => setOpen(true) : onClick}
        startIcon={busy ? <CircularProgress size={14} color="inherit" /> : undefined}>
        {label}
      </Button>
      <Dialog open={open} onClose={() => setOpen(false)}>
        <DialogTitle>{label}</DialogTitle>
        <DialogContent>{confirm}</DialogContent>
        <DialogActions>
          <Button onClick={() => setOpen(false)}>Cancel</Button>
          <Button variant="contained" color={muiColor(color)} onClick={() => { setOpen(false); onClick(); }}>{label}</Button>
        </DialogActions>
      </Dialog>
    </>
  );
}

/** Markdown is user content: sanitized, never raw HTML. */
export function MarkdownView({ text }) {
  if (!text) return <Typography variant="body2" color="text.secondary">Nothing here yet.</Typography>;
  return (
    <Box sx={{
      "& h1": { typography: "h6", mt: 0 },
      "& h2": { typography: "subtitle1", fontWeight: 600 },
      "& p, & li": { typography: "body2" },
      "& blockquote": { borderLeft: 3, borderColor: "divider", pl: 2, ml: 0, color: "text.secondary" },
    }}>
      <ReactMarkdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeSanitize]}>{text}</ReactMarkdown>
    </Box>
  );
}
