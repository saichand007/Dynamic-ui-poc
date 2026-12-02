/**
 * Renders a workflow config for one item.
 *
 *   <WorkflowCard config={...} ctx={{ item, data, sources }} onAction={fn} header={...} />
 *
 *   onAction(actionId, { source_widget, values }) -> Promise; throw ApiError on failure
 *
 * layout.variant:
 *   "grid" - every widget is its own outlined card tile in a 12-column MUI Grid
 *   "card" - one MUI Card; widgets are sections inside it, on the same 12-column grid
 */
import { Alert, Box, Card, CardContent, CardHeader, Grid, LinearProgress, Paper, Stack, Typography } from "@mui/material";
import { Component, Suspense, useState } from "react";
import { isVisible } from "./binding";
import { FRAMELESS, registry } from "./registry";

/** Helpers every widget gets as `card`. */
function useCard(config, ctx, onAction) {
  const [busy, setBusy] = useState(null);
  const action = (id) => config.actions.find((a) => a.id === id);
  const isAllowed = (id) => {
    const a = action(id);
    return !!a && (!a.allowed_statuses?.length || a.allowed_statuses.includes(ctx.item.status));
  };
  const run = async (id, body = {}) => {
    setBusy(id);
    try {
      await onAction(id, body);
      return {};
    } catch (error) {
      return { error };
    } finally {
      setBusy(null);
    }
  };
  return { action, isAllowed, run, busy };
}

/** One broken widget (bad config, odd data) must not blank the whole card. */
class WidgetBoundary extends Component {
  state = { error: null };
  static getDerivedStateFromError(error) { return { error }; }
  componentDidUpdate(prev) {
    if (this.state.error && prev.resetKey !== this.props.resetKey) this.setState({ error: null });
  }
  render() {
    if (this.state.error) return <Alert severity="error">“{this.props.id}” can’t be shown: {this.state.error.message}</Alert>;
    return this.props.children;
  }
}

function WidgetSlot({ widget, ctx, card, variant }) {
  const Widget = registry[widget.type];
  const body = Widget ? (
    <WidgetBoundary id={widget.id} resetKey={JSON.stringify(widget)}>
      <Suspense fallback={<LinearProgress />}>
        <Widget widget={widget} ctx={ctx} card={card} />
      </Suspense>
    </WidgetBoundary>
  ) : <Alert severity="warning">Unknown widget type “{widget.type}”. Update the frontend.</Alert>;

  if (FRAMELESS.has(widget.type)) return body;
  const title = widget.title && (
    <Typography variant="overline" color="text.secondary" component="h3" sx={{ display: "block", lineHeight: 2 }}>
      {widget.title}
    </Typography>
  );
  if (variant === "card") return <Box>{title}{body}</Box>;       // section inside the one card
  return <Paper variant="outlined" sx={{ p: 2, height: "100%" }}>{title}{body}</Paper>; // its own tile
}

export default function WorkflowCard({ config, ctx, onAction, header }) {
  const card = useCard(config, ctx, onAction);
  const variant = config.layout?.variant ?? "grid";
  const widgets = config.widgets.filter((w) => isVisible(w.visible_when, ctx));

  const grid = widgets.length ? (
    <Grid container spacing={variant === "card" ? 3 : 2}>
      {widgets.map((w, i) => (
        <Grid key={`${i}-${w.id}`} size={{ xs: w.span?.xs ?? 12, md: w.span?.md ?? w.span?.xs ?? 12 }}>
          <WidgetSlot widget={w} ctx={ctx} card={card} variant={variant} />
        </Grid>
      ))}
    </Grid>
  ) : <Typography color="text.secondary">No widgets to show.</Typography>;

  if (variant === "card") {
    return (
      <Card variant="outlined">
        {header && <CardHeader title={header.title} subheader={header.subtitle} slotProps={{ title: { variant: "h6" } }} />}
        <CardContent sx={{ pt: header ? 0 : 2 }}>{grid}</CardContent>
      </Card>
    );
  }
  return (
    <Stack spacing={2}>
      {header && (
        <Box>
          <Typography variant="h6">{header.title}</Typography>
          {header.subtitle && <Typography variant="body2" color="text.secondary">{header.subtitle}</Typography>}
        </Box>
      )}
      {grid}
    </Stack>
  );
}
