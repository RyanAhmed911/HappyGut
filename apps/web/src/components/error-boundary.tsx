import { TriangleAlert } from "lucide-react";
import { Component, type ErrorInfo, type ReactNode } from "react";
import { useTranslation } from "react-i18next";

function Crashed() {
  const { t } = useTranslation();
  return (
    <div role="alert" className="mx-auto my-10 max-w-md rounded-2xl border border-line bg-card p-6 text-center shadow-card">
      <span className="mx-auto grid h-12 w-12 place-items-center rounded-full bg-caution-soft text-caution">
        <TriangleAlert className="h-6 w-6" />
      </span>
      <h1 className="mt-4 text-xl font-bold">{t("app.crash_title")}</h1>
      <p className="mt-2 text-[15px] leading-relaxed text-ink-soft">{t("app.crash_text")}</p>
      <div className="mt-5 flex flex-col gap-2.5 sm:flex-row sm:justify-center">
        <button type="button" onClick={() => window.location.reload()} className="h-11 rounded-lg bg-brand px-5 text-sm font-semibold text-white">
          {t("app.reload")}
        </button>
        {/* A plain link, not the router's: a full page load starts clean, and works outside the router too. */}
        <a href="/" className="inline-flex h-11 items-center justify-center rounded-lg border border-line px-5 text-sm font-semibold text-ink">
          {t("app.go_today")}
        </a>
      </div>
    </div>
  );
}

/** Shows a message instead of a white page when something inside throws while rendering. Give it a ``key`` that changes
 * with the page, so moving to another page clears the error. */
export class ErrorBoundary extends Component<{ children: ReactNode }, { crashed: boolean }> {
  state = { crashed: false };

  static getDerivedStateFromError(): { crashed: boolean } {
    return { crashed: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error(error, info.componentStack);
  }

  render(): ReactNode {
    return this.state.crashed ? <Crashed /> : this.props.children;
  }
}
