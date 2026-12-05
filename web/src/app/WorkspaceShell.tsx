import type { ComponentChildren } from "preact";

/** Camera never shares a document scroller with task forms or reports. */
export function WorkspaceShell({
  camera,
  cameraNotice,
  children,
  kind = "task",
}: {
  camera: ComponentChildren;
  cameraNotice?: ComponentChildren;
  children: ComponentChildren;
  kind?: string;
}) {
  return (
    <section class={`task-workspace task-${kind}`}>
      <div class={`workspace-camera${cameraNotice ? " with-camera-notice" : ""}`}>
        {cameraNotice}
        {camera}
      </div>
      <aside class="workspace-task">{children}</aside>
    </section>
  );
}
