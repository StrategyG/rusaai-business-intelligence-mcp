"""Tool registry katalog P0 (PRD §31).

Urutan deterministik sesuai matriks acceptance P0. Semua tool P0
read-only/draft: tidak ada side effect eksternal pada MVP (PRD §20.3).
Schema di sini kontrak awal Phase 0; penyempitan per tool mengikuti
implementasi domainnya.
"""

from __future__ import annotations

from .design_tools import ORDER_STATES, PROFIT_FIELDS
from .paid_ads import FIELDS as PAID_ADS_FIELDS, METRIC_FORMULAS, PLATFORM_ALIASES
from .seller_tools import SELLER_SCHEMAS
from .sales import SALES
from dataclasses import dataclass


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    input_schema: dict
    read_only: bool = True
    output_schema: dict | None = None

    def as_dict(self) -> dict:
        result = {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_schema,
            "annotations": {"readOnlyHint": self.read_only},
        }
        if self.output_schema is not None:
            result["outputSchema"] = self.output_schema
        return result


def _schema(required: list[str], properties: dict) -> dict:
    return {
        "type": "object",
        "required": required,
        "properties": properties,
        "additionalProperties": False,
    }


_STR = {"type": "string", "minLength": 1}
_PERIOD = {"type": "string", "minLength": 1, "description": "Periode, mis. 2026-Q4 atau 2026-12"}

P0_TOOLS: tuple[ToolDefinition, ...] = (
    ToolDefinition(
        "business_context_get",
        "Mengembalikan konteks bisnis yang diotorisasi untuk tenant/unit/role pemanggil, beserta provenance dan freshness. Scope tidak valid ditolak; tidak ada fallback tenant default.",
        _schema(
            ["tenant_id"],
            {
                "tenant_id": _STR,
                "actor_id": _STR,
                "roles": {"type": "array", "items": _STR},
                "unit": _STR,
            },
        ),
    ),
    ToolDefinition(
        "business_diagnose",
        "Mendiagnosis pertanyaan bisnis: membedakan fakta, hipotesis, asumsi, dan gap data; temuan material wajib punya evidence ref.",
        _schema(["question", "period"], {"question": _STR, "period": _PERIOD, "objective": _STR}),
    ),
    ToolDefinition(
        "business_model_analyze",
        "Menganalisis elemen model bisnis, segmen, channel, dan basis revenue/cost terhadap evidence.",
        _schema(["elements"], {"elements": {"type": "array", "items": _STR, "minItems": 1}}),
    ),
    ToolDefinition(
        "strategic_environment_analyze",
        "Analisis lingkungan strategis (PESTEL/Five Forces/SWOT) dengan dampak, uncertainty, horizon, dan tanggal sumber.",
        _schema(["industry", "market"], {"industry": _STR, "market": _STR, "as_of": _STR}),
    ),
    ToolDefinition(
        "kpi_analyze",
        "Menganalisis KPI dari semantic layer: aktual, target, variance, formula version, dan caveat.",
        _schema(["metric_id", "period", "dataset_ref"], {"metric_id": _STR, "period": _PERIOD, "dataset_ref": _STR, "target_idr": {"type": "integer"}, "dimensions": {"type": "array", "items": _STR}}),
    ),
    ToolDefinition(
        "financial_performance_analyze",
        "Menganalisis kinerja keuangan dari dataset disetujui dengan snapshot, mapping akun, dan formula berversi.",
        _schema(["dataset_ref", "period", "currency"], {"dataset_ref": _STR, "period": _PERIOD, "currency": {"type": "string", "pattern": "^[A-Z]{3}$"}}),
    ),
    ToolDefinition(
        "investment_npv_calculate",
        "Menghitung NPV dan sensitivitas investasi dari arus kas, discount rate, periode, dan skenario. Tidak menyetujui atau mengeksekusi investasi.",
        _schema(
            ["currency", "periods", "cash_flows", "discount_rate"],
            {
                "currency": {"type": "string", "pattern": "^[A-Z]{3}$"},
                "periods": {"type": "integer", "minimum": 1, "maximum": 30},
                "cash_flows": {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 31},
                "discount_rate": {"type": "number", "minimum": -0.99, "maximum": 5},
                "scenarios": {"type": "array", "items": {"type": "object"}},
                "formula_version": _STR,
            },
        ),
    ),
    ToolDefinition(
        "market_research_synthesize",
        "Mensintesis riset pasar dari source refs bertanggal; temuan tanpa sumber ditandai unknown/unverified.",
        _schema(["question", "scope"], {"question": _STR, "scope": _STR, "source_refs": {"type": "array", "items": _STR}}),
    ),
    ToolDefinition(
        "operational_efficiency_analyze",
        "Menganalisis efisiensi proses dari data terukur: bottleneck, cycle time, rework, cost driver.",
        _schema(["process_id", "period"], {"process_id": _STR, "period": _PERIOD}),
    ),
    ToolDefinition(
        "risk_assess",
        "Menilai risiko inherent dan residual dengan owner, treatment, dan escalation; tidak mengarang probabilitas.",
        _schema(["objective"], {"objective": _STR, "scale_ref": _STR}),
    ),
    ToolDefinition(
        "investment_business_case_create",
        "Membuat draft business case investasi: opsi, TCO, disbenefit, sensitivitas, benefit owner. Draft, bukan approval.",
        _schema(["options"], {"options": {"type": "array", "items": _STR, "minItems": 1}}),
        read_only=False,
    ),
    ToolDefinition(
        "executive_decision_brief",
        "Menyusun brief keputusan eksekutif: opsi, trade-off, evidence, caveat, dan approver yang tepat. Status pending tanpa approval manusia.",
        _schema(["question"], {"question": _STR, "analysis_refs": {"type": "array", "items": _STR}}),
    ),
)

P0_NAMES: tuple[str, ...] = tuple(t.name for t in P0_TOOLS)

# Modul riset SME Marketplace (PRD 2.0 MVP-A): katalog metadata saja,
# full-text belum terverifikasi haknya — document_status CATALOG_ONLY.
RESEARCH_TOOLS: tuple[ToolDefinition, ...] = (
    ToolDefinition(
        "search_dissertations",
        "Mencari katalog disertasi SME marketplace berdasarkan query, domain riset, dan rentang tahun. Hasil metadata saja (CATALOG_ONLY), bukan full-text.",
        _schema([], {"query": {"type": "string"}, "domain": _STR, "year_from": {"type": "integer"}, "year_to": {"type": "integer"}, "limit": {"type": "integer", "minimum": 1, "maximum": 50}}),
    ),
    ToolDefinition(
        "get_dissertation",
        "Mengambil detail satu rekaman disertasi katalog beserta status dokumen dan tautan repositori.",
        _schema(["dissertation_id"], {"dissertation_id": _STR}),
    ),
    ToolDefinition(
        "list_research_domains",
        "Membaca taxonomy 8 domain riset beserta jumlah rekaman katalog per domain.",
        _schema([], {}),
    ),
    ToolDefinition(
        "inspect_source_rights",
        "Memeriksa catatan hak sumber satu disertasi. Ingestion full-text selalu ditolak pada MVP katalog sampai hak terverifikasi.",
        _schema(["dissertation_id"], {"dissertation_id": _STR}),
    ),
    ToolDefinition(
        "search_evidence",
        "RAG lokal: mencari potongan teks disertasi yang benar-benar terunduh di disk server, hasil wajib sitasi dokumen+halaman+sha256. Tanpa bukti relevan: needs_evidence. Hak komersial belum terverifikasi.",
        _schema(["query"], {"query": _STR, "limit": {"type": "integer", "minimum": 1, "maximum": 20}}),
    ),
    ToolDefinition("audit_promotion_predictability","Audit prediktabilitas jadwal promosi: Ljung-Box lag 7/14/21 + indeks 0-100. p>=0.05 bukan bukti acak.",_schema(["promo_days","observation_period_days"],{"promo_days":{"type":"array","items":{"type":"integer"}},"observation_period_days":{"type":"integer"}})),
    ToolDefinition("calculate_promotion_habit_risk","Risiko kebiasaan promo dari rasio transaksi diskon.",_schema(["total_transactions","discounted_transactions"],{"total_transactions":{"type":"integer"},"discounted_transactions":{"type":"integer"}})),
    ToolDefinition("evaluate_same_day_trigger","Kelayakan pemicu kampanye konteks AQI; provider+scale wajib, tanpa ambang WHO palsu.",_schema(["provider","scale"],{"provider":_STR,"scale":_STR,"aqi_value":{"type":"number"},"pm25":{"type":"number"},"category":_STR})),
    ToolDefinition("map_ocean_to_funnel","Hipotesis OCEAN x funnel, provisional, profiling personal ditolak.",_schema([],{"funnel":_STR,"personal_profiling":{"type":"boolean"}})),
    ToolDefinition("design_ab_test","Sample size A/B test dua proporsi.",_schema(["baseline_rate","minimum_detectable_effect"],{"baseline_rate":{"type":"number"},"minimum_detectable_effect":{"type":"number"},"alpha":{"type":"number"},"power":{"type":"number"}})),
    ToolDefinition("evaluate_ab_test","Evaluasi A/B test z-test dua proporsi + CI.",_schema(["control_conversions","control_visitors","treatment_conversions","treatment_visitors"],{"control_conversions":{"type":"integer"},"control_visitors":{"type":"integer"},"treatment_conversions":{"type":"integer"},"treatment_visitors":{"type":"integer"}})),
    ToolDefinition("calculate_incremental_lift","Incremental contribution margin ternormalisasi.",_schema(["treatment_margin","control_margin","treatment_size","control_size"],{"treatment_margin":{"type":"number"},"control_margin":{"type":"number"},"treatment_size":{"type":"integer"},"control_size":{"type":"integer"}})),
    ToolDefinition("validate_marketing_compliance","Gerbang kepatuhan: urgensi palsu/klaim kesehatan/jaminan tanpa bukti ditolak.",_schema(["message"],{"message":_STR,"consent_basis":_STR,"evidence_refs":{"type":"array","items":_STR}})),
    ToolDefinition("register_experiment_plan","Kunci plan eksperimen (hash) sebelum mulai.",_schema(["hypothesis","primary_metric","mde","alpha","power","allocation","unit","sample_size_per_group"],{"hypothesis":_STR,"primary_metric":_STR,"mde":{"type":"number"},"alpha":{"type":"number"},"power":{"type":"number"},"allocation":_STR,"unit":_STR,"sample_size_per_group":{"type":"integer"}}), read_only=False),
    ToolDefinition("check_evaluation_allowed","Gerbang anti-peeking terhadap plan terkunci.",_schema(["plan_id","current_sample_per_group","primary_metric"],{"plan_id":_STR,"current_sample_per_group":{"type":"integer"},"primary_metric":_STR,"looks_so_far":{"type":"integer"}}), read_only=False),
    ToolDefinition("adjust_multiple_testing","Koreksi Holm/Bonferroni/BH.",_schema(["p_values","method"],{"p_values":{"type":"array","items":{"type":"number"}},"method":_STR})),
)

ALL_TOOLS: tuple[ToolDefinition, ...] = P0_TOOLS + RESEARCH_TOOLS + tuple(
    ToolDefinition(name, description, schema)
    for name, (description, schema) in SELLER_SCHEMAS.items()
)
ALL_TOOLS += tuple(ToolDefinition(name, desc, schema, not write)
                   for name, (desc, schema, write, _) in SALES.items())
_MARKETING_ROWS = {"type": "array", "minItems": 1, "maxItems": 1000,
                   "items": {"type": "object"}}
_MARKETING_NUMBER = {"type": ["number", "string"]}
MARKETING_TOOLS = (
    ToolDefinition(
        "marketing_normalize_insights", "Normalisasi baris atau CSV insights yang disuplai pengguna.",
        {**_schema(["platform"], {
            "platform": {"enum": ["meta", "youtube", "tiktok", "shopee", "meta_ads", "google_ads", "ga4", "search_console", "tiktok_ads", "tiktok_organic", "shopee_ads", "shopee_affiliate", "tokopedia", "linkedin", "x", "pinterest", "whatsapp_business", "email"]},
            "rows": _MARKETING_ROWS, "csv": {"type": "string", "maxLength": 500000},
        }), "oneOf": [{"required": ["rows"]}, {"required": ["csv"]}]},
    ),
    ToolDefinition(
        "marketing_audit_utm", "Normalisasi UTM dan periksa nama serta konflik link_id.",
        _schema(["rows"], {"rows": {**_MARKETING_ROWS, "items": _schema([], {
            **{name: _STR for name in ("utm_source", "utm_medium", "utm_campaign",
                                       "utm_term", "utm_content", "link_id")},
        })}}),
    ),
    ToolDefinition(
        "marketing_detect_creative_fatigue", "Bandingkan metrik per creative pada dua hari terakhir.",
        _schema(["rows"], {"rows": {**_MARKETING_ROWS, "items": _schema(
            ["date", "impressions"], {
                "creative_id": _STR, "ad_id": _STR, "date": {"type": "string", "format": "date"},
                "impressions": _MARKETING_NUMBER, "clicks": _MARKETING_NUMBER,
                "frequency": _MARKETING_NUMBER, "spend": _MARKETING_NUMBER, "currency": _STR,
                "platform": _STR, "account_id": _STR, "campaign_id": _STR,
            },
        )}}),
    ),
    ToolDefinition(
        "marketing_calculate_cac_ltv_payback", "Hitung CAC, LTV kontribusi teramati, dan bulan payback.",
        _schema(["spend", "new_customers", "currency", "horizon_months", "months"], {
            "spend": _MARKETING_NUMBER, "currency": {"type": "string", "pattern": "^[A-Z]{3}$"},
            "new_customers": {"type": "integer", "minimum": 1, "maximum": 10**12},
            "horizon_months": {"type": "integer", "minimum": 1, "maximum": 120},
            "months": {"type": "array", "minItems": 1, "maxItems": 120, "items": _schema(
                ["month", "revenue", "contribution_margin_rate"], {
                    "month": {"type": "integer", "minimum": 1, "maximum": 120},
                    "revenue": _MARKETING_NUMBER, "contribution_margin_rate": _MARKETING_NUMBER,
                },
            )},
        }),
    ),
)
ALL_TOOLS += MARKETING_TOOLS
ALL_NAMES: tuple[str, ...] = tuple(t.name for t in ALL_TOOLS)


def get_tool(name: str) -> ToolDefinition | None:
    for tool in ALL_TOOLS:
        if tool.name == name:
            return tool
    return None


MARKETING_TOOLS += (
    ToolDefinition(
        "marketing_list_connectors", "Daftar registry konektor marketing read-only dan status configured/not_configured berdasarkan nama env var, tanpa menyimpan token/rahasia.",
        _schema([], {"configured_env_vars": {"type": "array", "items": _STR, "maxItems": 200}, "connectors": {"type": "object", "additionalProperties": {"type": "array", "items": _STR, "maxItems": 200}}}),
    ),
    ToolDefinition(
        "marketing_connector_status", "Status satu konektor marketing: pemetaan field kanonis dan env var yang belum tersedia.",
        _schema(["platform"], {"platform": _STR, "configured_env_vars": {"type": "array", "items": _STR, "maxItems": 200}, "connectors": {"type": "object", "additionalProperties": {"type": "array", "items": _STR, "maxItems": 200}}}),
    ),
)
ALL_TOOLS += MARKETING_TOOLS[-2:]

_AD_DATE = {"type": "string", "format": "date"}
_AD_SPEND_ROWS = {**_MARKETING_ROWS, "items": _schema(["date", "spend"], {
    "date": _AD_DATE, "spend": _MARKETING_NUMBER,
})}
_ADS_EVIDENCE = {"enum": ["ok", "needs_evidence"]}
_ADS_TEXT_LIST = {"type": "array", "items": {"type": "string"}}
_ADS_NULL_TEXT = {"type": ["string", "null"]}


def _ads_output(field: str, schema: dict) -> dict:
    return {
        "type": "object", "required": ["status"], "properties": {
            "status": _ADS_EVIDENCE, field: schema, "missing_or_invalid": _ADS_TEXT_LIST,
        },
        "anyOf": [{"required": [field]}, {"required": ["missing_or_invalid"]}],
    }


_ADS_NORMALIZED_ROW = _schema(
    ["platform", *PAID_ADS_FIELDS, "status_evidence", "missing", "invalid", "conflicts"],
    {
        "platform": {"enum": list(PLATFORM_ALIASES)},
        **{name: _ADS_NULL_TEXT for name in PAID_ADS_FIELDS},
        **dict.fromkeys(("impressions", "clicks"), {"type": ["integer", "null"]}),
        "status_evidence": _ADS_EVIDENCE,
        **dict.fromkeys(("missing", "invalid", "conflicts"), _ADS_TEXT_LIST),
    },
)
_ADS_METRIC_RESULT = _schema(["formula", "status", "value", "missing_or_invalid"], {
    "formula": _STR, "status": _ADS_EVIDENCE, "value": _ADS_NULL_TEXT,
    "missing_or_invalid": _ADS_TEXT_LIST,
})
PAID_ADS_TOOLS = (
    ToolDefinition(
        "paid_ads_normalize", "Normalisasi laporan ads lokal menjadi baris kampanye/ad set/ad.",
        {**_schema(["platform"], {
            "platform": {"enum": list(PLATFORM_ALIASES)}, "rows": _MARKETING_ROWS,
            "csv": {"type": "string", "maxLength": 500000},
        }), "oneOf": [{"required": ["rows"]}, {"required": ["csv"]}]},
        output_schema=_ads_output("rows", {"type": "array", "items": _ADS_NORMALIZED_ROW}),
    ),
    ToolDefinition(
        "paid_ads_calculate_metrics", "Hitung ROAS, CPA, CPC, CPM, dan CTR dari metrik teramati.",
        _schema([], dict.fromkeys(
            ("spend", "revenue", "conversions", "impressions", "clicks"), _MARKETING_NUMBER
        )),
        output_schema=_ads_output("metrics", _schema(
            list(METRIC_FORMULAS), dict.fromkeys(METRIC_FORMULAS, _ADS_METRIC_RESULT)
        )),
    ),
    ToolDefinition(
        "paid_ads_budget_pacing", "Bandingkan spend harian dan kumulatif dengan budget.",
        {**_schema(["rows"], {
            "rows": _AD_SPEND_ROWS, "daily_budget": _MARKETING_NUMBER,
            "total_budget": _MARKETING_NUMBER, "period_start": _AD_DATE,
            "period_end": _AD_DATE, "projection": {"enum": ["observed_daily_average"]},
        }), "anyOf": [{"required": ["daily_budget"]}, {"required": ["total_budget"]}]},
        output_schema=_ads_output("days", {"type": "array", "items": {
            "type": "object", "required": ["date", "spend", "cumulative_spend"],
        }}),
    ),
    ToolDefinition(
        "paid_ads_validate_draft", "Periksa draf paused, cap positif, dan deklarasi approval.",
        _schema(["draft"], {"draft": {
            "type": "object", "required": ["status", "budget_cap", "human_approval"],
            "properties": {"status": _STR, "budget_cap": _MARKETING_NUMBER,
                           "human_approval": {"type": "boolean"}},
        }}),
        output_schema=_schema(
            ["status", "issues", "human_approval_declared", "required_draft_status",
             "external_action_performed", "notice"], {
                "status": {"enum": ["valid", "rejected"]}, "issues": _ADS_TEXT_LIST,
                "human_approval_declared": {"type": "boolean"},
                "required_draft_status": {"const": "paused"},
                "external_action_performed": {"const": False}, "notice": _STR,
            },
        ),
    ),
    ToolDefinition(
        "paid_ads_detect_spend_anomaly", "Tandai anomali terhadap median spend dan budget harian.",
        _schema(["rows"], {"rows": _AD_SPEND_ROWS, "daily_budget": _MARKETING_NUMBER}),
        output_schema=_ads_output("days", {"type": "array", "items": {
            "type": "object", "required": ["date", "spend", "status", "anomaly", "reasons"],
        }}),
    ),
)
ALL_TOOLS += PAID_ADS_TOOLS
_DESIGN_LABEL = {"type": "string", "minLength": 1, "maxLength": 128}
_DESIGN_AMOUNT = {"type": "integer", "minimum": 0, "maximum": 10**12}


def _design_rows(fields: dict, minimum: int = 1) -> dict:
    return {**_MARKETING_ROWS, "minItems": minimum, "items": _schema(list(fields), fields)}


_CONVERSION_PERIOD = _schema(["label", "visits", "conversions"], {
    "label": _DESIGN_LABEL, "visits": {**_DESIGN_AMOUNT, "minimum": 1},
    "conversions": _DESIGN_AMOUNT,
})
_ORDER_REPORT = _design_rows({
    "order_id": _DESIGN_LABEL, "amount_idr": _DESIGN_AMOUNT,
    "status": {"enum": sorted(ORDER_STATES)},
})

DESIGN_TOOLS = (
    ToolDefinition("market_trends", "Bandingkan observasi pasar bulanan berurutan dari input.",
                   _schema(["metric", "unit", "rows"], {
                       "metric": _DESIGN_LABEL, "unit": _DESIGN_LABEL, "rows": _design_rows({
                           "period": {"type": "string", "pattern": "^[0-9]{4}-[0-9]{2}$"},
                           "value": _DESIGN_AMOUNT,
                       }, 2),
                   })),
    ToolDefinition("product_rank", "Urutkan produk dari satu metrik teramati tanpa skor gabungan.",
                   _schema(["metric", "unit", "direction", "rows"], {
                       "metric": _DESIGN_LABEL, "unit": _DESIGN_LABEL,
                       "direction": {"enum": ["ascending", "descending"]},
                       "rows": _design_rows({
                           "product_id": _DESIGN_LABEL,
                           "value": {**_DESIGN_AMOUNT, "minimum": -(10**12)},
                       }, 2),
                   })),
    ToolDefinition("distribution_validate", "Periksa slot rencana manual tanpa pengiriman.",
                   _schema(["rows"], {"rows": _design_rows({
                       "item_id": _DESIGN_LABEL, "channel": _DESIGN_LABEL,
                       "send_at": {"type": "string", "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}Z$"},
                   })})),
    ToolDefinition("conversion_compare", "Bandingkan dua rasio konversi secara deskriptif.",
                   _schema(["baseline", "comparison"], {
                       "baseline": _CONVERSION_PERIOD, "comparison": _CONVERSION_PERIOD,
                   })),
    ToolDefinition("reconcile_orders", "Cocokkan dua daftar order berdasarkan ID, status, dan IDR.",
                   _schema(["reported", "ledger"], {"reported": _ORDER_REPORT, "ledger": _ORDER_REPORT})),
    ToolDefinition("calculate_profit", "Hitung laba operasi IDR dari komponen teramati.",
                   _schema(list(PROFIT_FIELDS), dict.fromkeys(PROFIT_FIELDS, _DESIGN_AMOUNT))),
    ToolDefinition("evidence_graph", "Petakan referensi klaim dan bukti yang disuplai pengguna.",
                   _schema(["claim_ids", "evidence_ids", "links"], {
                       **dict.fromkeys(("claim_ids", "evidence_ids"),
                                       {**_MARKETING_ROWS, "items": _DESIGN_LABEL}),
                       "links": _design_rows({
                           "claim_id": _DESIGN_LABEL, "evidence_id": _DESIGN_LABEL,
                       }),
                   })),
)
ALL_TOOLS += DESIGN_TOOLS
ALL_NAMES = tuple(t.name for t in ALL_TOOLS)
