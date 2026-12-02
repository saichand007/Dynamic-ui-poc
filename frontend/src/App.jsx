import { AppBar, Box, Container, Tab, Tabs, Toolbar, Typography } from "@mui/material";
import { lazy, Suspense, useState } from "react";
import QueuePage from "./queue/QueuePage";

// Only people who design workflows need the designer: keep it out of the main bundle.
const DesignerPage = lazy(() => import("./designer/DesignerPage"));

export default function App() {
  const [page, setPage] = useState(window.location.hash === "#designer" ? "designer" : "queue");
  const go = (p) => { window.location.hash = p; setPage(p); };
  return (
    <Box sx={{ minHeight: "100vh" }}>
      <AppBar position="static" color="default" elevation={0}
        sx={{ bgcolor: "background.paper", borderBottom: 1, borderColor: "divider" }}>
        <Toolbar variant="dense" sx={{ gap: 3 }}>
          <Typography variant="subtitle1" sx={{ fontWeight: 700 }}>Workflows</Typography>
          <Tabs value={page} onChange={(_, p) => go(p)}>
            <Tab value="queue" label="Queue" />
            <Tab value="designer" label="Designer" />
          </Tabs>
        </Toolbar>
      </AppBar>
      <Container maxWidth={false} sx={{ py: 3, maxWidth: 1600 }}>
        {page === "queue" ? <QueuePage /> : <Suspense fallback={null}><DesignerPage /></Suspense>}
      </Container>
    </Box>
  );
}
