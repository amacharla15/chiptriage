import { createRoot } from "react-dom/client";
import { BrowserRouter, Link, Route, Routes } from "react-router-dom";
import { GroupPage } from "./pages/GroupPage";
import { RunPage } from "./pages/RunPage";
import { RunsPage } from "./pages/RunsPage";
import "./style.css";

createRoot(document.getElementById("root")!).render(
  <BrowserRouter>
    <header>
      <Link to="/" className="brand">ChipTriage</Link>
      <span className="muted">PicoRV32 regression runs</span>
    </header>
    <main>
      <Routes>
        <Route path="/" element={<RunsPage />} />
        <Route path="/runs/:id" element={<RunPage />} />
        <Route path="/groups/:id" element={<GroupPage />} />
        <Route path="*" element={<p>There is no page here. <Link to="/">See all runs</Link></p>} />
      </Routes>
    </main>
  </BrowserRouter>,
);
