"""全局配置。

所有可调参数集中在这里，便于赛事评审或无密钥环境一键切换：
- LLM_BASE_URL / LLM_API_KEY / LLM_MODEL：真实 OpenAI 兼容接口配置
- SANDBOX_MODE：显式强制沙箱；未设置时，没有 API Key 会自动进入沙箱
- EVENT_DELAY_MS：SSE 推送节拍，让前端可以看清 Agent 的协作过程
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
DATA_DIR = BACKEND_DIR / "data"
FRONTEND_DIR = PROJECT_ROOT / "frontend"
DEFAULT_MEMORY_DB_PATH = DATA_DIR / "memory_db.json"
DEFAULT_MEMORY_SEED_PATH = DATA_DIR / "memory_seed.json"
DEFAULT_LEADS_DB_PATH = DATA_DIR / "leads.json"
DEFAULT_ASSETS_DB_PATH = DATA_DIR / "assets.json"
DEFAULT_UPLOADS_DIR = DATA_DIR / "uploads"


def _load_dotenv(path: Path) -> None:
    """轻量读取项目根目录 .env（可选）；不覆盖已有环境变量，不引入额外依赖。"""
    if not path.is_file():
        return
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key.lower().startswith("export "):
            key = key[7:].strip()
        if not key.isidentifier():
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        os.environ.setdefault(key, value)


_load_dotenv(PROJECT_ROOT / ".env")


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value in {"1", "true", "yes", "on", "enabled", "sandbox"}:
        return True
    if value in {"0", "false", "no", "off", "disabled", "auto", ""}:
        return False
    return default


def _env_int(name: str, default: int, minimum: int | None = None, maximum: int | None = None) -> int:
    raw = os.getenv(name)
    try:
        value = int(raw) if raw is not None else default
    except ValueError:
        value = default
    if minimum is not None:
        value = max(minimum, value)
    if maximum is not None:
        value = min(maximum, value)
    return value


def _env_float(name: str, default: float, minimum: float | None = None) -> float:
    raw = os.getenv(name)
    try:
        value = float(raw) if raw is not None else default
    except ValueError:
        value = default
    if minimum is not None:
        value = max(minimum, value)
    return value


def _env_list(name: str, default: list[str]) -> list[str]:
    raw = os.getenv(name)
    if raw is None:
        return list(default)
    items = [item.strip() for item in raw.split(",") if item.strip()]
    return items or list(default)


class Settings(BaseModel):
    """应用配置。密钥字段关闭 repr，避免被日志或调试输出意外打印。"""

    app_name: str = "融境智航——全球跨境 OPC 智能决策与执行平台"
    app_version: str = "0.2.0"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    debug: bool = False

    # 双模 LLM
    llm_base_url: str = "https://api.deepseek.com/v1"
    llm_api_key: str = Field(default="", repr=False)
    llm_model: str = "deepseek-chat"
    sandbox_mode: bool = False
    llm_timeout_seconds: float = 30.0
    llm_connect_timeout_seconds: float = 5.0
    llm_failure_cooldown_seconds: float = 60.0
    llm_max_tokens: int = 900

    # 编排与传输
    max_review_rounds: int = 2
    event_delay_ms: int = 20
    cors_origins: list[str] = Field(default_factory=lambda: ["*"])

    # 数据文件
    memory_db_path: Path = Field(default_factory=lambda: DEFAULT_MEMORY_DB_PATH)
    leads_db_path: Path = Field(default_factory=lambda: DEFAULT_LEADS_DB_PATH)
    assets_db_path: Path = Field(default_factory=lambda: DEFAULT_ASSETS_DB_PATH)
    uploads_dir: Path = Field(default_factory=lambda: DEFAULT_UPLOADS_DIR)

    access_username: str = Field(default="demo", repr=False)
    access_password: str = Field(default="", repr=False)

    @property
    def access_enabled(self) -> bool:
        return bool(self.access_password.strip())

    @property
    def sandbox_effective(self) -> bool:
        """显式开启沙箱，或没有 API Key 时，都进入沙箱模式。"""
        return bool(self.sandbox_mode) or not bool(self.llm_api_key.strip())

    @property
    def sandbox_reason(self) -> str | None:
        if self.sandbox_mode:
            return "SANDBOX_MODE 已开启"
        if not self.llm_api_key.strip():
            return "未配置 LLM_API_KEY"
        return None

    @property
    def engine_mode(self) -> str:
        return "sandbox" if self.sandbox_effective else "real"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """从环境变量读取配置；缓存保证整个进程使用同一份快照。"""
    memory_path = os.getenv("MEMORY_DB_PATH")
    leads_path = os.getenv("LEADS_DB_PATH")
    assets_path = os.getenv("ASSETS_DB_PATH")
    uploads_dir = os.getenv("UPLOADS_DIR")
    return Settings(
    app_name="融境智航——全球跨境 OPC 智能决策与执行平台",
        app_version="0.2.0",
        app_host=os.getenv("APP_HOST", "0.0.0.0"),
        app_port=_env_int("APP_PORT", 8000, minimum=1, maximum=65535),
        debug=_env_bool("DEBUG", False),
        llm_base_url=os.getenv("LLM_BASE_URL", "https://api.deepseek.com/v1").strip(),
        llm_api_key=os.getenv("LLM_API_KEY", "").strip(),
        llm_model=os.getenv("LLM_MODEL", "deepseek-chat").strip() or "deepseek-chat",
        sandbox_mode=_env_bool("SANDBOX_MODE", False),
        llm_timeout_seconds=_env_float("LLM_TIMEOUT_SECONDS", 30.0, minimum=1.0),
        llm_connect_timeout_seconds=_env_float("LLM_CONNECT_TIMEOUT_SECONDS", 5.0, minimum=1.0),
        llm_failure_cooldown_seconds=_env_float("LLM_FAILURE_COOLDOWN_SECONDS", 60.0, minimum=0.0),
        llm_max_tokens=_env_int("LLM_MAX_TOKENS", 900, minimum=64, maximum=8192),
        max_review_rounds=_env_int("MAX_REVIEW_ROUNDS", 2, minimum=1, maximum=4),
        event_delay_ms=_env_int("EVENT_DELAY_MS", 20, minimum=0, maximum=2000),
        cors_origins=_env_list("CORS_ORIGINS", ["*"]),
        memory_db_path=Path(memory_path).expanduser() if memory_path else DEFAULT_MEMORY_DB_PATH,
        leads_db_path=Path(leads_path).expanduser() if leads_path else DEFAULT_LEADS_DB_PATH,
        assets_db_path=Path(assets_path).expanduser() if assets_path else DEFAULT_ASSETS_DB_PATH,
        uploads_dir=Path(uploads_dir).expanduser() if uploads_dir else DEFAULT_UPLOADS_DIR,
        access_username=os.getenv("APP_ACCESS_USERNAME", "demo").strip() or "demo",
        access_password=os.getenv("APP_ACCESS_PASSWORD", ""),
    )
