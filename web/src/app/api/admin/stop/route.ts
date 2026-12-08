import { NextResponse } from "next/server";
import { getServiceStopped, setServiceStopped } from "@/lib/db";

// 긴급 생성중지 — 12/4 피드백: "서비스 장애 시 바로 멈출 수 있어야 한다".
// SUPABASE_URL/SUPABASE_SERVICE_ROLE_KEY가 설정돼 있으면 service_status 테이블을
// 갱신하고, 없으면 인메모리 목 상태를 쓴다 (src/lib/db.ts 참고).
export async function POST() {
  const current = await getServiceStopped();
  const next = await setServiceStopped(!current);
  return NextResponse.json({ generationStopped: next });
}

export async function GET() {
  const stopped = await getServiceStopped();
  return NextResponse.json({ generationStopped: stopped });
}
