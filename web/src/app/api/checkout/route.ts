import { NextResponse } from "next/server";

// 목(mock) 체크아웃. 실제 카드결제·토큰 발급은 여기서 하지 않는다.
// (Claude는 실제 결제 수단을 입력/실행하지 않음 — 이 라우트는 UI 흐름만 보여주는 자리표시자.)
//
// 실제 연동 시 해야 할 일 (12/4 회의 기준):
// - 구글 결제 링크(국제) 생성 API 연동
// - 중국향: 알리페이/위챗페이 가맹점 키 발급 후 연동
// - 국내: 카카오페이 가맹점 키 발급 후 연동
// - 결제 성공 웹훅 → credit_usage_log / credit_balances 테이블 갱신 (supabase/credit_schema.sql)
export async function POST(req: Request) {
  const form = await req.formData();
  const tier = form.get("tier");

  return NextResponse.json(
    {
      status: "not_configured",
      tier,
      message:
        "결제 수단이 아직 연동되지 않았습니다. 실제 카드 정보나 결제는 처리하지 않습니다.",
    },
    { status: 501 },
  );
}
