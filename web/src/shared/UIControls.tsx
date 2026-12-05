import type { ComponentChildren, JSX } from "preact";
import { Check, ChevronDown, ChevronRight, ScanLine } from "lucide-preact";

/** Native semantics, shared visual treatment; no custom keyboard state machine. */
export function Select({ children, class: className, ...props }: JSX.IntrinsicElements["select"]) {
  return (
    <span class={`select-control ${className || ""}`}>
      <select {...props}>{children}</select>
      <ChevronDown class="select-chevron" size={16} aria-hidden="true" focusable="false" />
    </span>
  );
}

export function Checkbox(props: Omit<JSX.IntrinsicElements["input"], "type" | "role">) {
  return (
    <span class="choice-control">
      <input {...props} type="checkbox" />
      <span class="choice-indicator" aria-hidden="true">
        <Check size={14} focusable="false" />
      </span>
    </span>
  );
}

export function DisclosureSummary({ children, ...props }: JSX.IntrinsicElements["summary"]) {
  return (
    <summary {...props} class={`disclosure-summary ${props.class || ""}`}>
      <ChevronRight class="disclosure-chevron" size={16} aria-hidden="true" focusable="false" />
      <span>{children}</span>
    </summary>
  );
}

export function Badge({ children, tone = "" }: { children: ComponentChildren; tone?: string }) {
  return <span class={`badge ${tone}`}>{children}</span>;
}
export function Empty({ title, children }: { title: string; children: ComponentChildren }) {
  return (
    <div class="empty">
      <ScanLine size={32} />
      <h3>{title}</h3>
      <p>{children}</p>
    </div>
  );
}
