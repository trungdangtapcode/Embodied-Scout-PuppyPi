import type { ComponentChildren } from "preact";

/** Camera never shares a document scroller with task forms or reports. */
export function WorkspaceShell({
  camera,
  children,
  kind = "task",
}: {
  camera: ComponentChildren;
  children: ComponentChildren;
  kind?: string;
}) {
  return (
    <section class={`task-workspace task-${kind}`}>
      <div class="workspace-camera">{camera}</div>
      <aside class="workspace-task">{children}</aside>
    </section>
  );
}
