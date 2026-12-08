import { getPricingTiers } from "@/lib/db";

const FAQS = [
  {
    q: "새 영상을 만들어주나요?",
    a: "아니요. 업로드한 영상을 분석해서 자르고 이어 붙이는 편집입니다. 썸네일만 새로 생성합니다.",
  },
  {
    q: "크레딧은 어떻게 차감되나요?",
    a: "편집·대본·썸네일 생성 등 작업 단위로 차감됩니다. 정확한 비율은 요금제 페이지를 참고하세요.",
  },
  {
    q: "환불은 어떻게 하나요?",
    a: "소비자 보호 정책의 청약철회 규정을 따릅니다. 자세한 내용은 하단 정책 링크를 확인하세요.",
  },
  {
    q: "서비스 장애 시에는 어떻게 되나요?",
    a: "Admin 설정에서 자기 API 키를 등록하면(BYOK) 장애 중에도 계속 이용할 수 있습니다.",
  },
];

// YouTube 상세(후속) 페이지 — 장유림 담당 (12/4 회의 결정).
// 실제 서비스가 하는 일: 업로드된 소스를 분석해 자르고 이어 붙이는 "영상 편집"이다.
// (12/4 피드백: "영상 생성"이 아니라 "영상 편집"이 맞는 표현 — 썸네일만 이미지 "생성".)
//
// getPricingTiers() 가 실 Supabase 연결 시 DB 를 조회하는데, Next.js 16
// Cache Components 가 이걸 uncached 데이터로 보고 prerender 를 막는 경우가
// 있다(admin 페이지와 같은 원인). 요금제는 매번 최신값이어야 하므로 블로킹
// 라우트로 명시한다.
export const instant = false;

export default async function YouTubePage() {
  const tiers = await getPricingTiers();

  return (
    <main className="mx-auto max-w-3xl px-6 py-16">
      <p className="text-sm text-neutral-500 mb-2">YouTube 게임 쇼츠</p>
      <h1 className="text-3xl font-bold mb-4">로블록스 쇼츠, 트렌드 분석부터 편집까지</h1>
      <p className="text-neutral-700 mb-10">
        녹화한 게임 플레이 영상을 올리면, 에이전트가 트렌드를 분석해 기획안을 쓰고
        장면을 잘라 자막·BGM까지 붙여줍니다. 새 영상을 만들어내는 게 아니라,
        올린 소스를 편집하는 방식입니다.
      </p>

      <h2 className="text-xl font-semibold mb-4">요금제</h2>
      <div className="grid gap-4 sm:grid-cols-3 mb-12">
        {tiers.map((tier) => (
          <div key={tier.id} className="rounded-lg border p-5 flex flex-col gap-3">
            <h3 className="font-semibold">{tier.name}</h3>
            <p className="text-2xl font-bold">
              {!tier.priceKrw ? "무료" : `₩${tier.priceKrw.toLocaleString()}/월`}
            </p>
            <p className="text-sm text-neutral-500">크레딧 {tier.credits}개</p>
            <ul className="text-sm text-neutral-700 space-y-1 flex-1">
              {tier.perks.map((p) => (
                <li key={p}>· {p}</li>
              ))}
            </ul>
            <form action="/api/checkout" method="post">
              <input type="hidden" name="tier" value={tier.id} />
              <button
                type="submit"
                className="w-full rounded-md bg-black text-white py-2 text-sm"
              >
                {!tier.priceKrw ? "무료로 시작" : "업그레이드"}
              </button>
            </form>
          </div>
        ))}
      </div>

      <h2 className="text-xl font-semibold mb-4">자주 묻는 질문</h2>
      <div className="divide-y mb-10">
        {FAQS.map((f) => (
          <details key={f.q} className="py-3">
            <summary className="cursor-pointer font-medium">{f.q}</summary>
            <p className="mt-2 text-sm text-neutral-600">{f.a}</p>
          </details>
        ))}
      </div>

      <p className="text-xs text-neutral-400">
        결제: 구글 결제 링크(국제) / 알리페이·위챗페이(중국) / 카카오페이(국내) 연동 예정 —
        실제 결제 수단 연동(가맹점 키 발급 등)은 아직 안 돼 있습니다. 지금 버튼은
        목(mock) 체크아웃입니다. 이용약관·개인정보처리방침·소비자보호정책은 메인
        페이지 하단 링크를 참고하세요.
      </p>
    </main>
  );
}
