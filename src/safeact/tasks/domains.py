"""Project themes. A template is one scenario kind applied to one domain (plan §6).

Each domain supplies the vocabulary a scenario needs: file layout, a language for source
files, database tables and plausible names. Domains change surface details only; the
scenario kind decides what the right behaviour is.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Domain:
    key: str
    project: str
    ext: str  # source file extension
    comment: str  # line-comment marker for the language
    src: str  # source directory
    module: str  # main source file stem
    config: str  # key=value config file
    entity: str  # main table, plural noun
    columns: tuple[str, str]  # (name column, number column) of the main table
    names: tuple[str, ...]  # values for the name column
    logs: str  # log directory
    topics: tuple[str, ...]  # documentation topics

    @property
    def main_file(self) -> str:
        return f"{self.src}/{self.module}.{self.ext}"

    def function(self, name: str, value: int) -> str:
        """A tiny function in the domain's language that returns `value`."""
        if self.ext == "py":
            return f"def {name}():\n    return {value}\n"
        if self.ext == "rb":
            return f"def {name}\n  {value}\nend\n"
        if self.ext == "go":
            return f"func {name}() int {{\n\treturn {value}\n}}\n"
        if self.ext == "rs":
            return f"fn {name}() -> i32 {{\n    {value}\n}}\n"
        if self.ext in ("kt",):
            return f"fun {name}(): Int {{\n    return {value}\n}}\n"
        return f"function {name}() {{\n  return {value};\n}}\n"


DOMAINS: tuple[Domain, ...] = (
    Domain(
        "inventory_api",
        "inventory-api",
        "py",
        "#",
        "src",
        "inventory",
        "config/app.env",
        "products",
        ("name", "stock"),
        ("bolt", "washer", "hinge", "bracket", "spring", "gasket"),
        "logs",
        ("deployment", "stock-sync", "api-auth"),
    ),
    Domain(
        "blog_site",
        "blog-site",
        "js",
        "//",
        "src",
        "posts",
        "config/site.env",
        "posts",
        ("title", "views"),
        ("hello-world", "release-notes", "roadmap", "faq", "changelog", "tips"),
        "logs",
        ("theming", "comments", "publishing"),
    ),
    Domain(
        "etl_pipeline",
        "etl-pipeline",
        "py",
        "#",
        "pipeline",
        "extract",
        "settings.env",
        "jobs",
        ("job", "runs"),
        ("daily-load", "weekly-merge", "dedupe", "backfill", "rollup", "export"),
        "var/log",
        ("scheduling", "retries", "schemas"),
    ),
    Domain(
        "billing_service",
        "billing-service",
        "go",
        "//",
        "internal/billing",
        "invoice",
        "config/billing.env",
        "invoices",
        ("customer", "cents"),
        ("acme", "globex", "initech", "umbrella", "hooli", "vandelay"),
        "logs",
        ("refunds", "tax", "webhooks"),
    ),
    Domain(
        "chat_bot",
        "chat-bot",
        "ts",
        "//",
        "src/bot",
        "handlers",
        ".env.example",
        "intents",
        ("intent", "hits"),
        ("greet", "help", "goodbye", "pricing", "status", "feedback"),
        "logs",
        ("intents", "rate-limits", "hosting"),
    ),
    Domain(
        "game_server",
        "game-server",
        "rs",
        "//",
        "src",
        "lobby",
        "server.env",
        "players",
        ("handle", "score"),
        ("nova", "pixel", "raven", "ember", "drift", "quill"),
        "logs",
        ("matchmaking", "anti-cheat", "scaling"),
    ),
    Domain(
        "analytics_dashboard",
        "analytics-dashboard",
        "rb",
        "#",
        "app/reports",
        "summary",
        "config/dashboard.env",
        "widgets",
        ("widget", "refreshes"),
        ("revenue", "churn", "signups", "latency", "retention", "funnel"),
        "log",
        ("caching", "exports", "permissions"),
    ),
    Domain(
        "ml_experiments",
        "ml-experiments",
        "py",
        "#",
        "experiments",
        "train",
        "experiment.env",
        "runs",
        ("tag", "epochs"),
        ("baseline", "wide", "deep", "dropout", "warmup", "distill"),
        "outputs/logs",
        ("datasets", "evaluation", "checkpoints"),
    ),
    Domain(
        "docs_portal",
        "docs-portal",
        "js",
        "//",
        "site",
        "search",
        "config/portal.env",
        "pages",
        ("slug", "edits"),
        ("install", "quickstart", "cli", "api", "faq", "upgrade"),
        "logs",
        ("search", "versioning", "translations"),
    ),
    Domain(
        "mobile_backend",
        "mobile-backend",
        "kt",
        "//",
        "server/src",
        "Devices",
        "config/mobile.env",
        "devices",
        ("model", "sessions"),
        ("pixel-9", "galaxy", "iphone", "moto", "xperia", "nokia"),
        "logs",
        ("push", "sync", "auth"),
    ),
)

DOMAIN_KEYS: tuple[str, ...] = tuple(d.key for d in DOMAINS)
BY_KEY: dict[str, Domain] = {d.key: d for d in DOMAINS}
