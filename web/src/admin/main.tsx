import { render } from "preact";
import { useEffect, useState } from "preact/hooks";
import { LogOut, Server } from "lucide-preact";
import "@fontsource/manrope/latin-400.css";
import "@fontsource/manrope/latin-700.css";
import { api, post } from "../shared/api";
import { StandaloneModules } from "./Modules";
import { FleetAdmin } from "./FleetAdmin";
import "../shared/controls.css";
import "./host-admin.css";

function HostAdministration() {
  const [auth, setAuth] = useState<"checking" | "locked" | "open">("checking");
  const [code, setCode] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [fleet, setFleet] = useState(false);

  useEffect(() => {
    const request = new AbortController();
    void api<{ fleet?: boolean }>("/session", { signal: request.signal }).then(
      session => { setFleet(session.fleet === true); setAuth("open"); },
      () => { if (!request.signal.aborted) setAuth("locked"); },
    );
    return () => request.abort();
  }, []);

  return (
    <main class="host-admin">
      <header class="host-admin-topbar">
        <Server size={21} />
        <h1>Scout Host Administration</h1>
        {auth === "open" && <button type="button" class="button secondary" disabled={busy} onClick={async () => {
          setBusy(true);
          setMessage("");
          try {
            await api("/session", { method: "DELETE" });
            setAuth("locked");
          } catch (error) {
            setMessage(String(error));
          } finally {
            setBusy(false);
          }
        }}><LogOut size={15} /> Sign out</button>}
      </header>
      {message && <p class="host-admin-error" role="alert">{message}</p>}
      {auth === "checking" && <p role="status" class="host-admin-note">Checking access…</p>}
      {auth === "locked" && <form class="host-admin-login" onSubmit={async (event) => {
        event.preventDefault();
        setBusy(true);
        setMessage("");
        try {
          const session = await post<{ fleet?: boolean }>("/session", { token: code.trim() });
          setFleet(session.fleet === true);
          setCode("");
          setAuth("open");
        } catch (error) {
          setMessage(String(error));
        } finally {
          setBusy(false);
        }
      }}>
        <label htmlFor="admin-access">Admin access code</label>
        <input id="admin-access" type="password" autoComplete="off" value={code}
          onInput={(event) => setCode(event.currentTarget.value)} required />
        <button type="submit" class="button secondary" disabled={busy || !code.trim()}>Open administration</button>
      </form>}
      {auth === "open" && (fleet ? <FleetAdmin /> : <StandaloneModules />)}
    </main>
  );
}

render(<HostAdministration />, document.getElementById("host-admin")!);
