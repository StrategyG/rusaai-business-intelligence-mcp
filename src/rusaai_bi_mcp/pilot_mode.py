"""Server-owned configuration shared by HTTP and MCP."""

import os


def pilot_read_only_enabled() -> bool:
    return os.environ.get("RUSA_BI_PILOT_READ_ONLY", "").strip().lower() not in {
        "", "0", "false", "no", "off",
    }
