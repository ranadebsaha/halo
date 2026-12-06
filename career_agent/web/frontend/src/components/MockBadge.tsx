"use client";

import { useEffect, useState } from "react";

import StatusChip from "@/components/ui/StatusChip";
import { getHealth } from "@/lib/api";

export default function MockBadge({ onDark = false }: { onDark?: boolean }) {
  const [mock, setMock] = useState<boolean | null>(null);

  useEffect(() => {
    let cancelled = false;
    getHealth()
      .then((health) => {
        if (!cancelled) setMock(health.mock);
      })
      .catch(() => {
        if (!cancelled) setMock(null);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (mock === null) return <StatusChip tone="neutral" onDark={onDark}>Connecting…</StatusChip>;
  return mock ? (
    <StatusChip tone="warning" onDark={onDark}>Mock mode</StatusChip>
  ) : (
    <StatusChip tone="positive" onDark={onDark}>Live</StatusChip>
  );
}
