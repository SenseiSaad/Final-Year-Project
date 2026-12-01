import { Shell } from "@/components/workspace/Shell";
import { WorkspaceProvider } from "@/components/workspace/WorkspaceContext";
import { WorkspaceSearchProvider } from "@/components/workspace/WorkspaceSearch";

/*
  Every workspace page waits for the browser to confirm the sign-in (Gate in Shell.tsx), so nothing
  under /workspace can be prerendered. Tell Next.js these navigations are allowed to wait.
  This covers only the layout segment: each page.tsx below repeats `instant = false`, because Next.js checks every page on its own.
*/
export const instant = false;

export default function WorkspaceLayout({ children }: LayoutProps<"/workspace">) {
  return (
    <WorkspaceProvider>
      <WorkspaceSearchProvider>
        <Shell>{children}</Shell>
      </WorkspaceSearchProvider>
    </WorkspaceProvider>
  );
}
