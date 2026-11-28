/* Workspace sections open in place; the liquid page transition is for site pages only. */
export default function WorkspaceTemplate({ children }: { children: React.ReactNode }) {
  return <div className="min-h-full">{children}</div>;
}
