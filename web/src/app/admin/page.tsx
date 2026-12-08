import { getServiceStopped, getUsageLog, isUsingRealDb } from "@/lib/db";
import StopButton from "./StopButton";
import ByokForm from "./ByokForm";

// Admin 페이지 — 장유림 담당, 12/4 회의에서 가장 어렵다고 짚은 부분.
// docs/admin_page_requirements.md 의 4개 요구사항을 이 페이지가 담는다:
// 1) 사용자별 크레딧 사용 로그  2) 긴급 생성중지 버튼
// 3) 장애 시 BYOK 폴백 입력    4) 대시보드(사용 내역)
//
// 매 요청마다 최신 상태(중지 여부·사용 로그)를 보여줘야 하는 페이지라
// 정적으로 미리 만들어 둘 수 없다. Next.js 16 Cache Components 에서
// 이런 "매번 새로 렌더링해야 하는 페이지"는 명시적으로 꺼야 한다.
export const instant = false;

export default async function AdminPage() {
  const [usageLog, stopped, realDb] = await Promise.all([
    getUsageLog(),
    getServiceStopped(),
    Promise.resolve(isUsingRealDb()),
  ]);
  const totalCredits = usageLog.reduce((sum, e) => sum + e.creditsUsed, 0);

  return (
    <main className="mx-auto max-w-4xl px-6 py-12 space-y-10">
      <header className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Admin</h1>
          <p className="text-sm text-neutral-500">
            {realDb
              ? "Supabase에 연결됨 — 실 데이터입니다."
              : "SUPABASE_URL/SUPABASE_SERVICE_ROLE_KEY 미설정 — 목(mock) 데이터입니다."}
          </p>
        </div>
        <span
          className={`text-xs rounded-full px-3 py-1 ${
            realDb ? "bg-green-100 text-green-700" : "bg-amber-100 text-amber-700"
          }`}
        >
          {realDb ? "LIVE" : "MOCK"}
        </span>
      </header>

      <section className="rounded-lg border p-5">
        <h2 className="font-semibold mb-2">긴급 생성중지</h2>
        <p className="text-sm text-neutral-600 mb-3">
          서비스 장애가 감지되면 이 버튼으로 전체 생성 요청을 즉시 멈춥니다.
        </p>
        <StopButton initialStopped={stopped} />
      </section>

      <section className="rounded-lg border p-5">
        <h2 className="font-semibold mb-2">BYOK 폴백 (장애 시 자기 API 키 사용)</h2>
        <p className="text-sm text-neutral-600 mb-3">
          서비스 장애 중에도 사용자가 자기 API 키를 넣으면 계속 쓸 수 있게 합니다.
          (아직 저장은 안 함 — 암호화 저장 설계 전 단계)
        </p>
        <ByokForm />
      </section>

      <section>
        <h2 className="font-semibold mb-3">사용 내역 (총 {totalCredits} 크레딧)</h2>
        <table className="w-full text-sm border-collapse">
          <thead>
            <tr className="border-b text-left text-neutral-500">
              <th className="py-2">사용자</th>
              <th className="py-2">작업</th>
              <th className="py-2">크레딧</th>
              <th className="py-2">시각</th>
            </tr>
          </thead>
          <tbody>
            {usageLog.map((e) => (
              <tr key={e.id} className="border-b">
                <td className="py-2">{e.userName}</td>
                <td className="py-2">{e.action}</td>
                <td className="py-2">{e.creditsUsed}</td>
                <td className="py-2 text-neutral-500">
                  {new Date(e.createdAt).toLocaleString("ko-KR")}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </main>
  );
}
