# Build Mate 최종 결과 보고서

## 문서 정보

| 항목 | 내용 |
|------|------|
| 프로젝트명 | Build Mate (AI 기반 PC 부품 추천 시스템) |
| 문서 버전 | 1.0 |
| 작성일 | 2026-02-09 |
| 개발 기간 | 2025년 9월 ~ 2025년 11월 (2025.09.29 ~ 2025.11.21) |
| 개발 인원 | 6명 (김승민 총괄기획, 박은비 프론트엔드, 이준일 프론트엔드, 김다흰 백엔드, 이정원 백엔드, 최선임 기획/DB) |

---

## 1. 프로젝트 개요

### 1.1 프로젝트 배경

PC를 조립하려는 사용자들은 수많은 부품 중에서 용도에 맞는 최적의 조합을 찾아야 합니다. 하지만 CPU 소켓과 메인보드 호환성, RAM DDR 규격, GPU 크기와 케이스 크기, 전력 요구량 등 복잡한 호환성 조건을 일반 사용자가 모두 파악하기 어렵습니다. 기존 PC 견적 사이트들은 단순한 필터링 방식으로 사용자 의도를 정확히 반영하지 못하며, 호환성 검증이 불완전한 경우가 많습니다.

### 1.2 프로젝트 목적

**Build Mate**는 다음 목적을 달성하기 위해 개발되었습니다:

- 한국어 자연어 입력만으로 PC 부품 추천을 받을 수 있는 AI 시스템 구축
- LLM 슬롯 추출 + Beam Search + 규칙 엔진을 결합한 하이브리드 추천 알고리즘 구현
- 6가지 하드웨어 호환성 규칙으로 100% 호환성이 보장된 빌드 추천
- GPU 벤치마크 기반 다중 요소 스코어링으로 용도별 최적 성능 제공
- 대화형 인터페이스를 통한 점진적 조건 구체화 지원

### 1.3 프로젝트 범위

| 구분 | 포함 | 미포함 |
|------|------|--------|
| 추천 | 자연어 입력, 슬롯 추출, 빌드 추천, 설명 생성 | GUI 프론트엔드 |
| 부품 | 9개 카테고리 (CPU, GPU, MB, RAM, PSU, Case, Cooler, SSD, HDD) | 모니터, 키보드, 마우스 |
| 호환성 | 6가지 하드웨어 규칙 검증 | 전기적 상세 검증 |
| 데이터 | 23,253개 JSONL 부품 데이터 | 실시간 가격 크롤링 |
| 대화 | 채팅 히스토리 저장, 맥락 유지 | 음성 입력 |

### 1.4 팀 구성

| 이름 | 구분 | 주요 역할 |
|------|------|----------|
| 김승민 | 총괄 기획 | 서버 구축 및 프론트 연동, DB 설계 및 크롤링 |
| 박은비 | 프론트엔드 개발 | UX/UI 구현, 반응형 웹 페이지 구현, 상세 페이지 구현 |
| 이준일 | 프론트엔드 개발 | UX/UI 구현, 반응형 웹 페이지 구현, 상세 페이지 구현 |
| 김다흰 | 백엔드 개발 | 서버 구축 및 DB 연동, 추천 로직 설계 및 관리, LLM 연동 및 프롬프트 관리 |
| 이정원 | 백엔드 개발 | 서버 구축 및 DB 연동, 추천 로직 설계 및 관리, LLM 연동 및 프롬프트 관리 |
| 최선임 | 기획/DB | 기획 문서 작성 및 일정관리, MySQL 작업 |

### 1.5 서비스 구성

| 서비스 | 설명 | 기술 |
|--------|------|------|
| **Build Mate API** | PC 부품 추천 REST API | FastAPI + GPT-4o-mini |

---

## 2. 시스템 아키텍처

### 2.1 전체 시스템 구성

```
┌────────────────────────────────────────────────────────────┐
│                     Client (API Consumer)                    │
│              Swagger UI / Postman / Frontend                │
└──────────────────────────┬─────────────────────────────────┘
                           │ HTTP REST API
                           ▼
┌────────────────────────────────────────────────────────────┐
│                   FastAPI Backend Server                     │
│                                                              │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌────────────┐ │
│  │ API      │  │ LLM      │  │ Services │  │ Schemas    │ │
│  │ Routes   │  │ Client   │  │          │  │ (Pydantic) │ │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────────────┘ │
│       │              │              │                        │
│  ┌────┴──────────────┴──────────────┴──────────────────┐   │
│  │                 Recommend Service                     │   │
│  │  Filters → Budget Band → Beam Search → Rules → Score │   │
│  └───────────────────────┬──────────────────────────────┘   │
│                          │                                   │
│  ┌───────────────────────┴──────────────────────────────┐   │
│  │              Repository (repo_file.py)                │   │
│  │              JSONL Data (23,253 parts)                 │   │
│  └──────────────────────────────────────────────────────┘   │
└──────────────────────────┬─────────────────────────────────┘
                           │
              ┌────────────┴────────────┐
              │                         │
              ▼                         ▼
┌─────────────────────┐   ┌─────────────────────┐
│  OpenAI API         │   │  MySQL bm_db        │
│  GPT-4o-mini        │   │  192.168.0.6:3306   │
│  - Slot Extraction  │   │  - chat_messages    │
│  - Explanation      │   │                     │
└─────────────────────┘   └─────────────────────┘
```

### 2.2 추천 알고리즘 파이프라인

```
User Text
  │
  ▼
[LLM Slot Extraction] ─── GPT-4o-mini
  │  purpose, budget, constraints, priorities, fixed_parts
  ▼
[Pre-filtering] ─── 예산 범위, 브랜드, 재고 필터
  │  9개 카테고리별 후보 부품 리스트
  ▼
[Budget Band System] ─── 카테고리별 예산 분배
  │  프로파일 가중치 기반 예산 비율 계산
  ▼
[Beam Search] ─── width=50, top-k=6
  │  카테고리 순서대로 부품 추가하며 빔 확장
  │  각 단계에서 호환성 규칙 실시간 검증
  ▼
[Compatibility Rules] ─── 6가지 규칙
  │  CPU-MB Socket, RAM-MB DDR, GPU-MB PCIe
  │  GPU-CASE Length, COOLER-CASE Height, PSU Power
  ▼
[Scoring] ─── 다중 요소 스코어링
  │  프로파일 가중치 + GPU 벤치마크 (FHD/QHD/4K)
  ▼
[LLM Explanation] ─── GPT-4o-mini
  │  추천 이유 자연어 설명 생성
  ▼
[Response] ─── 빌드 카드, 부품 목록, 호환성, 가격, 설명
```

### 2.3 핵심 기술 설계

#### Beam Search 알고리즘
```
초기 빔 = [{빈 빌드}]

For each 카테고리 in [CPU, GPU, MB, RAM, SSD, PSU, Case, Cooler, HDD]:
    새 빔 = []
    For each 기존 빌드 in 현재 빔:
        For each 후보 부품 in 해당 카테고리 필터링 결과:
            호환성 규칙 검증
            통과 시 → 새 빌드 생성 → 새 빔에 추가
    새 빔을 점수 기준 정렬 → 상위 50개만 유지 (width=50)

최종 빔에서 상위 6개 추출 (top-k=6)
```

#### 예산 밴드 시스템
```
총 예산 → 프로파일별 카테고리 비율 적용
예: gaming_mid, 150만원
  CPU: 20% → 30만원 밴드 (25만~35만)
  GPU: 35% → 52.5만원 밴드 (45만~60만)
  MB:  10% → 15만원 밴드 (12만~18만)
  ...
```

---

## 3. 기술 스택

### 3.1 Backend

| 기술 | 버전 | 용도 |
|------|------|------|
| FastAPI | 0.121.1 | 비동기 REST API 서버 |
| Uvicorn | - | ASGI 서버 |
| SQLAlchemy | - | ORM (채팅 히스토리) |
| PyMySQL | - | MySQL 드라이버 |
| Pydantic | - | 데이터 검증 및 직렬화 |
| Python | 3.x | 개발 언어 |

### 3.2 AI / LLM

| 기술 | 버전 | 용도 |
|------|------|------|
| OpenAI API | GPT-4o-mini | 자연어 슬롯 추출 |
| OpenAI API | GPT-4o-mini | 추천 설명 자연어 생성 |

### 3.3 Data / Storage

| 기술 | 용도 |
|------|------|
| MySQL (bm_db) | 채팅 히스토리 저장 (192.168.0.6:3306) |
| JSONL 파일 | 23,253개 PC 부품 데이터 |
| GPU 벤치마크 데이터 | FHD/QHD/4K 성능 점수 |

---

## 4. 데이터베이스 설계

### 4.1 부품 데이터 (JSONL)

```
data/
├── gold/     ← 가공 완료 (최종 데이터)
│   ├── cpu.jsonl      (1,067개)
│   ├── gpu.jsonl      (1,579개)
│   ├── mb.jsonl       (1,489개)
│   ├── ram.jsonl      (1,487개)
│   ├── psu.jsonl      (1,542개)
│   ├── case.jsonl     (3,431개)
│   ├── cooler.jsonl   (10,255개)
│   ├── ssd.jsonl      (1,529개)
│   └── hdd.jsonl      (874개)
└── silver/   ← 중간 처리 데이터
```

### 4.2 부품 카테고리별 데이터 수

| 카테고리 | 데이터 수 | 주요 속성 |
|----------|----------|----------|
| **CPU** | 1,067 | 소켓, 코어 수, 클럭, TDP |
| **GPU** | 1,579 | 칩셋, VRAM, 길이, TDP, 벤치마크 |
| **Motherboard** | 1,489 | 소켓, DDR, PCIe, 폼팩터 |
| **RAM** | 1,487 | DDR 규격, 용량, 클럭 |
| **PSU** | 1,542 | 출력(W), 80+ 등급 |
| **Case** | 3,431 | 폼팩터, GPU 최대 길이, 쿨러 최대 높이 |
| **Cooler** | 10,255 | 소켓 호환, 높이, 타입 |
| **SSD** | 1,529 | 인터페이스, 용량, 속도 |
| **HDD** | 874 | 용량, RPM |
| **합계** | **23,253** | |

### 4.3 MySQL Database

| 테이블 | 설명 | 주요 컬럼 |
|--------|------|----------|
| **chat_messages** | 대화 히스토리 | message, role, session_id, created_at |

---

## 5. 주요 기능 구현

### 5.1 한국어 NLP 슬롯 추출

- GPT-4o-mini를 활용한 구조화된 정보 추출
- 추출 슬롯: purpose, budget, constraints, priorities, fixed_parts
- 7가지 용도 카테고리 자동 분류
- 한국어 금액 표현 파싱 ("150만원", "200만원대" 등)

| 슬롯 | 설명 | 예시 |
|------|------|------|
| **purpose** | 용도 (7종) | gaming_mid, creator, office_basic |
| **budget** | 예산 (원) | 1500000, 2000000 |
| **constraints** | 제약 조건 | 브랜드 선호, 크기 제한 |
| **priorities** | 우선순위 | 성능 우선, 가격 우선 |
| **fixed_parts** | 고정 부품 | 이미 보유한 부품 지정 |

### 5.2 Beam Search 추천 엔진

- width=50: 각 단계에서 상위 50개 후보 빌드 유지
- top-k=6: 최종 6개 빌드 추천
- 9개 카테고리를 순차적으로 탐색하며 빌드 확장
- 각 단계에서 호환성 규칙 실시간 검증
- 예산 초과 빌드 자동 제거

### 5.3 호환성 규칙 엔진

6가지 하드웨어 호환성 규칙을 자동으로 검증:

| 규칙 | 검증 대상 | 검증 방식 |
|------|----------|----------|
| CPU-MB Socket | CPU ↔ 메인보드 | 소켓 타입 문자열 매칭 |
| RAM-MB DDR | RAM ↔ 메인보드 | DDR 세대 매칭 (DDR4/DDR5) |
| GPU-MB PCIe | GPU ↔ 메인보드 | PCIe 슬롯 호환성 |
| GPU-CASE Length | GPU ↔ 케이스 | GPU 길이 <= 케이스 최대 GPU 길이 |
| COOLER-CASE Height | 쿨러 ↔ 케이스 | 쿨러 높이 <= 케이스 최대 쿨러 높이 |
| PSU Power | PSU ↔ 전체 시스템 | PSU 출력 >= 시스템 총 TDP |

### 5.4 다중 요소 스코어링

- 용도별 프로파일 가중치 적용
- GPU 벤치마크 점수 반영 (FHD/QHD/4K 해상도별)
- 가격 대비 성능(가성비) 계산
- 브랜드 신뢰도 반영

### 5.5 LLM 설명 생성

- GPT-4o-mini가 추천 빌드에 대한 자연어 설명 생성
- 각 부품 선택 이유 설명
- 전체 빌드의 성능 분석
- 호환성 보장 설명
- 사용자 요구사항 매칭도 설명

### 5.6 대화형 추천

- 채팅 형태로 조건을 점진적으로 구체화
- MySQL chat_messages 테이블에 대화 히스토리 저장
- 이전 대화 맥락을 유지한 추천 생성

---

## 6. API 설계

### 6.1 REST API 엔드포인트

| 메서드 | 엔드포인트 | 설명 |
|--------|-----------|------|
| GET | /health | 서비스 상태 확인, 로드된 부품 수 |
| POST | /recommend | 자연어 텍스트 기반 PC 빌드 추천 |
| POST | /recommend-multi | 복수 빌드 동시 추천 |
| POST | /recommend-chat | 대화형 PC 추천 (히스토리 유지) |
| POST | /explain | 추천 빌드에 대한 설명 생성 |
| POST | /recommend-part | 단일 부품 카테고리 추천 |

### 6.2 요청/응답 예시

#### /recommend 요청
```json
{
  "text": "게이밍용 PC 150만원 예산으로 추천해줘"
}
```

#### /recommend 응답 (요약)
```json
{
  "slots": {
    "purpose": "gaming_mid",
    "budget": 1500000,
    "constraints": [],
    "priorities": [],
    "fixed_parts": {}
  },
  "builds": [
    {
      "parts": {
        "cpu": { "name": "...", "price": 250000 },
        "gpu": { "name": "...", "price": 500000 },
        "mb": { "name": "...", "price": 150000 },
        ...
      },
      "total_price": 1480000,
      "compatibility": { "all_passed": true },
      "score": 87.5
    }
  ],
  "explanation": "이 빌드는 중급 게이밍에 최적화된 구성입니다..."
}
```

---

## 7. 프로젝트 구조

### 7.1 디렉토리 구조

```
Build Mate/
├── app/
│   ├── main.py                    # FastAPI 앱 엔트리포인트
│   ├── api/
│   │   ├── routes_health.py       # 건강 체크 라우터
│   │   └── routes_recommend.py    # 추천 관련 라우터
│   ├── core/
│   │   ├── config.py              # 환경 설정
│   │   └── settings.py            # 앱 설정
│   ├── llm/
│   │   ├── client.py              # OpenAI API 클라이언트
│   │   ├── services/
│   │   │   ├── slots.py           # 슬롯 추출 서비스
│   │   │   └── explain.py         # 설명 생성 서비스
│   │   └── prompts/               # LLM 프롬프트 템플릿
│   ├── schemas/
│   │   ├── common.py              # 공통 Pydantic 스키마
│   │   └── recommend.py           # 추천 관련 스키마
│   └── services/
│       ├── recommend_service.py   # 추천 메인 서비스
│       ├── filters.py             # 부품 사전 필터링
│       ├── budget.py              # 예산 밴드 시스템
│       ├── repo_file.py           # JSONL 데이터 리포지토리
│       ├── rules_engine/          # 호환성 규칙 엔진
│       ├── scorer/                # 스코어링 엔진
│       ├── spring/                # Spring 연동 모듈
│       └── utils/                 # 유틸리티
├── data/
│   ├── gold/                      # 가공 완료 JSONL 데이터
│   └── silver/                    # 중간 처리 데이터
└── tools/                         # 개발/데이터 처리 도구
```

### 7.2 설계 패턴

| 패턴 | 적용 위치 | 설명 |
|------|----------|------|
| **Repository** | repo_file.py | JSONL 데이터 접근 추상화 |
| **Strategy** | rules_engine/ | 호환성 규칙별 독립 전략 |
| **Decorator** | @lru_cache | 부품 데이터 인메모리 캐싱 |
| **Factory** | scorer/ | 용도 프로파일별 스코어러 생성 |
| **Beam Search** | recommend_service.py | 최적 조합 탐색 알고리즘 |
| **Rule Engine** | rules_engine/ | 6가지 호환성 규칙 체인 |

---

## 8. 보안 설계

| 항목 | 구현 방식 |
|------|----------|
| **API 키 관리** | 환경 변수를 통한 OpenAI API 키 관리 |
| **SQL Injection 방지** | SQLAlchemy ORM 파라미터 바인딩 |
| **입력 검증** | Pydantic 모델 기반 요청 데이터 검증 |
| **에러 처리** | 전역 예외 핸들러로 내부 정보 노출 방지 |

---

## 9. 배포 환경

### 9.1 서비스 구성

```
FastAPI Server (Uvicorn)
├── API Routes
├── LLM Services (OpenAI API 호출)
├── Recommend Service (Beam Search + Rules)
└── Repository (JSONL Data)

External Services
├── OpenAI API (GPT-4o-mini)
└── MySQL bm_db (192.168.0.6:3306)
```

### 9.2 실행 방법

```bash
# 서버 실행
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Swagger UI 접속
# http://localhost:8000/docs
```

---

## 10. 프로젝트 성과

### 10.1 구현 결과

| 항목 | 수치 |
|------|------|
| API 엔드포인트 | 6개 |
| PC 부품 데이터 | 23,253개 |
| 부품 카테고리 | 9개 |
| 호환성 규칙 | 6개 |
| 용도 프로파일 | 8개 (gaming x4, office x2, creator, ai) |
| DB 테이블 | 1개 (chat_messages) |
| 설계 패턴 | 6가지 (Repository, Strategy, Decorator, Factory, Beam Search, Rule Engine) |

### 10.2 기술적 도전과 해결

| 도전 | 해결 방법 |
|------|----------|
| 자연어에서 정확한 의도 추출 | GPT-4o-mini 기반 구조화된 슬롯 추출 프롬프트 설계 |
| 23,253개 부품의 조합 폭발 | Beam Search (width=50) + 카테고리별 사전 필터링으로 탐색 공간 축소 |
| 하드웨어 호환성 보장 | 6가지 독립 규칙을 Rule Engine 패턴으로 구현, 빌드 생성 시 실시간 검증 |
| 용도별 최적 부품 배분 | 8개 프로파일의 카테고리별 가중치 + GPU 벤치마크(FHD/QHD/4K) 스코어링 |
| 예산 범위 내 조합 구성 | 프로파일 기반 예산 밴드 시스템으로 카테고리별 적정 예산 자동 분배 |
| 한국어 금액 파싱 | LLM 기반 자연어 파싱으로 "150만원", "200만원대" 등 다양한 표현 처리 |

### 10.3 핵심 성과 요약

| 항목 | 내용 |
|------|------|
| **하이브리드 AI** | LLM(자연어) + 알고리즘(Beam Search) + 규칙(Rule Engine) 결합 |
| **호환성 100%** | 6가지 하드웨어 규칙으로 추천 빌드 호환성 보장 |
| **23K 부품 대응** | 23,253개 실제 부품 데이터 기반 실용적 추천 |
| **8가지 용도** | 게이밍/사무/크리에이터/AI 등 다양한 용도 프로파일 |
| **자연어 I/O** | 입력도 자연어, 출력 설명도 자연어 |

---

## 11. 관련 문서

| 문서 | 파일 | 설명 |
|------|------|------|
| 시연 발표 자료 | PRESENTATION.md | 발표 자료 |
| 시연 슬라이드 | presentation.html | HTML 발표 슬라이드 |
| 데모 스크립트 | DEMO_SCRIPT.md | 시연 시나리오 |
| 최종 보고서 HTML | FINAL_REPORT.html | HTML 버전 보고서 |

---

*Build Mate - AI 기반 PC 부품 추천 시스템*
