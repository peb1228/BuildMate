# Build Mate 유스케이스 다이어그램

## 문서 정보

| 항목 | 내용 |
|------|------|
| 프로젝트명 | Build Mate (AI 기반 PC 부품 추천 시스템) |
| 문서 버전 | 1.0 |
| 작성일 | 2026-02-09 |
| 개발 기간 | 2025년 9월 ~ 2025년 11월 (2025.09.29 ~ 2025.11.21) |
| 개발 인원 | 6명 (김승민 총괄기획, 박은비 프론트엔드, 이준일 프론트엔드, 김다흰 백엔드, 이정원 백엔드, 최선임 기획/DB) |

---

## 1. 액터 정의

### 1.1 액터 목록

| 액터 | 설명 |
|------|------|
| **사용자 (User)** | PC 추천을 요청하는 일반 사용자. 자연어로 요구사항을 입력하고 추천 결과를 확인한다 |
| **AI 시스템** | LLM 슬롯 추출 + 추천 엔진 + LLM 설명 생성을 수행하는 백엔드 AI 서비스 |
| **관리자 (Admin)** | 시스템 관리를 수행하는 운영자. 부품 데이터 갱신, 시스템 모니터링 등을 담당한다 |

### 1.2 액터 관계

```
        ┌──────────┐
        │  사용자   │
        └────┬─────┘
             │ 요청/응답
        ┌────▼─────┐
        │ AI 시스템 │
        └──────────┘

        ┌──────────┐
        │  관리자   │ (데이터 갱신, 시스템 관리)
        └──────────┘
```

---

## 2. 전체 시스템 유스케이스 다이어그램

```mermaid
graph TB
    subgraph Actors
        User((사용자))
        AI((AI 시스템))
        Admin((관리자))
    end

    subgraph PC 추천 기능
        UC1[자연어 PC 추천 요청]
        UC2[슬롯 기반 직접 추천]
        UC3[채팅 통합 추천]
        UC4[빌드 설명 요청]
        UC5[단일 부품 추천]
    end

    subgraph 시스템 관리
        UC6[시스템 상태 확인]
        UC7[부품 데이터 갱신]
    end

    User --> UC1
    User --> UC2
    User --> UC3
    User --> UC4
    User --> UC5
    User --> UC6

    Admin --> UC7
    Admin --> UC6

    UC1 --> AI
    UC2 --> AI
    UC3 --> AI
    UC4 --> AI
    UC5 --> AI
```

---

## 3. 상세 유스케이스 다이어그램

### 3.1 자연어 PC 추천 시스템

```mermaid
graph LR
    subgraph 액터
        User((사용자))
        AI((AI 시스템))
    end

    subgraph 자연어 추천 유스케이스
        UC1[자연어 입력]
        UC1_1[LLM 슬롯 추출]
        UC1_2[Budget Band 결정]
        UC1_3[부품 사전 필터링]
        UC1_4[Beam Search 후보 생성]
        UC1_5[호환성 검증]
        UC1_6[Multi-factor 스코어링]
    end

    User --> UC1
    UC1 --> AI

    UC1 -.->|include| UC1_1
    UC1_1 -.->|include| UC1_2
    UC1_2 -.->|include| UC1_3
    UC1_3 -.->|include| UC1_4
    UC1_4 -.->|include| UC1_5
    UC1_5 -.->|include| UC1_6
```

#### 유스케이스 명세: 자연어 PC 추천 (UC-REC-001)

| 항목 | 내용 |
|------|------|
| **유스케이스 ID** | UC-REC-001 |
| **유스케이스명** | 자연어 PC 추천 |
| **액터** | 사용자 (User), AI 시스템 |
| **관련 요구사항** | UR-001, UR-002, UR-003 |
| **사전조건** | - 시스템 정상 가동 상태<br>- 부품 카탈로그 데이터 로드 완료 (23,253건) |
| **사후조건** | - 추천 빌드 목록 반환 (최대 6개)<br>- 각 빌드의 부품 구성, 총 가격, 호환성 정보 포함 |
| **기본 흐름** | 1. 사용자가 자연어로 PC 요구사항을 입력한다 (예: "게임용 150만원 컴퓨터 추천해줘")<br>2. AI 시스템이 GPT-4o-mini로 슬롯을 추출한다 (purpose, budget, constraints, priorities, fixed_parts)<br>3. 시스템이 purpose에 따라 Budget Band를 결정한다<br>4. 시스템이 예산/브랜드/재고 기준으로 부품을 사전 필터링한다<br>5. 시스템이 Beam Search로 후보 빌드를 생성한다 (beam_width=50)<br>6. 시스템이 하드웨어 호환성 규칙을 검증한다<br>7. 시스템이 Multi-factor 스코어링으로 빌드를 평가한다<br>8. 시스템이 상위 6개 빌드를 사용자에게 반환한다 |
| **대안 흐름** | 2a. LLM 슬롯 추출에 실패한 경우<br>&nbsp;&nbsp;&nbsp;→ "요구사항을 정확히 분석할 수 없습니다" 오류 반환<br>5a. 예산 범위 내 후보가 부족한 경우<br>&nbsp;&nbsp;&nbsp;→ 예산 범위를 확장하여 재탐색 |
| **예외 흐름** | - OpenAI API 호출 실패 시 서버 오류 반환<br>- 카탈로그 데이터 미로드 시 서버 오류 반환 |

---

### 3.2 채팅 통합 추천 시스템

```mermaid
graph LR
    subgraph 액터
        User((사용자))
        AI((AI 시스템))
    end

    subgraph 채팅 추천 유스케이스
        UC1[채팅 메시지 입력]
        UC1_1[LLM 슬롯 추출]
        UC1_2[추천 엔진 실행]
        UC1_3[LLM 설명 생성]
        UC1_4[채팅 이력 저장]
    end

    User --> UC1
    UC1 --> AI

    UC1 -.->|include| UC1_1
    UC1 -.->|include| UC1_2
    UC1 -.->|include| UC1_3
    UC1 -.->|include| UC1_4
```

#### 유스케이스 명세: 채팅 통합 추천 (UC-REC-002)

| 항목 | 내용 |
|------|------|
| **유스케이스 ID** | UC-REC-002 |
| **유스케이스명** | 채팅 통합 추천 |
| **액터** | 사용자 (User), AI 시스템 |
| **관련 요구사항** | UR-001, UR-002, UR-003, UR-004 |
| **사전조건** | - 시스템 정상 가동 상태<br>- 부품 카탈로그 데이터 로드 완료<br>- MySQL DB 연결 상태 |
| **사후조건** | - 추천 빌드 목록 + LLM 설명 반환<br>- 채팅 이력 DB 저장 |
| **기본 흐름** | 1. 사용자가 채팅 인터페이스에서 자연어로 PC 요구사항을 입력한다<br>2. AI 시스템이 GPT-4o-mini로 슬롯을 추출한다<br>3. 추출된 슬롯으로 추천 엔진을 실행하여 빌드를 생성한다<br>4. AI 시스템이 추천 결과에 대한 한국어 설명을 생성한다<br>5. 시스템이 사용자 입력(user_input)과 AI 응답(bot_response)을 chat_messages 테이블에 저장한다<br>6. 시스템이 슬롯 + 빌드 + 설명을 통합하여 사용자에게 반환한다 |
| **대안 흐름** | 2a. 슬롯 추출 실패 시<br>&nbsp;&nbsp;&nbsp;→ 오류 메시지 반환, 채팅 이력에 오류 기록<br>4a. 설명 생성 실패 시<br>&nbsp;&nbsp;&nbsp;→ 빌드 결과만 반환 (설명 없이) |
| **예외 흐름** | - DB 연결 실패 시 채팅 이력 저장 생략, 추천 결과만 반환 |

---

### 3.3 슬롯 기반 직접 추천

```mermaid
graph LR
    subgraph 액터
        User((사용자))
        AI((AI 시스템))
    end

    subgraph 슬롯 추천 유스케이스
        UC1[슬롯 직접 입력]
        UC1_1[Budget Band 결정]
        UC1_2[부품 필터링]
        UC1_3[Beam Search]
        UC1_4[호환성 검증]
        UC1_5[스코어링]
    end

    User --> UC1
    UC1 --> AI

    UC1 -.->|include| UC1_1
    UC1_1 -.->|include| UC1_2
    UC1_2 -.->|include| UC1_3
    UC1_3 -.->|include| UC1_4
    UC1_4 -.->|include| UC1_5
```

#### 유스케이스 명세: 슬롯 기반 직접 추천 (UC-REC-003)

| 항목 | 내용 |
|------|------|
| **유스케이스 ID** | UC-REC-003 |
| **유스케이스명** | 슬롯 기반 직접 추천 |
| **액터** | 사용자 (User), AI 시스템 |
| **관련 요구사항** | UR-002, UR-003 |
| **사전조건** | - 시스템 정상 가동 상태<br>- 사용자가 슬롯 값을 사전에 파악하고 있음 |
| **사후조건** | - 추천 빌드 목록 반환 (최대 6개) |
| **기본 흐름** | 1. 사용자(또는 프론트엔드)가 미리 추출된 슬롯 값을 직접 전송한다<br>&nbsp;&nbsp;&nbsp;- purpose: 용도 카테고리<br>&nbsp;&nbsp;&nbsp;- budget: 예산<br>&nbsp;&nbsp;&nbsp;- constraints: 제약 조건<br>&nbsp;&nbsp;&nbsp;- priorities: 우선순위<br>&nbsp;&nbsp;&nbsp;- fixed_parts: 고정 부품<br>2. 시스템이 LLM 호출 없이 바로 추천 엔진을 실행한다<br>3. Budget Band 결정 → 사전 필터링 → Beam Search → 호환성 검증 → 스코어링<br>4. 상위 빌드 결과를 반환한다 |
| **대안 흐름** | 1a. purpose 값이 유효하지 않은 경우<br>&nbsp;&nbsp;&nbsp;→ 422 오류 반환 |
| **비고** | LLM 호출 비용 없이 빠른 추천 가능. 프론트엔드에서 이미 슬롯을 추출한 경우 사용 |

---

### 3.4 빌드 설명 생성

```mermaid
graph LR
    subgraph 액터
        User((사용자))
        AI((AI 시스템))
    end

    subgraph 설명 생성 유스케이스
        UC1[빌드 설명 요청]
        UC1_1[빌드 정보 분석]
        UC1_2[LLM 설명 생성]
    end

    User --> UC1
    UC1 --> AI

    UC1 -.->|include| UC1_1
    UC1 -.->|include| UC1_2
```

#### 유스케이스 명세: 빌드 설명 생성 (UC-EXP-001)

| 항목 | 내용 |
|------|------|
| **유스케이스 ID** | UC-EXP-001 |
| **유스케이스명** | LLM 빌드 설명 생성 |
| **액터** | 사용자 (User), AI 시스템 |
| **관련 요구사항** | UR-004 |
| **사전조건** | - 추천된 빌드 결과 존재 |
| **사후조건** | - 각 빌드에 대한 한국어 설명 생성 |
| **기본 흐름** | 1. 사용자가 추천된 빌드 목록에 대한 설명을 요청한다<br>2. 시스템이 빌드 구성 정보(부품 목록, 가격, 사양)를 분석한다<br>3. AI 시스템이 GPT-4o-mini로 한국어 설명을 생성한다<br>&nbsp;&nbsp;&nbsp;- 각 부품의 선정 이유<br>&nbsp;&nbsp;&nbsp;- 빌드의 장단점<br>&nbsp;&nbsp;&nbsp;- 용도 적합성 평가<br>4. 생성된 설명을 사용자에게 반환한다 |
| **대안 흐름** | 3a. LLM 호출 실패 시<br>&nbsp;&nbsp;&nbsp;→ "설명 생성에 실패했습니다" 오류 반환 |

---

### 3.5 단일 부품 추천

```mermaid
graph LR
    subgraph 액터
        User((사용자))
        AI((AI 시스템))
    end

    subgraph 단일 부품 유스케이스
        UC1[부품 추천 요청]
        UC1_1[카탈로그 필터링]
        UC1_2[스코어링 및 정렬]
    end

    User --> UC1
    UC1 --> AI

    UC1 -.->|include| UC1_1
    UC1 -.->|include| UC1_2
```

#### 유스케이스 명세: 단일 부품 추천 (UC-PART-001)

| 항목 | 내용 |
|------|------|
| **유스케이스 ID** | UC-PART-001 |
| **유스케이스명** | 단일 부품 추천 |
| **액터** | 사용자 (User), AI 시스템 |
| **관련 요구사항** | UR-005 |
| **사전조건** | - 시스템 정상 가동 상태<br>- 부품 카탈로그 데이터 로드 완료 |
| **사후조건** | - 추천 부품 목록 반환 |
| **기본 흐름** | 1. 사용자가 부품 종류를 지정한다 (CPU, GPU, MB, RAM, PSU, Case, Cooler, SSD, HDD)<br>2. 사용자가 예산과 제약 조건을 입력한다 (선택사항)<br>3. 시스템이 해당 부품 카탈로그에서 조건에 맞는 부품을 필터링한다<br>4. 시스템이 스코어링 후 상위 부품을 반환한다 |
| **대안 흐름** | 1a. 지원하지 않는 부품 종류 입력 시<br>&nbsp;&nbsp;&nbsp;→ "지원하지 않는 부품 종류입니다" 오류 반환<br>3a. 조건에 맞는 부품이 없는 경우<br>&nbsp;&nbsp;&nbsp;→ 빈 목록 반환 또는 예산 범위 확장 제안 |
| **비고** | 지원 부품 9종: CPU, GPU, MB, RAM, PSU, Case, Cooler, SSD, HDD |

---

### 3.6 시스템 관리

```mermaid
graph LR
    subgraph 액터
        Admin((관리자))
    end

    subgraph 시스템 관리 유스케이스
        UC1[시스템 상태 확인]
        UC2[부품 데이터 갱신]
        UC2_1[JSONL 카탈로그 업데이트]
        UC2_2[데이터 재로드]
    end

    Admin --> UC1
    Admin --> UC2

    UC2 -.->|include| UC2_1
    UC2 -.->|include| UC2_2
```

#### 유스케이스 명세: 부품 데이터 갱신 (UC-ADM-001)

| 항목 | 내용 |
|------|------|
| **유스케이스 ID** | UC-ADM-001 |
| **유스케이스명** | 부품 데이터 갱신 |
| **액터** | 관리자 (Admin) |
| **관련 요구사항** | UR-006 |
| **사전조건** | - 관리자 권한 보유<br>- 갱신할 JSONL 카탈로그 파일 준비 |
| **사후조건** | - 부품 카탈로그 데이터 최신화<br>- 추천 엔진에 반영 |
| **기본 흐름** | 1. 관리자가 최신 부품 데이터(JSONL)를 준비한다<br>2. 기존 카탈로그 파일을 교체한다<br>3. 시스템을 재시작하여 데이터를 재로드한다<br>4. 시스템이 23,253건 이상의 부품 데이터를 메모리에 로드한다 |

---

## 4. 유스케이스 매트릭스

### 4.1 액터별 유스케이스 매핑

| 유스케이스 | User | AI 시스템 | Admin |
|-----------|:----:|:---------:|:-----:|
| 자연어 PC 추천 | O | O | - |
| 채팅 통합 추천 | O | O | - |
| 슬롯 기반 직접 추천 | O | O | - |
| 빌드 설명 생성 | O | O | - |
| 단일 부품 추천 | O | O | - |
| 시스템 상태 확인 | O | - | O |
| 부품 데이터 갱신 | - | - | O |

### 4.2 유스케이스-요구사항 추적표

| 유스케이스 ID | 유스케이스명 | 관련 요구사항 |
|--------------|-------------|--------------|
| UC-REC-001 | 자연어 PC 추천 | UR-001, UR-002, UR-003 |
| UC-REC-002 | 채팅 통합 추천 | UR-001, UR-002, UR-003, UR-004 |
| UC-REC-003 | 슬롯 기반 직접 추천 | UR-002, UR-003 |
| UC-EXP-001 | 빌드 설명 생성 | UR-004 |
| UC-PART-001 | 단일 부품 추천 | UR-005 |
| UC-ADM-001 | 부품 데이터 갱신 | UR-006 |

---

## 5. 시퀀스 다이어그램

### 5.1 자연어 PC 추천 시퀀스

```mermaid
sequenceDiagram
    participant U as 사용자
    participant F as Frontend
    participant B as Backend (FastAPI)
    participant LLM as OpenAI GPT-4o-mini
    participant E as 추천 엔진
    participant DB as MySQL

    U->>F: 자연어 요구사항 입력
    U->>F: 추천 요청 버튼 클릭
    F->>B: POST /recommend { text }
    B->>LLM: 슬롯 추출 요청
    LLM-->>B: { purpose, budget, constraints, priorities, fixed_parts }
    B->>E: 슬롯 기반 추천 실행
    E->>E: Budget Band 결정
    E->>E: 부품 사전 필터링 (23,253건)
    E->>E: Beam Search (width=50)
    E->>E: 호환성 검증 (6규칙)
    E->>E: Multi-factor 스코어링
    E-->>B: 상위 6개 빌드
    B-->>F: 200 OK + 추천 빌드 목록
    F->>U: 추천 결과 표시
```

### 5.2 채팅 통합 추천 시퀀스

```mermaid
sequenceDiagram
    participant U as 사용자
    participant F as Frontend
    participant B as Backend (FastAPI)
    participant LLM as OpenAI GPT-4o-mini
    participant E as 추천 엔진
    participant DB as MySQL

    U->>F: 채팅 메시지 입력
    F->>B: POST /recommend-chat { text }
    B->>LLM: 슬롯 추출 요청
    LLM-->>B: 추출된 슬롯
    B->>E: 추천 엔진 실행
    E-->>B: 추천 빌드 목록
    B->>LLM: 빌드 설명 생성 요청
    LLM-->>B: 한국어 설명 텍스트
    B->>DB: INSERT chat_messages (user_input, bot_response)
    DB-->>B: 저장 완료
    B-->>F: 200 OK + { slots, builds, explanation }
    F->>U: 추천 결과 + 설명 표시
```

### 5.3 단일 부품 추천 시퀀스

```mermaid
sequenceDiagram
    participant U as 사용자
    participant F as Frontend
    participant B as Backend (FastAPI)
    participant E as 추천 엔진

    U->>F: 부품 종류/예산/조건 선택
    F->>B: POST /recommend-part { part_type, budget, constraints }
    B->>E: 카탈로그 필터링
    E->>E: 부품 종류별 필터
    E->>E: 예산/브랜드/사양 필터
    E->>E: 스코어링 및 정렬
    E-->>B: 추천 부품 목록
    B-->>F: 200 OK + 부품 목록
    F->>U: 추천 부품 표시
```

---

## 문서 이력

| 버전 | 변경일 | 변경 내용 |
|------|--------|----------|
| 1.0 | 2026-02-09 | 최초 작성 |
