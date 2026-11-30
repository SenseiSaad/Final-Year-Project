"use client";

import { Button } from "@/components/ui/Button";
import { openEarlyAccess } from "@/lib/early-access";

export function OpenEarlyAccess() {
  return <Button onClick={openEarlyAccess}>Request early access</Button>;
}
