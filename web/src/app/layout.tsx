import type { Metadata } from "next";
import "./globals.css";

// Google Fonts는 이 작업 환경 네트워크 정책상 빌드 때 못 받아와서 시스템 폰트로 둔다.
// 실제 배포 환경(Vercel 등)에서는 next/font/google 로 되돌려도 된다.

export const metadata: Metadata = {
  title: "YouTube 쇼츠 — 인스피레이션 플랫폼",
  description: "로블록스 게임 쇼츠 자동 편집 · Admin",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="ko" className="h-full antialiased">
      <body className="min-h-full flex flex-col font-sans">{children}</body>
    </html>
  );
}
