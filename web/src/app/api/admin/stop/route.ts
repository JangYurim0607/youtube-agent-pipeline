import { NextResponse } from "next/server";
import { mockServiceState } from "@/lib/mock-data";

// 긴급 생성중지 — 12/4 피드백: "서비스 장애 시 바로 멈출 수 있어야 한다".
// 지금은 인메모리 플래그만 뒤집는다. 실제로는 생성 작업 큐(worker)에 중지 신호를
// 보내고 supabase service_status 테이블에 기록해야 한다.
export async function POST() {
  mockServiceState.generationStopped = !mockServiceState.generationStopped;
  return NextResponse.json({ generationStopped: mockServiceState.generationStopped });
}

export async function GET() {
  return NextResponse.json({ generationStopped: mockServiceState.generationStopped });
}
