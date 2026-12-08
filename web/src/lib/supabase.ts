import { createClient, SupabaseClient } from "@supabase/supabase-js";

// 유튜브 전용 Supabase(web/supabase/credit_schema.sql). 기획안 13장 "팀 공용 DB"와는
// 별개 — 12/8 확인: 당장은 공용 DB 안 쓰고 이 프로젝트만 쓴다.
//
// 서버에서만 쓴다 (service role key는 API route/서버 컴포넌트에서만, 클라이언트 번들에
// 노출되지 않음 — NEXT_PUBLIC_ 접두사를 붙이지 않았다).
let cached: SupabaseClient | null | undefined;

export function getServerSupabase(): SupabaseClient | null {
  if (cached !== undefined) return cached;

  const url = process.env.SUPABASE_URL;
  const key = process.env.SUPABASE_SERVICE_ROLE_KEY;

  if (!url || !key) {
    // 환경변수가 없으면 null을 돌려준다 — 호출하는 쪽에서 mock-data로 폴백한다.
    cached = null;
    return cached;
  }

  cached = createClient(url, key, { auth: { persistSession: false } });
  return cached;
}
