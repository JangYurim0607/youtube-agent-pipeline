import { NextResponse } from "next/server";

// BYOK(Bring Your Own Key) 폴백 — 12/4 피드백: "서비스 장애 시 사용자가 자기
// API 키를 넣어서 계속 쓸 수 있는 옵션".
//
// 지금은 저장하지 않고 형식만 검증한다. 실제로는:
// - 키를 평문으로 로그에 남기지 말 것
// - Supabase에 저장할 때는 pgcrypto 등으로 암호화해서 저장 (user_api_keys 테이블, supabase/credit_schema.sql)
// - 서버에서만 복호화해서 쓰고, 관리자 화면에도 평문으로 다시 보여주지 말 것(마스킹만)
export async function POST(req: Request) {
  const { apiKey } = (await req.json()) as { apiKey?: string };

  if (!apiKey || apiKey.trim().length < 10) {
    return NextResponse.json({ error: "유효하지 않은 키 형식입니다." }, { status: 400 });
  }

  return NextResponse.json({
    status: "not_persisted",
    masked: `${apiKey.slice(0, 4)}...${apiKey.slice(-4)}`,
    message: "현재는 저장하지 않습니다. 실제 저장 전 암호화 설계가 필요합니다.",
  });
}
