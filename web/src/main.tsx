import { render } from "preact";
import { App } from "./app/App";
import { FleetLanding } from "./app/FleetSelector";

render(location.pathname === "/robots" ? <FleetLanding /> : <App />, document.getElementById("app")!);
if ("serviceWorker" in navigator && import.meta.env.PROD) {
  window.addEventListener("load", () => {
    void navigator.serviceWorker.register("/sw.js").catch(() => {});
  });
}
