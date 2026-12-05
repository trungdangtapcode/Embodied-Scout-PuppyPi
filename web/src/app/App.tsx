import { useCallback, useEffect, useRef, useState } from "preact/hooks";
import { ArrowUpRight, LockKeyhole } from "lucide-preact";
import { Badge } from "../shared/UIControls";
import { post, robotId } from "../shared/api";
import { getLocale, setLocale, t, type Locale } from "../shared/i18n";
import { LanguagePicker } from "./LanguagePicker";
import { OperatorConsole } from "./OperatorConsole";
import { useNativeNavigation, type NativeNavigationHandler } from "./useNativeNavigation";
import { OperatorSessionCheck, useOperatorSession } from "./useOperatorSession";

export function App() {
  const [locale, updateLocale] = useState<Locale>(getLocale);
  const { status: auth, setStatus: setAuth, retry } = useOperatorSession();
  const [token, setToken] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const navigationHandler = useRef<NativeNavigationHandler | null>(null);
  useNativeNavigation(
    () => navigationHandler.current?.back() ?? "exit",
    (message) => (navigationHandler.current?.onError ?? setNotice)(message),
  );

  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);
  useEffect(() => {
    const lockLandscape = () => {
      const orientation = (
        screen as Screen & { orientation?: { lock?: (o: string) => Promise<void> } }
      ).orientation;
      orientation?.lock?.("landscape")?.catch(() => {});
    };
    lockLandscape();
    window.addEventListener("pointerdown", lockLandscape, { once: true, passive: true });
    return () => window.removeEventListener("pointerdown", lockLandscape);
  }, []);
  const endSession = useCallback((reason = "") => {
    setToken("");
    setNotice(reason);
    setAuth("unpaired");
  }, [setAuth]);
  const changeLocale = (value: Locale) => {
    setLocale(value);
    updateLocale(value);
  };
  const changePairingLanguage = (value: Locale) => {
    changeLocale(value);
    setNotice("");
  };
  const pair = async (event: SubmitEvent) => {
    event.preventDefault();
    if (busy || auth !== "unpaired") return;
    setBusy(true);
    setNotice("");
    try {
      await post("/session", { token });
      setToken("");
      if (robotId) location.replace("/robots");
      else setAuth("paired");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : t("Unable to complete the action."));
    } finally {
      setBusy(false);
    }
  };

  if (auth === "paired")
    return (
      <OperatorConsole
        locale={locale}
        changeLocale={changeLocale}
        endSession={endSession}
        navigationHandler={navigationHandler}
      />
    );

  return (
    <main class="pair-page field-mode native-pair">
      <header class="pair-app-header">
        <img src="/icon.svg" alt="" />
        <strong>SCOUT / PuppyPi</strong>
      </header>
      <section class="pair-form">
        <div class="pair-language">
          <LanguagePicker value={locale} onChange={changePairingLanguage} />
        </div>
        <Badge tone="green">
          <LockKeyhole size={14} />
          {t("Private host connection")}
        </Badge>
        {auth !== "unpaired" ? (
          <OperatorSessionCheck checking={auth === "checking"} onRetry={retry} />
        ) : (
          <>
            <h2>{t("Pair with PuppyPi")}</h2>
            <p>
              {t("Enter the pairing code shown in the PuppyPi host terminal to open the console.")}
            </p>
            <form onSubmit={pair}>
              <label>
                {t("Pairing code")}
                <input
                  autoComplete="off"
                  type="password"
                  value={token}
                  onInput={(e) => setToken(e.currentTarget.value)}
                  required
                  placeholder={t("Enter the host code")}
                />
              </label>
              <button class="button primary wide" disabled={busy}>
                {t("Open Field Console")}
                <ArrowUpRight size={18} />
              </button>
            </form>
            <p class="hint">
              {t(
                "Your phone must be able to reach the host. A new code is generated when the host starts.",
              )}
            </p>
          </>
        )}
        {notice && (
          <p role="alert" class="notice-inline">
            {notice}
          </p>
        )}
      </section>
    </main>
  );
}
