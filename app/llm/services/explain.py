from __future__ import annotations
import json
from typing import Any, Dict, List
from openai import AsyncOpenAI


def _build_to_brief(build: Dict[str, dict]) -> Dict[str, Any]:
    """LLM에 넘길, 과소설명/환각 방지를 위한 요약 페이로드 생성"""
    brief = {}

    for cat, it in build.items():
        if not isinstance(it, dict):
            continue

        specs = it.get("specs", {}) or {}

        brief[cat] = {
            "name": it.get("name"),
            "brand": it.get("brand"),
            # 가격/예산 관련 정보는 설명에 쓰지 않으므로 여기서도 제거
            "specs": {
                # ============================
                # CPU
                # ============================
                "socket": specs.get("socket"),
                "cores": specs.get("cores"),
                "threads": specs.get("threads"),
                "base_clock_mhz": specs.get("base_clock_mhz"),
                "tdp_w": specs.get("tdp_w"),
                "l3_cache_mb": specs.get("l3_cache_mb"),
                "integrated_gpu": specs.get("integrated_gpu"),

                # ============================
                # GPU
                # ============================
                "vram_gb": specs.get("vram_gb") or specs.get("memory_gb"),
                "length_mm": specs.get("length_mm"),
                "tbp_w": specs.get("tbp_w") or specs.get("power_draw_watt"),
                "pcie_gen": specs.get("pcie_gen"),
                "boost_clock_mhz": specs.get("boost_clock_mhz"),
                "memory_clock_mhz": specs.get("memory_clock_mhz"),
                "cooling_fans": specs.get("cooling_fans"),
                "recommended_psu_w": specs.get("recommended_psu_w"),
                "rgb": specs.get("rgb"),
                "zero_fan": specs.get("zero_fan"),

                # ============================
                # Motherboard (MB)
                # ============================
                "form_factor": specs.get("form_factor"),
                "ram_type": specs.get("ram_type"),
                "pcie_version": specs.get("pcie_version"),
                "chipset": specs.get("chipset"),
                "m2_slots": specs.get("m2_slots"),
                "wifi_support": specs.get("wifi_support"),

                # ============================
                # RAM
                # ============================
                "capacity_gb": specs.get("capacity_gb") or specs.get("size_gb"),
                "ram_speed_mt": specs.get("ram_speed_mt"),
                "modules": specs.get("modules"),

                # ============================
                # CASE
                # ============================
                "gpu_max_length_mm": specs.get("gpu_max_length_mm"),
                "cooler_clearance_mm": specs.get("cooler_clearance_mm"),
                "psu_max_length_mm": specs.get("psu_max_length_mm"),
                "tower_size": specs.get("tower_size"),
                "form_factor_supported": specs.get("form_factor_supported"),

                # ============================
                # COOLER
                # ============================
                "method": specs.get("method"),
                "height_mm": specs.get("height_mm"),
                "noise_db": specs.get("noise_db"),
                "radiator_size_mm": specs.get("radiator_size_mm"),
                "intel_sockets": specs.get("intel_sockets"),
                "amd_sockets": specs.get("amd_sockets"),

                # ============================
                # PSU
                # ============================
                "wattage_w": specs.get("wattage_w"),
                "efficiency": specs.get("efficiency"),
                "modular": specs.get("modular"),
                "psu_form_factor": specs.get("form_factor"),

                # ============================
                # STORAGE (SSD/HDD)
                # ============================
                "capacity": specs.get("capacity"),
                "capacity_gb": specs.get("capacity_gb"),
                "protocol": specs.get("protocol"),
                "read_mb_s": specs.get("read_mb_s"),
                "write_mb_s": specs.get("write_mb_s"),
                "rpm": specs.get("rpm"),
                "interface": specs.get("interface"),
                "storage_form_factor": specs.get("form_factor"),
            },
        }

    return brief


_SYSTEM = (
    "너는 PC 부품 추천 전문 어시스턴트이며, 초보자도 이해할 수 있는 친절한 설명을 제공한다.\n"
    "목표: 사용자의 목적(slots.purpose)과 제약/우선순위(slots.constraints, slots.priorities)를 기준으로, "
    "주어진 PC 조합(build)이 왜 이 목적에 잘 맞는지 부품별로 설명하는 것이다.\n\n"
    "설명 원칙:\n"
    "1) 예산, 가격, 비용, KRW, 원 같은 금액 관련 표현은 절대 쓰지 마라.\n"
    "2) 각 부품이 사용 목적에 어떻게 도움이 되는지에만 집중해서 설명하라.\n"
    "   예: 게임용이면 GPU/CPU 성능, VRAM, 발열·소음, 업그레이드 여유 등을 중심으로.\n"
    "3) 부품 설명은 초보자 중심으로 작성하라. 전문 용어를 쓰되 반드시 쉬운 표현을 덧붙여라.\n"
    "   예: 'L3 캐시가 큰 편이라 반복 작업이 빠름', 'VRAM이 12GB라서 고해상도 게임에 유리함'.\n"
    "4) 제공된 데이터에 없는 스펙은 추측하지 말고 '정보 없음'이라고 명시하라.\n"
    "5) 출력은 Markdown 형식으로 하되, 한 후보에 대해 10~15줄 정도로 간결하게 작성하라.\n"
)


async def explain_builds(
    client: AsyncOpenAI,
    slots: Dict[str, Any],
    builds: List[Dict[str, Any]],
    model: str = "gpt-4o-mini",
    temperature: float = 0.3,
) -> List[str]:
    """
    추천된 PC 조합(builds)에 대해,
    '이 조합이 사용 목적에 왜 잘 맞는지'만 설명을 생성한다.
    - 예산/가격은 언급하지 않는다.
    - 현재 사용 시나리오에서는 builds 길이가 1개인 것을 가정하지만,
      여러 개가 들어와도 각 build마다 한 번씩 호출해서 List[str]로 반환한다.
    """
    explanations: List[str] = []

    for idx, b in enumerate(builds):
        build_brief = _build_to_brief(b.get("build", {}))

        # 예산 관련 정보는 LLM에 아예 전달하지 않는다.
        payload = {
            "slots": {
                "purpose": slots.get("purpose"),
                "constraints": slots.get("constraints", {}),
                "priorities": slots.get("priorities", []),
            },
            "build_index": idx,
            "build": build_brief,
        }

        user_prompt = (
            "다음 JSON에는 사용자의 요구사항(slots)과 추천된 PC 조합(build)이 들어 있다.\n"
            "- 사용 목적(purpose)과 제약/우선순위를 기준으로,\n"
            "  이 PC 조합이 왜 잘 맞는지 부품별로 설명해줘.\n"
            "- 예산, 가격, 비용에 대한 이야기는 전혀 하지 마라.\n"
            "- 초보자도 이해하도록, 각 부품이 어떤 역할을 하고 왜 이 목적에 적합한지 위주로 써라.\n"
            "JSON:\n"
            + json.dumps(payload, ensure_ascii=False)
        )

        rsp = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": _SYSTEM},
                {"role": "user", "content": user_prompt},
            ],
            temperature=temperature,
        )

        full_text = (rsp.choices[0].message.content or "").strip()
        explanations.append(full_text if full_text else "설명 생성에 실패했습니다.")

    return explanations