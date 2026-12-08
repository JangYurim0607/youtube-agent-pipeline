import { PRICING_TIERS } from "@/lib/mock-data";

// YouTube 상세(후속) 페이지 — 장유림 담당 (12/4 회의 결정).
// 실제 서비스가 하는 일: 업로드된 소스를 분석해 자르고 이어 붙이는 "영상 편집"이다.
// (12/4 피드백: "영상 생성"이 아니라 "영상 편집"이 맞는 표현 — 썸네일만 이미지 "생성".)
export default function YouTubePage() {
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
      <div className="grid gap-4 sm:grid-cols-3 mb-10">
        {PRICING_TIERS.map((tier) => (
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
                {tier.priceKrw === 0 ? "무료로 시작" : "업그레이드"}
              </button>
            </form>
          </div>
        ))}
      </div>

      <p className="text-xs text-neutral-400">
        결제: 구글 결제 링크(국제) / 알리페이·위챗페이(중국) / 카카오페이(국내) 연동 예정 —
        실제 결제 수단 연동(가맹점 키 발급 등)은 아직 안 돼 있습니다. 지금 버튼은
        목(mock) 체크아웃입니다.
      </p>
    </main>
  );
}
