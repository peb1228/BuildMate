# Build Mate 기능명세서

## 문서 정보

| 항목 | 내용 |
|------|------|
| 프로젝트명 | Build Mate (AI 기반 PC 부품 추천 시스템) |
| 문서 버전 | 1.0 |
| 작성일 | 2026-02-09 |
| 개발 기간 | 2025년 9월 ~ 2025년 11월 (2025.09.29 ~ 2025.11.21) |
| 개발 인원 | 6명 (김승민 총괄기획, 박은비 프론트엔드, 이준일 프론트엔드, 김다흰 백엔드, 이정원 백엔드, 최선임 기획/DB) |

---

## 목차

1. [PC 추천 (채팅)](#1-pc-추천-채팅)
2. [슬롯 기반 추천](#2-슬롯-기반-추천)
3. [빌드 설명 생성](#3-빌드-설명-생성)
4. [단일 부품 추천](#4-단일-부품-추천)
5. [시스템 상태 확인](#5-시스템-상태-확인)

---

## 1. PC 추천 (채팅)

### 1.1 텍스트 기반 PC 추천

| 항목 | 내용 |
|------|------|
| 기능 ID | FN-REC-001 |
| API 엔드포인트 | `POST /recommend` |
| 접근 권한 | Public |

#### 입력 항목

| 필드명 | 타입 | 필수 | 설명 |
|--------|------|------|------|
| text | String | O | 사용자의 PC 요구사항 자연어 텍스트 (한국어) |

#### 처리 로직

1. 사용자 자연어 입력을 OpenAI GPT-4o-mini로 전달
2. LLM이 슬롯 추출 수행 (purpose, budget, constraints, priorities, fixed_parts)
3. purpose에 따라 budget band 결정 (7개 용도 카테고리)
4. 부품 카탈로그에서 예산/브랜드/재고 기준 사전 필터링
5. Beam Search 알고리즘으로 후보 빌드 생성 (beam_width=50, topk=6)
6. 하드웨어 호환성 규칙 검증 (CPU-MB 소켓, RAM-MB DDR, GPU-MB PCIe, GPU-CASE 길이, COOLER-CASE 높이, PSU 전력)
7. Multi-factor 스코어링 (프로필 가중치, GPU 벤치마크, 가성비, TDP 페널티)
8. 상위 빌드 결과 반환

#### 출력

| 상태 | 응답 |
|------|------|
| 성공 | `200 OK` + 추천 빌드 목록 (부품 구성, 총 가격, 호환성 정보, 점수) |
| 슬롯 추출 실패 | `400 Bad Request` + 오류 메시지 |
| 서버 오류 | `500 Internal Server Error` + 오류 메시지 |

---

### 1.2 채팅 기반 통합 추천

| 항목 | 내용 |
|------|------|
| 기능 ID | FN-REC-002 |
| API 엔드포인트 | `POST /recommend-chat` |
| 접근 권한 | Public |

#### 입력 항목

| 필드명 | 타입 | 필수 | 설명 |
|--------|------|------|------|
| text | String | O | 사용자의 PC 요구사항 자연어 텍스트 (한국어) |

#### 처리 로직

1. LLM 슬롯 추출 수행
2. 추출된 슬롯 기반 추천 엔진 실행
3. 추천 결과에 대한 LLM 설명 생성
4. 사용자 입력 + AI 응답을 MySQL `chat_messages` 테이블에 저장
5. 슬롯 + 추천 결과 + 설명을 통합 응답으로 반환

#### 출력

| 상태 | 응답 |
|------|------|
| 성공 | `200 OK` + `{ slots, builds, explanation }` |
| 실패 | `400 Bad Request` + 오류 메시지 |

---

## 2. 슬롯 기반 추천

### 2.1 사전 추출 슬롯 기반 추천

| 항목 | 내용 |
|------|------|
| 기능 ID | FN-SLOT-001 |
| API 엔드포인트 | `POST /recommend-multi` |
| 접근 권한 | Public |

#### 입력 항목

| 필드명 | 타입 | 필수 | 설명 |
|--------|------|------|------|
| purpose | String | O | 용도 카테고리 (gaming_entry, gaming_mid, gaming_high, gaming_ultra, office_basic, office_heavy, creator, ai) |
| budget | INT | X | 예산 (원) |
| constraints | Object | X | 제약 조건 (브랜드 선호 등) |
| priorities | List | X | 우선순위 항목 |
| fixed_parts | Object | X | 고정 부품 지정 |

#### 처리 로직

1. 전달받은 슬롯 값으로 직접 추천 엔진 실행 (LLM 슬롯 추출 단계 생략)
2. Budget band 시스템으로 용도별 최소/최대 예산 및 부품별 가격 상한 결정
3. 사전 필터링 → Beam Search → 호환성 검증 → 스코어링
4. 상위 빌드 결과 반환

#### Budget Band 매핑

| 용도 카테고리 | 설명 |
|--------------|------|
| gaming_entry | 게이밍 입문 |
| gaming_mid | 게이밍 중급 |
| gaming_high | 게이밍 고급 |
| gaming_ultra | 게이밍 울트라 |
| office_basic | 사무 기본 |
| office_heavy | 사무 고급 |
| creator | 크리에이터 |
| ai | AI/딥러닝 |

#### 출력

| 상태 | 응답 |
|------|------|
| 성공 | `200 OK` + 추천 빌드 목록 (최대 6개) |
| 검증 실패 | `422 Unprocessable Entity` + 필드별 오류 메시지 |

---

## 3. 빌드 설명 생성

### 3.1 LLM 빌드 설명

| 항목 | 내용 |
|------|------|
| 기능 ID | FN-EXP-001 |
| API 엔드포인트 | `POST /explain` |
| 접근 권한 | Public |

#### 입력 항목

| 필드명 | 타입 | 필수 | 설명 |
|--------|------|------|------|
| builds | List | O | 추천된 빌드 목록 |
| purpose | String | O | 사용 용도 |
| budget | INT | X | 예산 |

#### 처리 로직

1. 추천된 빌드 구성 정보를 OpenAI GPT-4o-mini에 전달
2. 사용자 용도와 예산 컨텍스트를 포함하여 프롬프트 구성
3. LLM이 각 빌드에 대한 한국어 설명 생성 (부품 선정 이유, 장단점, 용도 적합성)
4. 생성된 설명 반환

#### 출력

| 상태 | 응답 |
|------|------|
| 성공 | `200 OK` + 빌드별 한국어 설명 텍스트 |
| LLM 오류 | `500 Internal Server Error` + 오류 메시지 |

---

## 4. 단일 부품 추천

### 4.1 개별 부품 추천

| 항목 | 내용 |
|------|------|
| 기능 ID | FN-PART-001 |
| API 엔드포인트 | `POST /recommend-part` |
| 접근 권한 | Public |

#### 입력 항목

| 필드명 | 타입 | 필수 | 설명 |
|--------|------|------|------|
| part_type | String | O | 부품 종류 (CPU, GPU, MB, RAM, PSU, Case, Cooler, SSD, HDD) |
| budget | INT | X | 예산 (원) |
| constraints | Object | X | 제약 조건 (브랜드 선호, 호환성 조건 등) |

#### 처리 로직

1. 지정된 부품 종류의 카탈로그에서 필터링
2. 예산 범위 내 부품 선별
3. 제약 조건 적용 (브랜드, 소켓, DDR 규격 등)
4. 스코어링 후 상위 부품 반환

#### 지원 부품 종류 (9종)

| 부품 코드 | 설명 |
|----------|------|
| CPU | 프로세서 |
| GPU | 그래픽카드 |
| MB | 메인보드 |
| RAM | 메모리 |
| PSU | 파워서플라이 |
| Case | 케이스 |
| Cooler | 쿨러 |
| SSD | SSD 저장장치 |
| HDD | HDD 저장장치 |

#### 출력

| 상태 | 응답 |
|------|------|
| 성공 | `200 OK` + 추천 부품 목록 (이름, 가격, 사양, 점수) |
| 부품 타입 오류 | `400 Bad Request` + "지원하지 않는 부품 종류입니다." |

---

## 5. 시스템 상태 확인

### 5.1 헬스체크

| 항목 | 내용 |
|------|------|
| 기능 ID | FN-SYS-001 |
| API 엔드포인트 | `GET /health` |
| 접근 권한 | Public |

- 시스템 상태 확인용 엔드포인트
- 응답: `200 OK` + `{ "status": "ok" }`

---

## 부록 A: 추천 엔진 상세

### A.1 슬롯 추출 (LLM)

| 슬롯 | 타입 | 설명 |
|------|------|------|
| purpose | String | 용도 카테고리 (8종) |
| budget | INT | 예산 (원) |
| constraints | Object | 브랜드 선호, 특정 부품 제외 등 |
| priorities | List | 우선순위 항목 (성능, 가격, 소음 등) |
| fixed_parts | Object | 사용자가 지정한 고정 부품 |

### A.2 호환성 규칙

| 규칙 ID | 부품 조합 | 검증 항목 |
|---------|----------|----------|
| COMPAT-001 | CPU ↔ MB | 소켓 호환 (LGA1700, AM5 등) |
| COMPAT-002 | RAM ↔ MB | DDR 규격 호환 (DDR4, DDR5) |
| COMPAT-003 | GPU ↔ MB | PCIe 슬롯 호환 |
| COMPAT-004 | GPU ↔ Case | GPU 길이 ≤ 케이스 최대 GPU 길이 |
| COMPAT-005 | Cooler ↔ Case | 쿨러 높이 ≤ 케이스 최대 쿨러 높이 |
| COMPAT-006 | PSU ↔ 전체 | PSU 출력 ≥ 시스템 총 TDP |

### A.3 스코어링 요소

| 요소 | 설명 |
|------|------|
| 프로필 가중치 | 용도별 부품 중요도 (gaming: GPU 우선, office: CPU 우선 등) |
| GPU 벤치마크 | GPU 성능 벤치마크 점수 반영 |
| 가성비 | 가격 대비 성능 비율 |
| TDP 페널티 | 과도한 전력 소모 시 감점 |

### A.4 Beam Search 파라미터

| 파라미터 | 값 | 설명 |
|---------|-----|------|
| beam_width | 50 | 탐색 폭 (동시 후보 수) |
| topk | 6 | 최종 반환 빌드 수 |

---

## 부록 B: 데이터 카탈로그

### B.1 부품 데이터

| 항목 | 내용 |
|------|------|
| 데이터 형식 | JSONL |
| 총 항목 수 | 23,253 |
| 부품 종류 | 9종 (CPU, GPU, MB, RAM, PSU, Case, Cooler, SSD, HDD) |

---

## 부록 C: API 엔드포인트 요약

| Endpoint | Method | 설명 |
|----------|--------|------|
| /health | GET | 시스템 상태 확인 |
| /recommend | POST | 텍스트 기반 PC 추천 |
| /recommend-multi | POST | 사전 추출 슬롯 기반 추천 |
| /recommend-chat | POST | 채팅 통합 추천 (슬롯 추출 + 추천 + 설명) |
| /explain | POST | LLM 빌드 설명 생성 |
| /recommend-part | POST | 단일 부품 추천 |

---

## 부록 D: 에러 코드

| HTTP 코드 | 상황 | 설명 |
|----------|------|------|
| 200 | 성공 | 요청 처리 완료 |
| 400 | 잘못된 요청 | 입력값 검증 실패, 슬롯 추출 실패 |
| 422 | 처리 불가 | 요청 형식 오류 (Pydantic 검증 실패) |
| 500 | 서버 오류 | 내부 서버 오류 (LLM 호출 실패, 추천 엔진 오류 등) |

---

## 부록 E: 데이터베이스

### E.1 채팅 이력 (chat_messages)

| 컬럼명 | 타입 | 제약조건 | 설명 |
|--------|------|---------|------|
| id | INT | PK, AUTO_INCREMENT | 메시지 ID |
| user_input | TEXT | NOT NULL | 사용자 입력 텍스트 |
| bot_response | TEXT | NOT NULL | AI 응답 텍스트 |
| created_at | DATETIME | DEFAULT CURRENT_TIMESTAMP | 생성 시각 |

---

## 문서 이력

| 버전 | 변경일 | 변경 내용 |
|------|--------|----------|
| 1.0 | 2026-02-09 | 최초 작성 |
