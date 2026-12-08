-- 유튜브 쪽 결제/크레딧 전용 스키마. ../../db/schema.sql(기획안 13장, 팀 공용 DB)와는
-- 별개다 — 12/4 교수님 피드백: "공동 DB 필요 없음, 각자 Supabase 쓰면 됨"에 따라
-- 유튜브 파트 전용 Supabase 프로젝트에만 적용한다.
--
-- 적용 전 체크:
-- - pgcrypto 확장 (BYOK 키 암호화용): create extension if not exists pgcrypto;
-- - service role 키는 서버에서만 쓴다 (AGENTS.md 14번 규칙과 동일).

create table if not exists users (
  id          uuid primary key default gen_random_uuid(),
  email       text unique not null,
  display_name text,
  created_at  timestamptz not null default now()
);

create table if not exists pricing_tiers (
  id          text primary key,              -- 'free' | 'plus' | 'pro'
  name        text not null,
  price_krw   integer,                       -- null = 무료
  credits     integer not null,
  created_at  timestamptz not null default now()
);

create table if not exists credit_balances (
  user_id     uuid primary key references users(id) on delete cascade,
  tier_id     text not null references pricing_tiers(id),
  balance     integer not null default 0,
  updated_at  timestamptz not null default now()
);

create table if not exists credit_usage_log (
  id            bigserial primary key,
  user_id       uuid not null references users(id) on delete cascade,
  action        text not null check (action in ('video_edit', 'thumbnail_gen', 'script_gen')),
  credits_used  integer not null,
  run_id        text,                        -- runs/<run_id> 와 연결 (있으면)
  created_at    timestamptz not null default now()
);

-- 결제(토큰/크레딧 충전) 기록. 실제 PG 웹훅이 여기에 insert 한다.
create table if not exists payments (
  id            bigserial primary key,
  user_id       uuid not null references users(id) on delete cascade,
  provider      text not null check (provider in ('google_pay_link', 'alipay', 'wechat_pay', 'kakao_pay')),
  amount_krw    integer not null,
  credits_granted integer not null,
  provider_ref  text,                        -- PG사 거래 ID
  status        text not null default 'pending' check (status in ('pending', 'succeeded', 'failed')),
  created_at    timestamptz not null default now()
);

-- BYOK 폴백용 사용자 API 키. 반드시 암호화해서 저장 (평문 금지).
create table if not exists user_api_keys (
  user_id       uuid primary key references users(id) on delete cascade,
  encrypted_key bytea not null,              -- pgp_sym_encrypt(key, app_secret) 로 저장
  provider      text not null default 'openai',
  created_at    timestamptz not null default now()
);

-- 긴급 생성중지 플래그. Admin 페이지의 "전체 생성 중지" 버튼이 여기를 갱신.
create table if not exists service_status (
  id                 int primary key default 1 check (id = 1),  -- 싱글턴 행
  generation_stopped boolean not null default false,
  updated_by         text,
  updated_at         timestamptz not null default now()
);

insert into pricing_tiers (id, name, price_krw, credits) values
  ('free', 'Free', null, 20),
  ('plus', 'Plus', 9900, 300),
  ('pro',  'Pro',  29900, 1200)
on conflict (id) do nothing;

insert into service_status (id, generation_stopped) values (1, false)
on conflict (id) do nothing;
