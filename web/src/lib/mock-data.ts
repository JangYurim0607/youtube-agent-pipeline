// 지금은 전부 메모리 목(mock) 데이터다. 실제 서비스로 가려면 아래를 Supabase 테이블로
// 교체해야 한다 (docs/admin_page_requirements.md, supabase/credit_schema.sql 참고).
// 12/4 교수님 피드백: 유튜브·빌리빌리는 공용 DB가 필요 없고 각자 Supabase를 쓴다.
// 이 credit_schema.sql 은 기존 기획안 13장의 "팀 공용 DB"(db/schema.sql)와는 별개의,
// 유튜브 쪽 결제/크레딧 전용 스키마다.

export type UsageLogEntry = {
  id: string;
  userId: string;
  userName: string;
  action: "영상 편집" | "썸네일 생성" | "대본 생성";
  creditsUsed: number;
  createdAt: string; // ISO
};

export type PricingTier = {
  id: "free" | "plus" | "pro";
  name: string;
  priceKrw: number | null; // null = 무료
  credits: number;
  perks: string[];
};

export const PRICING_TIERS: PricingTier[] = [
  {
    id: "free",
    name: "Free",
    priceKrw: 0,
    credits: 20,
    perks: ["체험용 크레딧 20개", "워터마크 포함 프리뷰(720p)", "BYOK 사용 불가"],
  },
  {
    id: "plus",
    name: "Plus",
    priceKrw: 9900,
    credits: 300,
    perks: ["크레딧 300개 (생성 약 15회분, 100크레딧=5회 기준)", "1080p 최종본 다운로드", "BYOK 폴백 사용 가능"],
  },
  {
    id: "pro",
    name: "Pro",
    priceKrw: 29900,
    credits: 1200,
    perks: ["크레딧 1200개", "우선 처리 큐", "BYOK 폴백 + 사용량 알림"],
  },
];

export const MOCK_USAGE_LOG: UsageLogEntry[] = [
  { id: "u1", userId: "demo-1", userName: "장유림", action: "영상 편집", creditsUsed: 20, createdAt: "2026-12-08T03:10:00Z" },
  { id: "u2", userId: "demo-1", userName: "장유림", action: "썸네일 생성", creditsUsed: 5, createdAt: "2026-12-08T03:12:00Z" },
  { id: "u3", userId: "demo-2", userName: "테스트 계정", action: "대본 생성", creditsUsed: 3, createdAt: "2026-12-07T10:00:00Z" },
];

// 서버 재시작하면 날아가는 인메모리 상태. 실제로는 Supabase service_status 테이블로.
export const mockServiceState = {
  generationStopped: false,
};
