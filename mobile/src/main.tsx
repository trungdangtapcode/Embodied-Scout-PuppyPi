import { render } from "preact";
import { useEffect, useState } from "preact/hooks";
import { Capacitor, registerPlugin } from "@capacitor/core";
import { ArrowRight, Radio, Server, ShieldCheck } from "lucide-preact";
import "@fontsource/manrope/latin-400.css";
import "@fontsource/manrope/latin-600.css";
import "@fontsource/barlow-condensed/latin-600.css";
import "./style.css";

const host = registerPlugin<{
  saved(): Promise<{ url: string }>;
  connect(options: { url: string }): Promise<void>;
}>("ScoutHost");
function Connection() {
  const [url, setUrl] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (Capacitor.isNativePlatform())
      void host
        .saved()
        .then((v) => setUrl(v.url))
        .catch((e) => setError(e.message));
  }, []);
  async function connect(e: Event) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      if (!Capacitor.isNativePlatform())
        throw Error(
          "This is the connection-screen preview. Install the Android APK to open a robot console.",
        );
      await host.connect({ url: url.trim() });
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <main>
      <header>
        <span class="wordmark">
          SCOUT<span>/ PuppyPi</span>
        </span>
        <span class="edition">ANDROID CONSOLE</span>
      </header>
      <div class="connection-layout">
        <section class="intro">
          <Radio size={32} aria-hidden="true" />
          <p class="eyebrow">YOUR ROBOT. YOUR CONNECTION.</p>
          <h1>
            Connect to
            <br />
            your workspace.
          </h1>
          <p>Use a local server on your Wi-Fi or an HTTPS tunnel when you are away.</p>
          <div class="boundary">
            <ShieldCheck size={18} />
            <span>Pair on the host. Controls start locked.</span>
          </div>
        </section>
        <section class="connection-panel">
          <h2>
            <Server size={18} /> Server connection
          </h2>
          <form onSubmit={connect}>
            <label for="server">Server URL</label>
            <input
              id="server"
              type="url"
              inputMode="url"
              autoCapitalize="off"
              autoCorrect="off"
              spellcheck={false}
              placeholder="https://your-host.trycloudflare.com"
              required
              value={url}
              onInput={(e) => setUrl(e.currentTarget.value)}
              disabled={busy}
            />
            <p class="hint">
              HTTPS for a tunnel. For local Wi-Fi, use your host's private IP, for example
              http://192.168.1.20:18081.
            </p>
            {error && (
              <p role="alert" class="error">
                {error}
              </p>
            )}
            <button disabled={busy}>
              {busy ? "Opening console…" : "Connect"}
              <ArrowRight size={18} />
            </button>
          </form>
          <div class="steps">
            <strong>After connecting</strong>
            <p>
              Enter the pairing code shown by your running host. Android Back returns here to change
              servers.
            </p>
            <p>
              The host serves the console and runs simulation or robot services. The APK does not
              run AI models.
            </p>
          </div>
        </section>
      </div>
      <footer>
        Your last server address is saved. Sign out in the console to end your paired session.
      </footer>
    </main>
  );
}
render(<Connection />, document.getElementById("app")!);
