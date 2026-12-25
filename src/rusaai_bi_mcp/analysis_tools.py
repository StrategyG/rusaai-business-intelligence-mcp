"""
Provenance: draf Gemini Neon (worker), diintegrasikan + diuji ulang Muse 25 Des 2026.
Modul alat analisis bisnis deterministik berbasis bukti untuk server MCP.

Seluruh fungsi pada modul ini menerima argumen berbentuk ``dict`` dan
mengembalikan ``dict`` yang dapat diserialisasi ke JSON dengan field wajib
``status``. Tanpa bukti atau data input, keluaran secara eksplisit menandai
``unknown`` serta daftar kesenjangan data (``data_gaps`` / ``gaps``) tanpa
mengarang angka maupun fakta.
"""

from __future__ import annotations

from decimal import Decimal
import math
from typing import Any

PESTEL_FACTORS: tuple[str, ...] = (
    "Political",
    "Economic",
    "Social",
    "Technological",
    "Environmental",
    "Legal",
)

FIVE_FORCES_FACTORS: tuple[str, ...] = (
    "Threat of New Entrants",
    "Bargaining Power of Suppliers",
    "Bargaining Power of Buyers",
    "Threat of Substitutes",
    "Competitive Rivalry",
)


def _ensure_args_dict(args: Any) -> dict[str, Any]:
    """Memastikan argumen utama berbentuk dict."""
    if not isinstance(args, dict):
        raise ValueError("args harus berupa dict.")
    return args


def _require_non_empty_str(args: dict[str, Any], field: str) -> str:
    """Mengambil dan memvalidasi field string wajib yang tidak kosong."""
    value = args.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Field '{field}' wajib berupa string non-kosong.")
    return value.strip()


def _optional_non_empty_str(args: dict[str, Any], field: str) -> str | None:
    """Mengambil field string opsional; bernilai None jika tidak diisi."""
    if field not in args or args[field] is None:
        return None
    value = args[field]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Field '{field}' harus berupa string non-kosong atau None.")
    return value.strip()


def _optional_str_list(args: dict[str, Any], field: str) -> list[str]:
    """Mengambil daftar string opsional yang tiap elemennya non-kosong."""
    if field not in args or args[field] is None:
        return []
    raw_items = args[field]
    if not isinstance(raw_items, list):
        raise ValueError(f"Field '{field}' harus berupa list string atau None.")

    cleaned: list[str] = []
    for index, item in enumerate(raw_items):
        if not isinstance(item, str) or not item.strip():
            raise ValueError(
                f"Elemen '{field}[{index}]' harus berupa string non-kosong."
            )
        cleaned.append(item.strip())
    return cleaned


def _validate_risk_scale(value: Any, field: str, index: int) -> int:
    """Memvalidasi nilai skala risiko sebagai bilangan bulat rentang 1 sampai 5."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(
            f"Field 'risks[{index}].{field}' wajib berupa integer 1 sampai 5."
        )
    if value < 1 or value > 5:
        raise ValueError(
            f"Field 'risks[{index}].{field}' di luar rentang 1 sampai 5: {value}."
        )
    return value


def _classify_risk_level(score: int) -> str:
    """Mengklasifikasikan tingkat risiko secara deterministik berdasarkan skor."""
    if score < 5:
        return "low"
    if score < 12:
        return "medium"
    return "high"


def business_diagnose(args: dict[str, Any]) -> dict[str, Any]:
    """Menyusun kerangka diagnosis bisnis berbasis ketersediaan bukti.

    Parameter dalam ``args``:
    - ``question`` (str, wajib): Pertanyaan diagnosis bisnis.
    - ``period`` (str, wajib): Periode analisis.
    - ``objective`` (str, opsional): Tujuan bisnis terkait.
    - ``evidence_refs`` (list[str], opsional): Referensi bukti terlampir.

    Mengembalikan dict JSON-serializable dengan status ``needs_evidence`` jika
    ``evidence_refs`` kosong/tidak ada, atau ``evidence_linked`` jika tersedia.
    """
    payload = _ensure_args_dict(args)
    question = _require_non_empty_str(payload, "question")
    period = _require_non_empty_str(payload, "period")
    objective = _optional_non_empty_str(payload, "objective")
    evidence_refs = _optional_str_list(payload, "evidence_refs")

    if evidence_refs:
        return {
            "status": "evidence_linked",
            "question": question,
            "period": period,
            "objective": objective,
            "facts": [
                {
                    "statement": "evidence terlampir",
                    "evidence_refs": evidence_refs,
                }
            ],
            "hypotheses": [
                {
                    "statement": "penyebab belum terbukti",
                    "evidence_refs": [],
                }
            ],
            "data_gaps": [],
            "next_steps": [
                f"Verifikasi isi evidence terlampir untuk periode {period}.",
                "Uji keterkaitan bukti dengan definisi KPI sebelum menetapkan akar penyebab.",
            ],
        }

    return {
        "status": "needs_evidence",
        "question": question,
        "period": period,
        "objective": objective,
        "facts": [],
        "hypotheses": [
            {
                "statement": "penyebab belum terbukti",
                "evidence_refs": [],
            }
        ],
        "data_gaps": [
            f"dataset operasional periode {period}",
            "definisi KPI terkait",
        ],
        "next_steps": [
            f"Kumpulkan dataset operasional untuk periode {period}.",
            "Dokumentasikan definisi KPI terkait dan sumber datanya.",
            "Lampirkan evidence_refs yang terverifikasi untuk analisis lanjutan.",
        ],
    }


def business_model_analyze(args: dict[str, Any]) -> dict[str, Any]:
    """Memetakan elemen model bisnis beserta status ketersediaan buktinya.

    Parameter dalam ``args``:
    - ``elements`` (list[str], wajib non-kosong): Daftar elemen model bisnis.
    - ``evidence_refs`` (list[str] | dict[str, list[str]], opsional): Referensi
      bukti umum untuk semua elemen atau peta bukti per nama elemen.

    Tanpa bukti, seluruh elemen ditandai ``evidence_status="unknown"`` dengan
    daftar ``gaps`` dan ``status="needs_evidence"``.
    """
    payload = _ensure_args_dict(args)
    raw_elements = payload.get("elements")
    if not isinstance(raw_elements, list) or not raw_elements:
        raise ValueError("Field 'elements' wajib berupa list string non-kosong.")

    elements: list[str] = []
    for index, element in enumerate(raw_elements):
        if not isinstance(element, str) or not element.strip():
            raise ValueError(
                f"Elemen 'elements[{index}]' harus berupa string non-kosong."
            )
        elements.append(element.strip())

    raw_evidence = payload.get("evidence_refs")
    global_refs: list[str] = []
    element_ref_map: dict[str, list[str]] = {}

    if raw_evidence is not None:
        if isinstance(raw_evidence, list):
            global_refs = _optional_str_list(payload, "evidence_refs")
        elif isinstance(raw_evidence, dict):
            for key, refs in raw_evidence.items():
                if not isinstance(key, str) or not key.strip():
                    raise ValueError(
                        "Kunci pada 'evidence_refs' harus berupa string non-kosong."
                    )
                if not isinstance(refs, list):
                    raise ValueError(
                        f"Nilai 'evidence_refs[{key!r}]' harus berupa list string."
                    )
                cleaned_refs: list[str] = []
                for idx, ref in enumerate(refs):
                    if not isinstance(ref, str) or not ref.strip():
                        raise ValueError(
                            f"Elemen 'evidence_refs[{key!r}][{idx}]' harus berupa string non-kosong."
                        )
                    cleaned_refs.append(ref.strip())
                element_ref_map[key.strip()] = cleaned_refs
        else:
            raise ValueError(
                "Field 'evidence_refs' harus berupa list string, dict[str, list[str]], atau None."
            )

    mapped_elements: list[dict[str, Any]] = []
    gaps: list[str] = []

    for element in elements:
        linked_refs = list(global_refs) if global_refs else list(element_ref_map.get(element, []))
        if linked_refs:
            mapped_elements.append(
                {
                    "element": element,
                    "evidence_status": "evidence_linked",
                    "evidence_refs": linked_refs,
                }
            )
        else:
            mapped_elements.append(
                {
                    "element": element,
                    "evidence_status": "unknown",
                    "evidence_refs": [],
                }
            )
            gaps.append(f"bukti untuk elemen model bisnis: {element}")

    status = "evidence_linked" if not gaps else "needs_evidence"
    return {
        "status": status,
        "elements": mapped_elements,
        "gaps": gaps,
    }


def strategic_environment_analyze(args: dict[str, Any]) -> dict[str, Any]:
    """Menyusun kerangka lingkungan strategis PESTEL (6) dan Five Forces (5).

    Parameter dalam ``args``:
    - ``industry`` (str, wajib): Nama industri.
    - ``market`` (str, wajib): Cakupan pasar.
    - ``as_of`` (str, opsional): Tanggal referensi analisis, default ``None``.
    - ``evidence_refs`` (list[str], opsional): Referensi bukti eksternal.

    Penilaian tiap faktor selalu dipertahankan ``unknown`` selama belum ada
    ekstraksi penilaian terverifikasi agar tidak mengarang fakta.
    """
    payload = _ensure_args_dict(args)
    industry = _require_non_empty_str(payload, "industry")
    market = _require_non_empty_str(payload, "market")
    as_of = _optional_non_empty_str(payload, "as_of")
    evidence_refs = _optional_str_list(payload, "evidence_refs")

    has_evidence = bool(evidence_refs)
    source_date = as_of if has_evidence else None

    pestel = [
        {
            "factor": factor,
            "assessment": "unknown",
            "source_date": source_date,
        }
        for factor in PESTEL_FACTORS
    ]
    five_forces = [
        {
            "factor": factor,
            "assessment": "unknown",
            "source_date": source_date,
        }
        for factor in FIVE_FORCES_FACTORS
    ]

    if has_evidence:
        status = "evidence_linked"
        data_gaps = [
            "verifikasi dan ekstraksi penilaian per faktor PESTEL serta Five Forces dari evidence terlampir",
        ]
    else:
        status = "needs_evidence"
        data_gaps = [
            f"bukti riset 6 faktor PESTEL untuk industri {industry} di pasar {market}",
            f"bukti struktur persaingan 5 faktor Five Forces untuk industri {industry} di pasar {market}",
        ]

    return {
        "status": status,
        "industry": industry,
        "market": market,
        "as_of": as_of,
        "pestel": pestel,
        "five_forces": five_forces,
        "evidence_refs": evidence_refs,
        "data_gaps": data_gaps,
    }


def operational_efficiency_analyze(args: dict[str, Any]) -> dict[str, Any]:
    """Menganalisis metrik efisiensi operasional secara deterministik.

    Parameter dalam ``args``:
    - ``process_id`` (str, wajib): Identitas proses operasional.
    - ``period`` (str, wajib): Periode pengukuran.
    - ``metrics`` (dict[str, int | float], opsional): Peta nama metrik ke angka.

    Tanpa ``metrics``, fungsi mengembalikan ``status="needs_evidence"`` dan
    ``data_gaps``. Dengan ``metrics``, fungsi menghitung ``total``, ``mean``,
    ``max``, dan ``min`` secara deterministik dengan status
    ``computed_from_input`` serta catatan bahwa input belum tervalidasi.
    """
    payload = _ensure_args_dict(args)
    process_id = _require_non_empty_str(payload, "process_id")
    period = _require_non_empty_str(payload, "period")

    raw_metrics = payload.get("metrics")
    if raw_metrics is None or raw_metrics == {}:
        return {
            "status": "needs_evidence",
            "process_id": process_id,
            "period": period,
            "metrics": {},
            "summary": None,
            "data_gaps": [
                f"data metrik operasional proses {process_id} periode {period}",
                "baseline atau target efisiensi proses yang terverifikasi",
            ],
            "caveat": None,
        }

    if not isinstance(raw_metrics, dict):
        raise ValueError("Field 'metrics' harus berupa dict pasangan nama metrik dan angka.")

    cleaned_metrics: dict[str, Decimal] = {}
    for key, value in raw_metrics.items():
        if not isinstance(key, str) or not key.strip():
            raise ValueError("Nama metrik pada 'metrics' harus berupa string non-kosong.")
        metric_name = key.strip()
        if metric_name in cleaned_metrics:
            raise ValueError(f"Nama metrik duplikat setelah normalisasi: '{metric_name}'.")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(
                f"Nilai metrik '{metric_name}' harus berupa angka (int atau float)."
            )
        if not math.isfinite(float(value)):
            raise ValueError(
                f"Nilai metrik '{metric_name}' harus berupa angka terhingga (finite)."
            )
        cleaned_metrics[metric_name] = Decimal(str(value))

    sorted_keys = sorted(cleaned_metrics.keys())
    values = [cleaned_metrics[name] for name in sorted_keys]

    total_dec = sum(values, Decimal("0"))
    mean_dec = total_dec / Decimal(len(values))
    max_dec = max(values)
    min_dec = min(values)

    return {
        "status": "computed_from_input",
        "process_id": process_id,
        "period": period,
        "metrics": {name: float(cleaned_metrics[name]) for name in sorted_keys},
        "summary": {
            "count": len(values),
            "total": float(total_dec),
            "mean": float(mean_dec),
            "max": float(max_dec),
            "min": float(min_dec),
        },
        "data_gaps": [],
        "caveat": "Input metrics belum tervalidasi terhadap sumber data operasional primer.",
    }


def risk_assess(args: dict[str, Any]) -> dict[str, Any]:
    """Menghitung skor dan klasifikasi risiko secara deterministik.

    Parameter dalam ``args``:
    - ``objective`` (str, wajib): Tujuan bisnis/operasional yang dinilai.
    - ``risks`` (list[dict], opsional): Daftar risiko dengan field
      ``name`` (str), ``likelihood`` (int 1-5), dan ``impact`` (int 1-5).

    Tanpa ``risks``, status bernilai ``needs_evidence``. Dengan ``risks``,
    tiap risiko diberi skor ``likelihood * impact``, diklasifikasikan
    ``low`` (<5), ``medium`` (<12), atau ``high`` (>=12), lalu diurutkan
    menurun berdasarkan skor dengan tie-breaker nama risiko.
    """
    payload = _ensure_args_dict(args)
    objective = _require_non_empty_str(payload, "objective")

    raw_risks = payload.get("risks")
    if raw_risks is None or raw_risks == []:
        return {
            "status": "needs_evidence",
            "objective": objective,
            "risks": [],
            "data_gaps": [
                f"daftar risiko teridentifikasi untuk objective: {objective}",
                "penilaian likelihood (1-5) dan impact (1-5) berbasis bukti",
            ],
            "caveat": None,
        }

    if not isinstance(raw_risks, list):
        raise ValueError("Field 'risks' harus berupa list dict atau None.")

    assessed: list[dict[str, Any]] = []
    for index, entry in enumerate(raw_risks):
        if not isinstance(entry, dict):
            raise ValueError(f"Elemen 'risks[{index}]' harus berupa dict.")

        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(
                f"Field 'risks[{index}].name' wajib berupa string non-kosong."
            )

        likelihood = _validate_risk_scale(entry.get("likelihood"), "likelihood", index)
        impact = _validate_risk_scale(entry.get("impact"), "impact", index)
        score = likelihood * impact

        assessed.append(
            {
                "name": name.strip(),
                "likelihood": likelihood,
                "impact": impact,
                "score": score,
                "level": _classify_risk_level(score),
            }
        )

    assessed.sort(
        key=lambda item: (-item["score"], item["name"].casefold(), item["name"])
    )

    return {
        "status": "computed_from_input",
        "objective": objective,
        "risks": assessed,
        "data_gaps": [],
        "caveat": "Skor risiko dihitung dari input yang belum tervalidasi secara independen.",
    }