export async function openWorkspaceTool(scope, name, { touch = false } = {}) {
  const page = scope.page?.() ?? scope;
  const option = page.getByRole("option", { name, exact: true, includeHidden: true });
  const picker = scope.locator(".workspace-tools-picker select").filter({ has: option, visible: true });
  const action = scope.getByRole("button", { name, exact: true }).filter({ visible: true });
  await picker.or(action).first().waitFor({ state: "visible" });
  if (await picker.isVisible()) {
    return picker.selectOption({ label: name });
  }
  return touch ? action.tap() : action.click();
}
