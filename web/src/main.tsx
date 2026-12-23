import { createRoot } from "react-dom/client";
import { BrowserRouter, HashRouter, Link, Route, Routes } from "react-router-dom";
import { demo } from "./demo";
import { GroupPage } from "./pages/GroupPage";
import { RunPage } from "./pages/RunPage";
import { RunsPage } from "./pages/RunsPage";
import "./style.css";

// the demo is plain files, so its page addresses go after a #
const Router = demo ? HashRouter : BrowserRouter;

createRoot(document.getElementById("root")!).render(
  <Router>
    <header>
      <Link to="/" className="brand">ChipTriage</Link>
      <span className="muted">PicoRV32 regression runs</span>
    </header>
    {demo && (
      <p className="notice">
        Read-only demo with saved results of real runs. It cannot start new runs, and it leaves out the agent.{" "}
        <a href="https://github.com/amacharla15/chiptriage">Get the code to run it yourself</a>
      </p>
    )}
    <main>
      <Routes>
        <Route path="/" element={<RunsPage />} />
        <Route path="/runs/:id" element={<RunPage />} />
        <Route path="/groups/:id" element={<GroupPage />} />
        <Route path="*" element={<p>There is no page here. <Link to="/">See all runs</Link></p>} />
      </Routes>
    </main>
  </Router>,
);
