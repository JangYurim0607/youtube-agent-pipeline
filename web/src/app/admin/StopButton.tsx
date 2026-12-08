"use client";

import { useState } from "react";

export default function StopButton({ initialStopped = false }: { initialStopped?: boolean }) {
  const [stopped, setStopped] = useState(initialStopped);
  const [loading, setLoading] = useState(false);

  async function toggle() {
    setLoading(true);
    try {
      const res = await fetch("/api/admin/stop", { method: "POST" });
      const data = await res.json();
      setStopped(data.generationStopped);
    } finally {
      setLoading(false);
    }
  }

  return (
    <button
      onClick={toggle}
      disabled={loading}
      className={`rounded-md px-4 py-2 text-sm font-medium text-white ${
        stopped ? "bg-neutral-500" : "bg-red-600"
      }`}
    >
      {stopped ? "생성 재개" : "전체 생성 중지"}
    </button>
  );
}
