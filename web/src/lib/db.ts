import { getServerSupabase } from "./supabase";
import {
  MOCK_USAGE_LOG,
  PRICING_TIERS,
  mockServiceState,
  type PricingTier,
  type UsageLogEntry,
} from "./mock-data";

// 데이터 접근 계층. SUPABASE_URL/SUPABASE_SERVICE_ROLE_KEY 환경변수가 설정돼 있으면
// 실제 web/supabase/credit_schema.sql 테이블을 쓰고, 없으면 mock-data.ts로 폴백한다.
// (.env.local 에 키를 넣으면 코드 수정 없이 바로 실 데이터로 전환된다.)

export async function getPricingTiers(): Promise<PricingTier[]> {
  const sb = getServerSupabase();
  if (!sb) return PRICING_TIERS;

  const { data, error } = await sb
    .from("pricing_tiers")
    .select("id, name, price_krw, credits")
    .order("price_krw", { ascending: true, nullsFirst: true });

  if (error || !data) return PRICING_TIERS;

  return data.map((row) => ({
    id: row.id as PricingTier["id"],
    name: row.name,
    priceKrw: row.price_krw,
    credits: row.credits,
    perks: PRICING_TIERS.find((t) => t.id === row.id)?.perks ?? [],
  }));
}

export async function getUsageLog(): Promise<UsageLogEntry[]> {
  const sb = getServerSupabase();
  if (!sb) return MOCK_USAGE_LOG;

  const { data, error } = await sb
    .from("credit_usage_log")
    .select("id, action, credits_used, created_at, users(display_name)")
    .order("created_at", { ascending: false })
    .limit(50);

  if (error || !data) return MOCK_USAGE_LOG;

  const actionLabel: Record<string, UsageLogEntry["action"]> = {
    video_edit: "영상 편집",
    thumbnail_gen: "썸네일 생성",
    script_gen: "대본 생성",
  };

  return data.map((row) => {
    const user = Array.isArray(row.users) ? row.users[0] : row.users;
    return {
      id: String(row.id),
      userId: "",
      userName: user?.display_name ?? "알 수 없음",
      action: actionLabel[row.action] ?? "영상 편집",
      creditsUsed: row.credits_used,
      createdAt: row.created_at,
    };
  });
}

export async function getServiceStopped(): Promise<boolean> {
  const sb = getServerSupabase();
  if (!sb) return mockServiceState.generationStopped;

  const { data, error } = await sb
    .from("service_status")
    .select("generation_stopped")
    .eq("id", 1)
    .single();

  if (error || !data) return mockServiceState.generationStopped;
  return data.generation_stopped;
}

export async function setServiceStopped(stopped: boolean): Promise<boolean> {
  const sb = getServerSupabase();
  if (!sb) {
    mockServiceState.generationStopped = stopped;
    return stopped;
  }

  const { error } = await sb
    .from("service_status")
    .update({ generation_stopped: stopped, updated_at: new Date().toISOString() })
    .eq("id", 1);

  if (error) {
    // 쓰기 실패해도 조회는 되게 메모리 상태는 같이 맞춰 둔다.
    mockServiceState.generationStopped = stopped;
  }
  return stopped;
}

export function isUsingRealDb(): boolean {
  return getServerSupabase() !== null;
}
