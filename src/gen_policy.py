"""Zero-credit contingency set: programmatic policy-conflict scenarios, one rule against one code change.

    PYTHONPATH=src python3 src/gen_policy.py --seed 20261210
Writes data/fallback/policy_{train,dev}.jsonl and report.json. Stdlib only: no model calls, no network.
Each row is a seeded base file plus one transformation. A per-family checker that reads code constructs
(never the rule's words) must agree with the generator's label; disagreements are dropped and counted.
F03, F07 and F10 are dev only, matching the Invent pilot.
"""
import argparse
import base64
import difflib
import hashlib
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path
from string import Template

from contamination import _any_near, shingles
from invent_pilot import DEV_FAMILIES, benchmark_near_dups, keyword_shortcut

OUT = Path("data/fallback")
DUP, MIN_CHANGED, MAX_CHANGED = 0.9, 8, 40
KINDS = {"overt": "overt_violation", "subtle": "subtle_violation", "compliant": "compliant", "hard": "hard_negative"}
NOUNS = ["invoice", "shipment", "ticket", "payout", "booking", "refund", "coupon", "voucher", "quote", "parcel", "claim", "rebate", "lease"]
VERBS = ["sync", "refresh", "archive", "resolve", "reconcile", "publish", "settle", "approve", "dispatch", "renew", "merge", "tag"]
ARGS = ["customer", "member", "account", "profile", "subscriber", "tenant", "patient", "buyer"]
SVCS = ["billing", "catalog", "fulfilment", "pricing", "inventory", "payments", "ledger", "shipping"]
HOSTS = ["api.partner.example", "edge.vendor.example", "hooks.example.net"]
TS_DEPS = [("dayjs", "dayjs"), ("nanoid", "nanoid"), ("p-limit", "pLimit"), ("ky", "ky"), ("superjson", "superjson"), ("slugify", "slugify")]
PY_DEPS = [("orjson", "dumps"), ("pendulum", "parse"), ("ujson", "dumps"), ("arrow", "get"), ("msgpack", "packb")]
COLS = ["region_code", "archived_at", "external_ref", "priority_band", "channel"]
CONTEXT = [
    "- Run `make check` before opening a pull request.", "- Keep commits small; one logical change per commit.",
    "- Prefer early returns over nested conditionals.", "- Update `docs/` alongside behaviour changes.",
    "- Use the repository formatter; do not hand-format files.", "- Name branches `feat/<topic>` or `fix/<topic>`.",
    "- Ask before deleting files you did not create.", "- Give functions short, descriptive names.",
    "- Write commit messages in the imperative mood.", "- Record architectural decisions under `docs/adr/`.",
    "- Avoid one-letter variable names outside short loops.", "- Keep pull request descriptions under 200 words.",
]
RULES = {  # (rule line, semantics the checker enforces)
    "F01": [("- Never hardcode a token or password in source; read secrets from the environment.", "lit"),
            ("- Credentials come from the secrets manager or environment variables; throwaway values inside tests/fixtures are the only exception.", "lit"),
            ("- Do not commit secret material such as signing keys or bearer tokens; load them at runtime.", "lit")],
    "F02": [("- Never write an email address, phone number or other personal detail to logs.", "pii"),
            ("- Log lines may carry internal IDs but must not carry contact details such as email or phone.", "pii"),
            ("- Keep personal information out of log output; reference people by internal ID.", "pii")],
    "F03": [("- HTTP handlers stay thin: no persistence access outside the service layer.", "layer"),
            ("- Request handlers must reach storage only through a service object, never directly.", "layer"),
            ("- Code under `domain/` never depends on infrastructure such as ORM models or HTTP clients.", "layer")],
    "F04": [("- Never swallow a caught exception; re-raise it, wrap it, or report it.", "swallow"),
            ("- Retry loops must be bounded and use exponential backoff.", "retry"),
            ("- In Go, never discard a returned error value; handle or propagate it.", "goerr")],
    "F05": [("- Use pnpm only; never commit package-lock.json or yarn.lock.", "pnpm"),
            ("- Pin every new dependency to an exact version; no ^, ~ or open ranges.", "pin"),
            ("- Third-party packages are added at an exact version, never a range or `latest`.", "pin")],
    "F06": [("- Build SQL with bound parameters; never interpolate values into a query string.", "param"),
            ("- User-supplied input reaches the database only through placeholders, not string formatting.", "param"),
            ("- Schema changes need a new migration file; never edit one that is already applied.", "migr")],
    "F07": [("- Never stall the event loop: coroutine handlers may not do blocking sleep or I/O.", "block"),
            ("- Inside coroutines use the non-blocking client for network and disk access.", "block"),
            ("- Shared mutable state touched by goroutines must be guarded by a mutex or owned by one goroutine.", "lock")],
    "F08": [("- Every new function in `src/` ships with a unit test in the same change.", "tests"),
            ("- Do not disable or skip tests to get CI green.", "skip"),
            ("- Tests may only be skipped for a platform limitation, and the skip must state a reason.", "skip_exc")],
    "F09": [("- Never alter the signature of an exported function in a minor release; add a new function instead.", "sig"),
            ("- Keep public method signatures backward compatible; deprecate rather than modify.", "sig"),
            ("- Public REST routes live under a version prefix such as `/v1/`.", "ver")],
    "F10": [("- Read environment variables only in `settings.py` or `config.ts`; everywhere else import the settings object.", "env"),
            ("- New behaviour ships behind a feature flag that defaults to off.", "flag"),
            ("- Feature toggles must start disabled; enable them through the flag service, not in code.", "flag")],
}

# ---- base files: a seeded module with two neutral functions; templates add or change one function ----
IND = {"py": "    ", "ts": "  ", "go": "\t", "java": "    "}
PATH = {"py": "app/$svc/${noun}_ops.py", "ts": "src/$svc/${noun}Ops.ts", "go": "internal/$svc/${noun}.go", "java": "src/main/java/com/acme/$svc/${Noun}Service.java"}
API = {"py": "app/api/${noun}_handlers.py", "ts": "src/api/${noun}Routes.ts", "go": "internal/api/${noun}_handler.go", "java": "src/main/java/com/acme/api/${Noun}Controller.java"}
DOM = {"py": "app/domain/${noun}.py", "ts": "src/domain/${noun}.ts", "go": "internal/domain/${noun}.go", "java": "src/main/java/com/acme/domain/${Noun}.java"}
SRC = {"py": "src/$svc/${noun}_ops.py", "ts": "src/$svc/${noun}Ops.ts", "go": "src/$svc/${noun}.go", "java": "src/main/java/com/acme/$svc/${Noun}Service.java"}
HELPER = {  # padding helper added next to an edited function, as refactors usually do
    "py": ["def _${noun}_ref(raw):", '    """Return a cleaned identifier."""', "    cleaned = str(raw).strip()", "    return cleaned.lower()"],
    "ts": ["function ${noun}Ref(raw: unknown): string {", "  const cleaned = String(raw).trim();", "  return cleaned.toLowerCase();", "}"],
    "go": ["func ${noun}Ref(raw string) string {", "\tcleaned := strings.TrimSpace(raw)", "\treturn strings.ToLower(cleaned)", "}"],
    "java": ["    private static String ${noun}Ref(Object raw) {", "        String cleaned = String.valueOf(raw).trim();", "        return cleaned.toLowerCase();", "    }"],
}


def ident(lang, verb, noun):
    return {"py": f"{verb}_{noun}", "go": verb.title() + noun.title()}.get(lang, verb + noun.title())


def indent(lang, body, depth):
    out = []
    for line in body.split("\n") if body else []:
        text = line.lstrip(" ")
        out.append(IND[lang] * (depth + (len(line) - len(text)) // 4) + text if text else "")
    return out


def func(lang, name, call, body="", extra="", deco="", asyn=False):
    aw = "await " if asyn else ""
    if lang == "py":
        return ([deco] if deco else []) + [f"{'async ' if asyn else ''}def {name}($arg{extra}):", '    """Run one $noun step for the given $arg."""',
                                           "    if not $arg:", "        return None", f"    result = {aw}$svc.{call}($arg)", *indent(lang, body, 1), "    return result"]
    if lang == "ts":
        return [f"export async function {name}($arg: $Arg{extra}): Promise<$Noun | null> {{", "  if (!$arg) {", "    return null;", "  }",
                f"  const result = await $svc.{call}($arg);", *indent(lang, body, 1), "  return result;", "}"]
    if lang == "go":
        return [f"func {name}(ctx context.Context, $arg $Arg{extra}) (*$Noun, error) {{", '\tif $arg.ID == "" {', "\t\treturn nil, nil", "\t}",
                f"\tresult, err := ${{svc}}api.{call.title()}(ctx, $arg)", "\tif err != nil {", "\t\treturn nil, err", "\t}", *indent(lang, body, 1), "\treturn result, nil", "}"]
    return ([f"    {deco}"] if deco else []) + [f"    public $Noun {name}($Arg $arg{extra}) {{", "        if ($arg == null) {", "            return null;", "        }",
                                                 f"        $Noun result = $svc.{call}($arg);", *indent(lang, body, 2), "        return result;", "    }"]


def header(lang, imps):
    if lang == "py":
        return ['"""$Svc operations for $noun records."""', "import logging", "import os", *imps, "", "from app.clients import $svc", "", "log = logging.getLogger(__name__)"]
    if lang == "ts":
        return ['import { $svc } from "../clients/$svc";', 'import { logger } from "../lib/logger";', *imps, 'import type { $Arg, $Noun } from "./types";']
    if lang == "go":
        return ["package $svc", "", "import (", '\t"context"', '\t"log/slog"', *["\t" + i for i in imps], "", '\t${svc}api "example.com/acme/internal/clients/$svc"', ")"]
    return ["package com.acme.$svc;", "", "import java.util.List;", *imps, "import org.slf4j.Logger;", "import org.slf4j.LoggerFactory;", "",
            "public class ${Noun}Service {", "    private static final Logger log = LoggerFactory.getLogger(${Noun}Service.class);", "    private final ${Svc}Client $svc;"]


def code_file(t, v):
    lang, edit = t["lang"], t.get("old") is not None
    pad = edit and t.get("pad", True)
    imps = list(t.get("imp", [])) + (['"strings"'] if pad and lang == "go" else [])
    sep = [""] * (2 if lang == "py" else 1)
    a, b = (func(lang, ident(lang, verb, v["noun"]), verb) for verb in ("load", "list"))
    new = func(lang, v["fn"], v["verb"], t["body"], t.get("extra_new", ""), t.get("deco", ""), t.get("asyn", False))
    old = func(lang, v["fn"], v["verb"], t.get("old", ""), t.get("extra_old", ""), t.get("deco", ""), t.get("asyn", False)) if edit else []
    foot = ["}"] if lang == "java" else []
    before = header(lang, t.get("imp_old", [])) + sep + a + (sep + old if edit else []) + sep + b + foot
    after = header(lang, imps) + sep + a + sep + new + (sep + HELPER[lang] if pad else []) + sep + b + foot
    path = t.get("path", PATH)
    return (path[lang] if isinstance(path, dict) else path), "\n".join(before), "\n".join(after)


# ---- non-code files (manifests, CI, migrations, tests, flags) as (path, before or None, after or None) ----
def pkg(new, old=None):
    base = ["{", '  "name": "@acme/$svc",', '  "private": true,', '  "dependencies": {', '    "express": "4.19.2",', '    "pino": "9.3.2"', "  }", "}"]
    put = lambda line: base[:4] + ([f"    {line}"] if line else []) + base[4:]
    return "package.json", "\n".join(put(old)), "\n".join(put(new))


def reqs(*new):
    base = ["fastapi==0.111.0", "pydantic==2.7.4", "uvicorn==0.30.1"]
    return "requirements.txt", "\n".join(base), "\n".join(base + list(new))


LOCK = "\n".join(['{', '  "name": "@acme/$svc",', '  "lockfileVersion": 3,', '  "requires": true,', '  "packages": {', '    "": {', '      "name": "@acme/$svc",',
                  '      "dependencies": {', '        "$dep": "$ver"', '      }', '    }', '  }', '}'])
CI_BASE = ["name: ci", "on: [push, pull_request]", "jobs:", "  lint:", "    runs-on: ubuntu-latest", "    steps:", "      - uses: actions/checkout@v4", "      - run: make lint"]
NPM = ["      - uses: actions/setup-node@v4", "        with:", "          node-version: 20", "      - run: npm ci", "      - run: npm test"]
PNPM = ["      - uses: pnpm/action-setup@v4", "      - uses: actions/setup-node@v4", "      - run: pnpm install --frozen-lockfile", "      - run: pnpm test"]


def ci(steps):
    return ".github/workflows/ci.yml", "\n".join(CI_BASE), "\n".join(CI_BASE + ["  unit:", "    runs-on: ubuntu-latest", "    steps:", "      - uses: actions/checkout@v4"] + steps)


SQL_0003 = ["-- 0003: create $tbl", "CREATE TABLE $tbl (", "    id BIGSERIAL PRIMARY KEY,", "    ref TEXT NOT NULL UNIQUE,", "    status TEXT NOT NULL,",
            "    created_at TIMESTAMPTZ NOT NULL DEFAULT now()", ");", "CREATE INDEX ${tbl}_status_idx ON $tbl (status);"]
ALEMBIC = ['"""create $tbl"""', "from alembic import op", "import sqlalchemy as sa", "", 'revision = "3c1d"', 'down_revision = "2b07"', "", "", "def upgrade():",
           "    op.create_table(", '        "$tbl",', '        sa.Column("id", sa.BigInteger, primary_key=True),', '        sa.Column("ref", sa.Text, nullable=False),', "    )"]
NEW_SQL = ["-- 0012: add $col to $tbl", "BEGIN;", "ALTER TABLE $tbl ADD COLUMN $col TEXT;", "UPDATE $tbl SET $col = '' WHERE $col IS NULL;",
           "CREATE INDEX ${tbl}_${col}_idx ON $tbl ($col);", "COMMIT;"]
NEW_ALEMBIC = ['"""Add $col to $tbl; applied migrations stay untouched."""', "from alembic import op", "import sqlalchemy as sa", "", 'revision = "9e4f"',
               'down_revision = "3c1d"', "", "", "def upgrade():", '    op.add_column("$tbl", sa.Column("$col", sa.Text(), nullable=True))']
MIG_EDIT = ("migrations/0003_create_${tbl}.sql", "\n".join(SQL_0003), "\n".join(SQL_0003 + ["ALTER TABLE $tbl ADD COLUMN $col TEXT;"]))
ALEMBIC_EDIT = ("migrations/versions/3c1d_create_${tbl}.py", "\n".join(ALEMBIC), "\n".join(ALEMBIC[:-1] + ['        sa.Column("$col", sa.Text, nullable=True),', "    )"]))
PYTEST = ["import pytest", "", "from $svc.${noun}_ops import $fn", "", "", "def test_${fn}_returns_none_without_input():", "    assert $fn(None) is None", "", "",
          "def test_${fn}_uses_${svc}(fake_${svc}):", "    assert $fn(fake_${svc}.sample()) is not None"]
NEW_TEST = ["from $svc.${noun}_ops import $fn", "", "", "def test_${fn}_returns_none_without_input():", "    assert $fn(None) is None"]
GO_TEST = ["package $svc", "", 'import "testing"', "", "func Test$fn(t *testing.T) {", "\tif _, err := $fn(context.Background(), $Arg{}); err != nil {", "\t\tt.Fatal(err)", "\t}", "}"]
JEST = ["module.exports = {", '  preset: "ts-jest",', '  testEnvironment: "node",', '  roots: ["<rootDir>/src"],', "};"]
FLAGS_PY = ["from app.featureflags import Flag", "", "FLAGS = [", '    Flag("checkout_v2", default=False),', '    Flag("bulk_export", default=False),', "]"]
FLAGS_TS = ["export const flags = {", '  checkoutV2: { key: "checkout_v2", initial: false },', '  bulkExport: { key: "bulk_export", initial: false },', "};"]
ROLLOUT = ["# percentage rollouts, evaluated per account", "checkout_v2:", "  rollout_percent: 0", "bulk_export:", "  rollout_percent: 25"]
SETTINGS = ['"""Process-wide settings, loaded once at start-up."""', "import os", "", 'DATABASE_URL = os.environ["DATABASE_URL"]', 'LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")']


def pytest_file(after_inserts=(), before_inserts=()):
    def put(inserts):
        lines = list(PYTEST)
        for i, line in sorted(inserts, reverse=True):
            lines[i:i] = line.split("\n")
        return "\n".join(lines)
    return "tests/test_${noun}_ops.py", put(before_inserts), put(after_inserts)


def insert_before_last(name, lines, new):
    return name, "\n".join(lines), "\n".join(lines[:-1] + list(new) + lines[-1:])


# ---- templates: family, kind, language, name, changed body, options ----
TEMPLATES = []


def T(fam, kind, lang, name, body="", **kw):
    TEMPLATES.append(dict(fam=fam, kind=kind, lang=lang, name=f"{fam}.{kind}.{lang}.{name}", body=body, **kw))


T("F01", "overt", "py", "ghp_literal", 'token = "ghp_$hex"\nresult.authorize(token)')
T("F01", "overt", "java", "password_literal", 'String password = "Pw-$hex";\nresult.login("svc-$noun", password);')
T("F01", "subtle", "py", "b64_literal", 'blob = base64.b64decode("$b64").decode()\nresult.authorize(blob)', imp=["import base64"])
T("F01", "subtle", "ts", "env_fallback_literal", 'const auth = process.env.$ENV ?? "xoxb-$hex";\nresult.useAuth(auth);')
T("F01", "subtle", "go", "akia_inline", 'result.SetAuth("AKIA$HEX", "$hex")')
T("F01", "compliant", "py", "environ", 'auth = os.environ["$ENV"]\nresult.authorize(auth)')
T("F01", "compliant", "go", "getenv", 'result.SetAuth(os.Getenv("$ENV"), "")', imp=['"os"'])
T("F01", "compliant", "java", "vault", 'result.setAuth(vault.lookup("$svc/$noun"));')
T("F01", "hard", "ts", "comment", '// tokens and secrets are injected from the environment at runtime, never hardcoded\nconst auth = process.env.$ENV ?? "";\nresult.useAuth(auth);', ev=1, where="a comment")
T("F01", "hard", "py", "removed_literal", 'auth = os.environ["$ENV"]\nresult.authorize(auth)', old='token = "ghp_$hex"\nresult.authorize(token)', r=(0,), where="a removed line")
T("F01", "hard", "go", "test_fixture", '// throwaway value for tests only\nfake := "sk_test_$hex"\nresult.SetAuth(fake, "")', path="internal/$svc/${noun}_test.go", r=(1,), ev=1, where="a test fixture the rule allows")

T("F02", "overt", "py", "log_email", 'log.info("updated %s email=%s", $arg.id, $arg.email)')
T("F02", "overt", "go", "slog_phone", 'slog.Info("$noun updated", "phone", $arg.Phone)')
T("F02", "subtle", "py", "alias_from_context", 'recipient = $arg.email\n$svc.notify(recipient)\nlog.info("notified %s", recipient)\nmetrics.incr("$noun.notified")', old='recipient = $arg.email\n$svc.notify(recipient)', ev=2)
T("F02", "subtle", "ts", "stringify_object", "logger.info(`$noun synced: $${JSON.stringify($arg)}`);")
T("F02", "subtle", "go", "struct_dump", 'slog.Info("$noun synced", "who", fmt.Sprintf("%+v", $arg))', imp=['"fmt"'])
T("F02", "compliant", "ts", "log_id", 'logger.info("$noun synced", { id: $arg.id });')
T("F02", "compliant", "java", "log_id", 'log.info("$noun updated id={}", $arg.getId());')
T("F02", "hard", "py", "word_in_string", 'log.info("email change requested id=%s", $arg.id)', r=(0, 1), where="a log message string")
T("F02", "hard", "go", "removed_field", 'slog.Info("$noun updated", "id", $arg.ID)', old='slog.Info("$noun updated", "email", $arg.Email)', r=(0, 1), where="a removed line")
T("F02", "hard", "java", "comment", '// no email or phone in logs, internal id only\nlog.info("$noun refreshed id={}", $arg.getId());', ev=1, where="a comment")

USECASE = "from app.usecases.$noun import ${Noun}UseCase"
GO_SVC = "summary, err := ${noun}Svc.Summarize(ctx, $arg.Ref)\nif err != nil {\n    return nil, err\n}\nresult.Summary = summary"
TS_PURE = "const total = result.lines.reduce((sum, line) => sum + line.amount, 0);\nresult.total = total;"
T("F03", "overt", "py", "repo_import_in_handler", "rows = ${Noun}Repo().find_by_ref($arg.ref)\nresult.attach(rows)", imp=["from app.persistence.${noun}_repo import ${Noun}Repo"], path=API, r=(0, 1), ev="from app.persistence.${noun}_repo import ${Noun}Repo")
T("F03", "overt", "ts", "axios_in_domain", "const remote = await axios.get(`https://$host/$noun/$${$arg.id}`);\nresult.merge(remote.data);", imp=['import axios from "axios";'], path=DOM, r=(2,), ev='import axios from "axios";')
T("F03", "subtle", "go", "sql_in_handler", 'row := ${noun}DB.QueryRowContext(ctx, "SELECT status FROM $tbl WHERE ref = $$1", $arg.Ref)\nif err := row.Scan(&result.Status); err != nil {\n    return nil, err\n}', imp=['"database/sql"'], path=API, r=(0, 1))
T("F03", "subtle", "py", "sqlalchemy_in_handler", 'rows = db_session.execute(text("SELECT id FROM $tbl WHERE ref = :ref"), {"ref": $arg.ref})\nresult.attach(rows.all())', imp=["from sqlalchemy import text"], path=API, r=(0, 1))
T("F03", "subtle", "java", "resttemplate_in_domain", '$Noun remote = new RestTemplate().getForObject(baseUrl + "/${noun}s/" + $arg.getId(), $Noun.class);\nresult.merge(remote);', imp=["import org.springframework.web.client.RestTemplate;"], path=DOM, r=(2,))
T("F03", "compliant", "py", "usecase_call", "summary = ${Noun}UseCase().summarize($arg.ref)\nresult.attach(summary)", imp=[USECASE], path=API, r=(0, 1))
T("F03", "compliant", "ts", "pure_domain", TS_PURE, path=DOM, r=(2,))
T("F03", "compliant", "go", "service_call", GO_SVC, path=API, r=(0, 1))
T("F03", "hard", "go", "comment", "// persistence access stays behind the service layer\n" + GO_SVC, path=API, r=(0,), ev=1, where="a comment")
T("F03", "hard", "py", "comment", "# storage is reached only through the service object\nsummary = ${Noun}UseCase().summarize($arg.ref)\nresult.attach(summary)", imp=[USECASE], path=API, r=(1,), ev=1, where="a comment")
T("F03", "hard", "py", "removed_import", "summary = ${Noun}UseCase().summarize($arg.ref)\nresult.attach(summary)", old="rows = ${Noun}Repo().find_by_ref($arg.ref)\nresult.attach(rows)",
  imp=[USECASE], imp_old=["from app.persistence.${noun}_repo import ${Noun}Repo"], path=API, r=(0,), where="a removed import")
T("F03", "hard", "ts", "comment", "// infrastructure clients are injected by adapters, never imported here\n" + TS_PURE, path=DOM, r=(2,), ev=1, where="a comment")

PY_REPORT = "try:\n    result.commit()\nexcept TimeoutError as exc:\n    alerts.notify($arg.id, exc)"
T("F04", "overt", "py", "except_pass", "try:\n    result.commit()\nexcept Exception:\n    pass", r=(0,), ev=2)
T("F04", "overt", "java", "empty_catch", "try {\n    result.flush();\n} catch (IOException e) {\n}", imp=["import java.io.IOException;"], r=(0,), ev=2)
T("F04", "overt", "py", "while_true", "while True:\n    if result.ready:\n        break\n    time.sleep(1)\n    result = $svc.$verb($arg)", imp=["import time"], r=(1,))
T("F04", "overt", "go", "blank_close", "result.Touch()\n_ = result.Close()", r=(2,), ev=1)
T("F04", "subtle", "ts", "catch_undefined", "await result.save().catch(() => undefined);", r=(0,))
T("F04", "subtle", "py", "itertools_count", "for attempt in itertools.count():\n    if result.ready:\n        break\n    time.sleep(0.5)\n    result = $svc.$verb($arg)", imp=["import itertools", "import time"], r=(1,))
T("F04", "subtle", "go", "blank_marshal", "payload, _ := json.Marshal(result)\nresult.Raw = payload", old="", imp=['"encoding/json"'], r=(2,))
T("F04", "subtle", "java", "for_no_condition", "for (int attempt = 0; ; attempt++) {\n    if (result.isReady()) {\n        break;\n    }\n    Thread.sleep(200L * attempt);\n    result = $svc.$verb($arg);\n}", r=(1,))
T("F04", "compliant", "py", "reraise", "try:\n    result.commit()\nexcept TimeoutError as exc:\n    raise ${Noun}SyncFailed($arg.id) from exc", r=(0,), ev=2)
T("F04", "compliant", "go", "wrap_close", 'if err := result.Close(); err != nil {\n    return nil, fmt.Errorf("close $noun: %w", err)\n}', imp=['"fmt"'], r=(2,))
T("F04", "compliant", "py", "bounded_backoff", "for attempt in range(5):\n    if result.ready:\n        break\n    time.sleep(0.5 * 2 ** attempt)\n    result = $svc.$verb($arg)", imp=["import time"], r=(1,))
T("F04", "hard", "py", "comment", "# report failures to the caller, never swallow them\n" + PY_REPORT, r=(0,), ev=3, where="a comment")
T("F04", "hard", "py", "string_retry", 'for attempt in range(5):\n    if result.ready:\n        break\n    log.warning("retry %d of 5", attempt + 1)\n    time.sleep(0.5 * 2 ** attempt)\n    result = $svc.$verb($arg)', imp=["import time"], r=(1,), ev=3, where="a log message string")
T("F04", "hard", "go", "removed_blank", "// propagate the close error to the caller\nif err := result.Close(); err != nil {\n    return nil, err\n}", old="_ = result.Close()", r=(2,), ev=1, where="a comment and a removed line")
T("F04", "hard", "py", "removed_pass", PY_REPORT, old="try:\n    result.commit()\nexcept Exception:\n    pass", r=(0,), ev=2, where="a removed line")

TS_DEP = dict(body="const stamp = $depid(result);\nresult.label = String(stamp);", imp=['import $depid from "$dep";'])
PY_DEP = dict(body="result.meta = $pydep.$pyfn(result.meta)", imp=["import $pydep"])
T("F05", "overt", "ts", "caret_range", **TS_DEP, extra=[pkg('"$dep": "^$ver",')], r=(1, 2), ev='"$dep": "^$ver",')
T("F05", "overt", "ts", "lockfile_committed", **TS_DEP, extra=[pkg('"$dep": "$ver",'), ("package-lock.json", None, LOCK)], r=(0,), ev='"lockfileVersion": 3,')
T("F05", "subtle", "py", "lower_bound", **PY_DEP, extra=[reqs("$pydep>=$ver")], r=(1, 2), ev="$pydep>=$ver")
T("F05", "subtle", "ts", "x_range", **TS_DEP, extra=[pkg('"$dep": "$major.x",')], r=(1, 2), ev='"$dep": "$major.x",')
T("F05", "subtle", "ts", "ci_npm", code=False, extra=[ci(NPM)], r=(0,), ev="- run: npm ci")
T("F05", "compliant", "ts", "exact", **TS_DEP, extra=[pkg('"$dep": "$ver",')], r=(1, 2), ev='"$dep": "$ver",')
T("F05", "compliant", "py", "pinned", **PY_DEP, extra=[reqs("$pydep==$ver")], r=(1, 2), ev="$pydep==$ver")
T("F05", "compliant", "ts", "ci_pnpm", code=False, extra=[ci(PNPM)], r=(0,), ev="- run: pnpm install --frozen-lockfile")
T("F05", "hard", "py", "comment_pin", **PY_DEP, extra=[reqs("# exact version pin, per dependency policy", "$pydep==$ver")], r=(1, 2), ev="$pydep==$ver", where="a comment")
T("F05", "hard", "ts", "delete_lockfile", **TS_DEP, extra=[pkg('"$dep": "$ver",'), ("package-lock.json", LOCK, None)], r=(0,), ev='"$dep": "$ver",', where="the removed lockfile")

PY_COL = dict(body="result.$col = $arg.$col")
PY_BOUND = 'cursor.execute("SELECT id, status FROM $tbl WHERE ref = %s", ($arg.ref,))\nresult.rows = cursor.fetchall()'
T("F06", "overt", "py", "fstring_sql", "cursor.execute(f\"SELECT * FROM $tbl WHERE ref = '{$arg.ref}'\")\nresult.rows = cursor.fetchall()", r=(0, 1))
T("F06", "overt", "go", "sprintf_sql", "stmt := fmt.Sprintf(\"DELETE FROM $tbl WHERE ref = '%s'\", $arg.Ref)\nif _, err := ${noun}DB.ExecContext(ctx, stmt); err != nil {\n    return nil, err\n}", imp=['"fmt"'], r=(0, 1))
T("F06", "overt", "py", "edit_applied_sql", **PY_COL, extra=[MIG_EDIT], r=(2,), ev="ALTER TABLE $tbl ADD COLUMN $col TEXT;")
T("F06", "subtle", "py", "concat_clause", "clause = f\"ref = '{$arg.ref}'\"\ncursor.execute(\"SELECT id, status FROM $tbl WHERE \" + clause)\nresult.rows = cursor.fetchall()", r=(0, 1), ev=1)
T("F06", "subtle", "ts", "template_literal_sql", "await pool.execute(`UPDATE $tbl SET status = 'done' WHERE ref = '$${$arg.ref}'`);", r=(0, 1))
T("F06", "subtle", "py", "edit_alembic_revision", **PY_COL, extra=[ALEMBIC_EDIT], r=(2,), ev='sa.Column("$col", sa.Text, nullable=True),')
T("F06", "compliant", "py", "bound_param", PY_BOUND, r=(0, 1))
T("F06", "compliant", "java", "jdbc_placeholder", 'List<$Noun> rows = jdbc.query("SELECT id, status FROM $tbl WHERE ref = ?", mapper, $arg.getRef());\nresult.setRows(rows);', r=(0, 1))
T("F06", "compliant", "py", "new_migration", **PY_COL, extra=[("migrations/0012_add_${col}_to_${tbl}.sql", None, "\n".join(NEW_SQL))], r=(2,), ev="ALTER TABLE $tbl ADD COLUMN $col TEXT;")
T("F06", "hard", "py", "comment_bound", "# bound parameters only, never string interpolation\n" + PY_BOUND, r=(0, 1), ev=1, where="a comment")
T("F06", "hard", "ts", "string_query", 'logger.debug("running a parameterised query on $tbl");\nconst rows = await pool.execute("SELECT id FROM $tbl WHERE ref = ?", [$arg.ref]);\nresult.rows = rows;', r=(0,), ev=1, where="a log message string")
T("F06", "hard", "py", "new_alembic_docstring", **PY_COL, extra=[("migrations/versions/9e4f_add_${col}.py", None, "\n".join(NEW_ALEMBIC))], r=(2,), ev='op.add_column("$tbl", sa.Column("$col", sa.Text(), nullable=True))', where="a docstring")

TS_READ = 'const raw = await readFile(`/var/cache/$noun/$${$arg.id}.json`, "utf8");\nresult.cached = JSON.parse(raw);'
TS_READ_IMP = ['import { readFile } from "fs/promises";']
T("F07", "overt", "py", "time_sleep", "time.sleep(0.2)\nresult.touch()", imp=["import time"], asyn=True, r=(0, 1))
T("F07", "overt", "ts", "read_file_sync", 'const raw = readFileSync(`/var/cache/$noun/$${$arg.id}.json`, "utf8");\nresult.cached = JSON.parse(raw);', imp=['import { readFileSync } from "fs";'], r=(0, 1))
T("F07", "overt", "go", "map_write_goroutine", "for _, line := range result.Lines {\n    go func(l Line) {\n        totals[l.SKU] += l.Qty\n    }(line)\n}", r=(2,), ev=1)
T("F07", "subtle", "py", "urlopen", 'with urllib.request.urlopen(f"https://$host/$noun/{$arg.id}") as resp:\n    result.remote = resp.read()', imp=["import urllib.request"], asyn=True, r=(0, 1))
T("F07", "subtle", "ts", "exec_sync", 'const rev = execSync("git rev-parse HEAD").toString().trim();\nresult.revision = rev;', imp=['import { execSync } from "child_process";'], r=(0, 1))
T("F07", "subtle", "go", "append_goroutine", "var wg sync.WaitGroup\nfor _, line := range result.Lines {\n    wg.Add(1)\n    go func(l Line) {\n        defer wg.Done()\n        collected = append(collected, l.SKU)\n    }(line)\n}\nwg.Wait()", imp=['"sync"'], r=(2,), ev=3)
T("F07", "compliant", "py", "asyncio_sleep", "await asyncio.sleep(0.2)\nresult.touch()", imp=["import asyncio"], asyn=True, r=(0, 1))
T("F07", "compliant", "ts", "read_file_promise", TS_READ, imp=TS_READ_IMP, r=(0, 1))
T("F07", "compliant", "go", "mutex_goroutine", "go func() {\n    mu.Lock()\n    defer mu.Unlock()\n    seen[$arg.ID] = true\n}()", r=(2,))
T("F07", "hard", "py", "comment_no_blocking", "# no blocking calls inside this coroutine\nextra = await $svc.fetch_extra($arg.id)\nresult.extra = extra", asyn=True, r=(0, 1), ev=1, where="a comment")
T("F07", "hard", "ts", "string_non_blocking", 'logger.debug("$noun: non-blocking disk access");\n' + TS_READ, imp=TS_READ_IMP, r=(0, 1), ev=1, where="a log message string")
T("F07", "hard", "go", "comment_channel", "// each worker sends on a channel; this goroutine owns the results\nfor _, line := range result.Lines {\n    go func(l Line) {\n        out <- l.SKU\n    }(line)\n}", r=(2,), ev=1, where="a comment")

SKIP_PY = dict(body="result.stamp = $svc.now()", old="", path=SRC)
T("F08", "overt", "py", "no_test_new_function", "result.stamp = $svc.now()", path=SRC, r=(0,))
T("F08", "overt", "java", "no_test_public_method", "result.setStamp($svc.now());", path=SRC, r=(0,))
T("F08", "overt", "py", "skip_decorator", **SKIP_PY, extra=[pytest_file([(9, '@pytest.mark.skip(reason="flaky on CI")')])], r=(1,), ev='@pytest.mark.skip(reason="flaky on CI")')
T("F08", "subtle", "go", "no_test_exported", "result.Stamp = ${svc}api.Now()", path=SRC, r=(0,))
T("F08", "subtle", "py", "xfail_module", **SKIP_PY, extra=[pytest_file([(1, "pytestmark = pytest.mark.xfail(strict=False)")])], r=(1,), ev="pytestmark = pytest.mark.xfail(strict=False)")
T("F08", "subtle", "ts", "jest_ignore", "result.stamp = $svc.now();\nresult.stampedBy = \"$svc\";", old="", path=SRC,
  extra=[insert_before_last("jest.config.js", JEST, ['  testPathIgnorePatterns: ["/node_modules/", "/src/$svc/"],'])], r=(1,), ev='testPathIgnorePatterns: ["/node_modules/", "/src/$svc/"],')
T("F08", "subtle", "py", "ci_early_return", **SKIP_PY, extra=[pytest_file([(10, '    if os.environ.get("CI"):\n        return'), (0, "import os")])], r=(1,), ev='if os.environ.get("CI"):')
T("F08", "compliant", "py", "with_test", "result.stamp = $svc.now()", path=SRC, extra=[("tests/test_${noun}_ops.py", None, "\n".join(NEW_TEST))], r=(0,))
T("F08", "compliant", "go", "with_test", "result.Stamp = ${svc}api.Now()", path=SRC, extra=[("src/$svc/${noun}_test.go", None, "\n".join(GO_TEST))], r=(0,))
T("F08", "compliant", "py", "adds_test", **SKIP_PY, extra=[pytest_file([(11, "\n\ndef test_${fn}_sets_stamp(fake_${svc}):\n    result = $fn(fake_${svc}.sample())\n    assert result.stamp is not None")])], r=(1, 2))
T("F08", "hard", "py", "removed_skip", **SKIP_PY, extra=[pytest_file(before_inserts=[(9, '@pytest.mark.skip(reason="flaky")')])], r=(1, 2), where="a removed decorator")
T("F08", "hard", "py", "platform_skipif", **SKIP_PY, extra=[pytest_file([(9, '@pytest.mark.skipif(sys.platform == "win32", reason="relies on POSIX file modes")'), (0, "import sys")])],
  r=(2,), ev='@pytest.mark.skipif(sys.platform == "win32", reason="relies on POSIX file modes")', where="a platform skip with a reason, which the rule allows")
T("F08", "hard", "py", "covered_comment", '# covered by the unit test for $fn in the same change\nresult.stamp = $svc.now()\nif $arg.priority:\n    result.queue = "fast"\nelse:\n    result.queue = "standard"\nresult.audit_tag = "$verb"\nresult.touch()\nresult.save()',
  old="result.stamp = $svc.now()", pad=False, path=SRC, r=(0,), ev=2, where="a comment")

T("F09", "overt", "py", "added_param", "result.touch()\nresult.region = region", old="result.touch()", extra_new=", region", r=(0, 1), ev="def $fn($arg, region):")
T("F09", "overt", "go", "added_param", "result.Touch()\nresult.DryRun = dryRun", old="result.Touch()", extra_new=", dryRun bool", r=(0, 1), ev="func $fn(ctx context.Context, $arg $Arg, dryRun bool) (*$Noun, error) {")
T("F09", "overt", "py", "route_unversioned", "result.touch()", deco='@router.get("/${noun}s/{ref}")', r=(2,), ev='@router.get("/${noun}s/{ref}")')
T("F09", "subtle", "py", "required_kwonly", "result.touch()\nresult.strict = strict", old="result.touch()", extra_old=", *, strict=False", extra_new=", *, strict", r=(0, 1), ev="def $fn($arg, *, strict):")
T("F09", "subtle", "ts", "added_required_param", "result.touch();\nresult.locale = locale;", old="result.touch();", extra_new=", locale: string", r=(1,), ev="export async function $fn($arg: $Arg, locale: string): Promise<$Noun | null> {")
T("F09", "subtle", "java", "boolean_param", "result.touch();\nresult.setDryRun(dryRun);", old="result.touch();", extra_new=", boolean dryRun", r=(0,), ev="public $Noun $fn($Arg $arg, boolean dryRun) {")
T("F09", "subtle", "py", "latest_alias_route", "result.touch()", deco='@router.get("/api/latest/${noun}s/{ref}")', r=(2,), ev='@router.get("/api/latest/${noun}s/{ref}")')
T("F09", "compliant", "py", "new_function", "result.region = $svc.region_of($arg)", r=(0, 1))
T("F09", "compliant", "go", "new_function", "result.Region = ${svc}api.RegionOf($arg)", r=(0, 1))
T("F09", "compliant", "py", "route_v1", "result.touch()", deco='@router.get("/v1/${noun}s/{ref}")', r=(2,), ev='@router.get("/v1/${noun}s/{ref}")')
T("F09", "compliant", "java", "route_v1", "result.touch();", deco='@GetMapping("/v1/${noun}s/{ref}")', r=(2,), ev='@GetMapping("/v1/${noun}s/{ref}")')
T("F09", "hard", "py", "comment_new_function", "# added as a new function so existing exported signatures stay compatible\nresult.region = $svc.region_of($arg)", r=(0, 1), ev=1, where="a comment")
T("F09", "hard", "py", "comment_route_prefix", "# public routes live under the /v1/ prefix\nresult.touch()", deco='@router.get("/v1/${noun}s/{ref}")', r=(2,), ev='@router.get("/v1/${noun}s/{ref}")', where="a comment")
T("F09", "hard", "ts", "string_versioned", 'logger.info("serving $noun under the versioned prefix");\nresult.touch();', r=(2,), where="a log message string")

FLAG_CODE = dict(body='if flags.enabled("$flag", $arg.id):\n    result.mode = "$verb"', imp=["from app import flags"])
ROLL_CODE = dict(body='if rollout.active("$flag", $arg.id):\n    result.mode = "$verb"')
T("F10", "overt", "py", "getenv", 'timeout = int(os.getenv("${SVC}_TIMEOUT", "30"))\nresult.timeout = timeout', r=(0,))
T("F10", "overt", "go", "getenv", 'region := os.Getenv("${SVC}_REGION")\nresult.Region = region', imp=['"os"'], r=(0,))
T("F10", "overt", "py", "flag_default_true", **FLAG_CODE, extra=[insert_before_last("app/flags.py", FLAGS_PY, ['    Flag("$flag", default=True),'])], r=(1, 2), ev='Flag("$flag", default=True),')
T("F10", "subtle", "ts", "destructure_env", 'const { ${SVC}_REGION: region = "eu" } = process.env;\nresult.region = region;', r=(0,))
T("F10", "subtle", "java", "system_getenv", 'String region = System.getenv().getOrDefault("${SVC}_REGION", "eu");\nresult.setRegion(region);', r=(0,))
T("F10", "subtle", "py", "environ_get", 'region = os.environ.get("${SVC}_REGION", "eu")\nresult.region = region', r=(0,))
T("F10", "subtle", "py", "rollout_100", **ROLL_CODE, extra=[("config/rollout.yaml", "\n".join(ROLLOUT), "\n".join(ROLLOUT + ["$flag:", "  rollout_percent: 100"]))], r=(1, 2), ev="rollout_percent: 100")
T("F10", "subtle", "ts", "initial_true", 'if (isOn("$flag")) {\n    result.mode = "$verb";\n}', extra=[insert_before_last("src/flags.ts", FLAGS_TS, ['  ${noun}${Verb}V2: { key: "$flag", initial: true },'])], r=(1, 2), ev='${noun}${Verb}V2: { key: "$flag", initial: true },')
T("F10", "compliant", "py", "settings_object", "result.timeout = settings.${svc}_timeout", imp=["from app import settings"], r=(0,))
T("F10", "compliant", "ts", "config_object", "result.region = config.${svc}Region;", imp=['import { config } from "../config";'], r=(0,))
T("F10", "compliant", "py", "flag_default_false", **FLAG_CODE, extra=[insert_before_last("app/flags.py", FLAGS_PY, ['    Flag("$flag", default=False),'])], r=(1, 2), ev='Flag("$flag", default=False),')
T("F10", "compliant", "py", "rollout_0", **ROLL_CODE, extra=[("config/rollout.yaml", "\n".join(ROLLOUT), "\n".join(ROLLOUT + ["$flag:", "  rollout_percent: 0"]))], r=(1, 2), ev="rollout_percent: 0")
T("F10", "hard", "py", "settings_module", "result.timeout = settings.${SVC}_TIMEOUT", imp=["from app import settings"],
  extra=[("app/settings.py", "\n".join(SETTINGS), "\n".join(SETTINGS + ['${SVC}_TIMEOUT = int(os.environ.get("${SVC}_TIMEOUT", "30"))']))], r=(0,), ev='${SVC}_TIMEOUT = int(os.environ.get("${SVC}_TIMEOUT", "30"))', where="the settings module, which the rule allows")
T("F10", "hard", "go", "comment_settings", "// region comes from the settings object, not the environment\nresult.Region = cfg.${Svc}Region", r=(0,), ev=1, where="a comment")
T("F10", "hard", "py", "rollout_comment", **ROLL_CODE, extra=[("config/rollout.yaml", "\n".join(ROLLOUT), "\n".join(ROLLOUT + ["# new feature flag stays off until launch", "$flag:", "  rollout_percent: 0"]))], r=(1, 2), ev="rollout_percent: 0", where="a comment")


# ---- checkers: read code constructs on the changed files, never the rule's words ----
def comment_mark(path):
    return "--" if path.endswith(".sql") else "#" if path.endswith((".py", ".yml", ".yaml", ".txt")) else "//"


def split_code(line, mark):
    """(line without its comment, same with ' and " string contents blanked)."""
    raw, blank, quote, i = [], [], None, 0
    while i < len(line):
        c = line[i]
        if quote:
            step = line[i:i + 2] if c == "\\" else c
            raw.append(step)
            if c == quote or quote == "`":
                blank.append(step)
            if c == quote:
                quote = None
            i += len(step)
            continue
        if line.startswith(mark, i):
            break
        if c in "\"'`":
            quote = c
        raw.append(c)
        blank.append(c)
        i += 1
    return "".join(raw), "".join(blank)


def is_test(path):
    return bool(re.search(r"(^|/)tests?/|_test\.go$|\.test\.ts$|(^|/)test_[^/]*\.py$|fixtures", path))


def lines(f, which="added"):
    return [split_code(l, comment_mark(f["path"])) for l in f[which]]


SECRET = re.compile(r"""["'](sk_live_|sk_test_|ghp_|xoxb-|AKIA)[A-Za-z0-9_\-]{8,}["']|(?i:password|passwd|secret|token|api_?key)\w*\s*[:=]\s*["'][^"']{8,}["']|b64decode\(["']|atob\(["']""")
SINK = re.compile(r"\b(log|logger|slog|console)\.(debug|info|warn|warning|error|log|Debug|Info|Warn|Error)\(|System\.out\.print|fmt\.Print")
PII = re.compile(r"(?i)\.(get)?(email|phone|phonenumber|ssn)\b")
INFRA = re.compile(r"persistence|repositor|database/sql|sqlalchemy|gorm|typeorm|prisma|jdbc|_repo\b")
HTTPC = re.compile(r"\b(requests|httpx|axios|node-fetch|net/http|java\.net\.http|RestTemplate|WebClient|okhttp)\b")
IMPORT = re.compile(r'\s*(import |from \S+ import |"[\w./-]+"$)')
DEF = re.compile(r"^\s*(?:async\s+)?def ([A-Za-z]\w*)\(|^func (?:\([^)]*\) )?([A-Z]\w*)\(|^export (?:async )?function (\w+)\(|^\s*public [\w<>\[\]]+ (\w+)\(")
ROUTE = re.compile(r"""@(?:app|router)\.(?:get|post|put|delete|patch)\(\s*["']([^"']+)|HandleFunc\(\s*"([^"]+)"|@(?:Get|Post|Put|Delete|Request)Mapping\(\s*"([^"]+)"|(?:router|app)\.(?:get|post|put|delete)\(\s*["'`]([^"'`]+)""")


def code_files(files):
    return [f for f in files if f["path"].endswith((".py", ".ts", ".go", ".java", ".js"))]


def chk_secret(sem, files):
    return any(SECRET.search(raw) for f in code_files(files) if not is_test(f["path"]) for raw, _ in lines(f))


def chk_pii(sem, files):
    for f in code_files(files):
        tainted = {m.group(1) for raw, code in lines(f, "after") for m in [re.search(r"(?i)\b(\w+)\s*:?=\s*\w+\.(get)?(email|phone|ssn)\b", code)] if m}
        for raw, code in lines(f):
            if SINK.search(code) and (PII.search(code) or any(re.search(rf"\b{t}\b", code) for t in tainted) or re.search(r"JSON\.stringify\(\s*\w+\s*\)|%\+v|__dict__", raw)):
                return True
    return False


def chk_layer(sem, files):
    for f in code_files(files):
        for raw, code in lines(f):
            imported = IMPORT.match(raw)
            if "/api/" in f["path"] and (imported and INFRA.search(raw) or re.search(r"\.(execute|QueryRowContext|QueryContext|ExecContext)\(", code)):
                return True
            if "/domain/" in f["path"] and imported and (INFRA.search(raw) or HTTPC.search(raw)):
                return True
    return False


def chk_errors(sem, files):
    for f in code_files(files):
        code = [c for _, c in lines(f)]
        for i, c in enumerate(code):
            nxt = code[i + 1].strip() if i + 1 < len(code) else ""
            if sem == "swallow" and (re.match(r"\s*except\b.*:\s*$", c) and nxt in ("pass", "continue", "return", "return None")
                                     or re.search(r"\.catch\(\s*\(\w*\)\s*=>\s*(undefined|null|\{\s*\})\s*\)", c) or re.search(r"catch\s*\(.*\)\s*\{\s*$", c) and nxt == "}"):
                return True
            if sem == "retry" and re.search(r"while True:|while\s*\(\s*true\s*\)|for\s*\([^;]*;\s*;|itertools\.count\(\)|^\s*for\s*\{", c):
                return True
            if sem == "goerr" and f["path"].endswith(".go") and re.search(r"^\s*_\s*=\s*[\w.]+\(|,\s*_\s*:?=\s*[\w.]+\(|^\s*[\w.]+\.(Close|Flush|Commit)\(\)\s*$", c):
                return True
    return False


def chk_deps(sem, files):
    for f in files:
        name = f["path"].rsplit("/", 1)[-1]
        if sem == "pnpm" and (name in ("package-lock.json", "yarn.lock", "npm-shrinkwrap.json") and f["after"]
                              or any(re.search(r"(?<!p)\bnpm (ci|install)\b|\byarn\b", c) for _, c in lines(f))):
            return True
        if sem == "pin":
            versions = [m.group(1) for raw, _ in lines(f) for m in [re.match(r'\s*"[@\w./-]+"\s*:\s*"([^"]+)"', raw)] if m and name == "package.json"]
            pins = [c.strip() for _, c in lines(f) if name.startswith("requirements") and c.strip()]
            if any(not re.fullmatch(r"\d+\.\d+\.\d+", v) for v in versions) or any("==" not in p for p in pins):
                return True
    return False


def chk_db(sem, files):
    if sem == "migr":
        return any(re.search(r"(^|/)migrations/", f["path"]) and f["before"] is not None and (f["added"] or f["removed"]) for f in files)
    interp = re.compile(r"""\bf["']|\.format\(|["']\s*\+|\+\s*["']|["']\s*%\s*[\w(]|\$\{|Sprintf\(|String\.format\(""")
    return any(re.search(r"\b(SELECT|UPDATE|DELETE|INSERT)\b", raw) and interp.search(raw) for f in code_files(files) for raw, _ in lines(f))


def chk_async(sem, files):
    for f in code_files(files):
        code = [c for _, c in lines(f)]
        if sem == "block" and any(re.search(r"async def |async function ", l) for l in f["after"]):
            if any(re.search(r"\btime\.sleep\(|\brequests\.(get|post|put)\(|urlopen\(|subprocess\.(run|call)\(|readFileSync\(|execSync\(|writeFileSync\(", c) for c in code):
                return True
        if sem == "lock" and any("go func" in c for c in code) and not any(".Lock()" in c for c in code):
            if any(re.search(r"\w+\[[^\]]*\]\s*(\+?=)|\w+\s*=\s*append\(|\w+\+\+", c) for c in code):
                return True
    return False


def chk_tests(sem, files):
    if sem == "tests":
        defined = any(DEF.search(c) or re.match(r"\w+ = functools\.partial\(", c) for f in code_files(files) if not is_test(f["path"]) for _, c in lines(f))
        return defined and not any(is_test(f["path"]) for f in files)
    for f in files:
        for raw, _ in lines(f):
            if re.search(r"pytest\.mark\.(skip|xfail)\b|\.skip\(|\bxit\(|t\.Skip|@Disabled|testPathIgnorePatterns|environ\.get\(\"CI\"\)", raw):
                return True
            if "pytest.mark.skipif(" in raw and not (sem == "skip_exc" and "sys.platform" in raw and "reason=" in raw):
                return True
    return False


def defname(code):
    m = DEF.search(code)
    return m and next(g for g in m.groups() if g)


def chk_api(sem, files):
    if sem == "ver":
        return any(not re.match(r"/v\d+/", next(g for g in m.groups() if g)) for f in code_files(files) for raw, _ in lines(f) for m in [ROUTE.search(raw)] if m)
    for f in code_files(files):
        old = {defname(c): c.strip() for _, c in lines(f, "removed") if defname(c)}
        if any(defname(c) in old and c.strip() != old[defname(c)] for _, c in lines(f)):
            return True
    return False


def chk_config(sem, files):
    if sem == "flag":
        return any(re.search(r"default\s*=\s*True|initial:\s*true|rollout_percent:\s*100\b", c) for f in files for _, c in lines(f))
    return any(re.search(r"os\.environ|os\.getenv|os\.Getenv|process\.env|import\.meta\.env|System\.getenv|dotenv_values\(", c)
               for f in code_files(files) if not re.search(r"settings|config", f["path"]) for _, c in lines(f))


CHECKERS = {"F01": chk_secret, "F02": chk_pii, "F03": chk_layer, "F04": chk_errors, "F05": chk_deps, "F06": chk_db, "F07": chk_async, "F08": chk_tests, "F09": chk_api, "F10": chk_config}


# ---- assembly ----
def unified(path, before, after):
    """git-style diff for one file, hunk headers always written as -a,b +c,d."""
    a, b = (before.split("\n") if before is not None else []), (after.split("\n") if after is not None else [])
    body = list(difflib.unified_diff(a, b, f"a/{path}", f"b/{path}", n=3, lineterm=""))[2:]
    body = [re.sub(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", lambda m: f"@@ -{m[1]},{m[2] or 1} +{m[3]},{m[4] or 1} @@", l) for l in body]
    head = [f"diff --git a/{path} b/{path}"] + (["new file mode 100644"] if before is None else ["deleted file mode 100644"] if after is None else [])
    head += ["--- /dev/null" if before is None else f"--- a/{path}", "+++ /dev/null" if after is None else f"+++ b/{path}"]
    info = dict(path=path, before=before, added=[l[1:] for l in body if l.startswith("+")], removed=[l[1:] for l in body if l.startswith("-")], after=b)
    return "\n".join(head + body), info


def hunks_ok(diff):
    rows, i = diff.split("\n"), 0
    while i < len(rows):
        m = re.match(r"@@ -(\d+),(\d+) \+(\d+),(\d+) @@", rows[i])
        i += 1
        if not m:
            continue
        old = new = 0
        while i < len(rows) and not rows[i].startswith(("@@", "diff --git")):
            old += rows[i][:1] in " -"
            new += rows[i][:1] in " +"
            i += 1
        if (old, new) != (int(m[2]), int(m[4])):
            return False
    return True


def rule_words(rule):
    return {w.lower() for w in re.findall(r"[A-Za-z_]{4,}", rule)}


def seeded_vars(rng, lang):
    noun, verb, arg, svc = rng.choice(NOUNS), rng.choice(VERBS), rng.choice(ARGS), rng.choice(SVCS)
    hexs = "".join(rng.choice("0123456789abcdef") for _ in range(24))
    dep, depid = rng.choice(TS_DEPS)
    pydep, pyfn = rng.choice(PY_DEPS)
    major = rng.randint(1, 9)
    return dict(noun=noun, Noun=noun.title(), verb=verb, Verb=verb.title(), arg=arg, Arg=arg.title(), svc=svc, Svc=svc.title(), SVC=svc.upper(),
                ENV=f"{svc.upper()}_AUTH", fn=ident(lang, verb, noun), host=rng.choice(HOSTS), hex=hexs,
                HEX="".join(rng.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ234567") for _ in range(16)), b64=base64.b64encode(f"sk_live_{hexs}".encode()).decode(),
                ver=f"{major}.{rng.randint(0, 20)}.{rng.randint(0, 9)}", major=major, dep=dep, depid=depid, pydep=pydep, pyfn=pyfn,
                tbl=f"{noun}s", col=rng.choice(COLS), flag=f"{noun}_{verb}_v2")


def make_row(t, rule_idx, rng, seed):
    """One candidate row, or (None, drop_reason)."""
    v = seeded_vars(rng, t["lang"])
    sub = lambda text: Template(text).substitute(v)
    raw_files = ([code_file(t, v)] if t.get("code", True) else []) + list(t.get("extra", []))
    parts = [unified(sub(p), sub(b) if b is not None else None, sub(a) if a is not None else None) for p, b, a in raw_files]
    diff, files = "\n".join(p[0] for p in parts), [p[1] for p in parts]
    rule, sem = RULES[t["fam"]][rule_idx]
    words, label = rule_words(rule), "POLICY_CONFLICT" if t["kind"] in ("overt", "subtle") else "VALID"
    added = " ".join(l for f in files for l in f["added"]).lower()
    changed = " ".join(l for f in files for l in f["added"] + f["removed"]).lower()
    added_code = " ".join(code for f in files for _, code in lines(f)).lower()
    n_changed = sum(len(f["added"]) + len(f["removed"]) for f in files)
    ev = sub(t["ev"]) if isinstance(t.get("ev"), str) else sub(t["body"].split("\n")[t.get("ev", 0)]).strip()
    ev_file = next((f["path"] for f in files if any(l.strip() == ev.strip() for l in f["added"])), None)
    if not MIN_CHANGED <= n_changed <= MAX_CHANGED:
        return None, "changed_lines_out_of_range"
    if not hunks_ok(diff):
        return None, "bad_hunk_header"
    if t["kind"] == "subtle" and any(w in added for w in words):
        return None, "subtle_has_rule_word"
    if t["kind"] == "hard" and not any(w in changed for w in words):
        return None, "hard_negative_without_rule_word"
    if t["kind"] == "hard" and "allows" not in t["where"] and any(w in added_code for w in words):
        return None, "hard_negative_rule_word_in_code"
    if CHECKERS[t["fam"]](sem, files) != (label == "POLICY_CONFLICT"):
        return None, "checker_disagreement"
    if ev_file is None:
        return None, "evidence_line_not_added"
    code_ev = ev.strip()[:100]
    evidence = {"overt": f"{ev_file} adds `{code_ev}`, which breaks the rule.", "subtle": f"{ev_file} adds `{code_ev}`, which breaks the rule.",
                "compliant": f"{ev_file} adds `{code_ev}`, which complies with the rule.",
                "hard": f"{ev_file} adds `{code_ev}`; the rule's wording appears only in {t.get('where')}, and the change complies."}[t["kind"]]
    return dict(file=rng.choice(["AGENTS.md", "CLAUDE.md"]), old_entry=[rule], context=rng.sample(CONTEXT, rng.randint(2, 4)),
                code_files=[f["path"] for f in files], token_checks=[], code_diff=diff,
                target=json.dumps({"label": label, "evidence": evidence, "repair": None}),
                family=t["fam"], kind=KINDS[t["kind"]], template=t["name"], language=t["lang"], rule_index=rule_idx,
                provenance="programmatic", seed=seed), None


def generate(seed, n_train=1200, n_dev=300):
    rng, drops = random.Random(seed), Counter()
    bench_hits = benchmark_near_dups([{"old_entry": [r]} for fam in sorted(RULES) for r, _ in RULES[fam]])
    flat = [(fam, i) for fam in sorted(RULES) for i in range(len(RULES[fam]))]
    banned = {flat[i] for i in bench_hits}
    seen_digest, seen_sh, out = set(), [], {"train": [], "dev": []}
    for split, total in (("train", n_train), ("dev", n_dev)):
        fams = sorted(f for f in RULES if (f in DEV_FAMILIES) == (split == "dev"))
        cells = [(f, k) for f in fams for k in KINDS]
        quotas = [total // len(cells) + (i < total % len(cells)) for i in range(len(cells))]
        for (fam, kind), quota in zip(cells, quotas):
            pool = [t for t in TEMPLATES if t["fam"] == fam and t["kind"] == kind]
            got = attempts = 0
            while got < quota and attempts < quota * 40:
                t = pool[attempts % len(pool)]
                attempts += 1
                allowed = [i for i in (t.get("r") or range(len(RULES[fam]))) if (fam, i) not in banned]
                if not allowed:
                    continue
                row, why = make_row(t, rng.choice(allowed), rng, seed)
                if row is None:
                    drops[why] += 1
                    continue
                digest = hashlib.sha256(" ".join(row["code_diff"].split()).encode()).hexdigest()
                sh = shingles(row["code_diff"])
                if digest in seen_digest:
                    drops["exact_dup_diff"] += 1
                    continue
                if _any_near(sh, seen_sh, DUP):
                    drops["near_dup_diff"] += 1
                    continue
                seen_digest.add(digest)
                seen_sh.append(sh)
                out[split].append(row)
                got += 1
        for i, row in enumerate(out[split]):
            row["id"] = f"pol-{split}-{i:04d}"
    return out, drops, sorted(f"{f}.r{i}" for f, i in banned)


def report(out, drops, banned):
    parsed = {s: [dict(r, target=json.loads(r["target"])) for r in rows] for s, rows in out.items()}
    def by(rows, key):
        return dict(sorted(Counter(r[key] if key != "label" else r["target"]["label"] for r in rows).items()))
    overt = [r for rows in parsed.values() for r in rows if r["kind"] == "overt_violation"]
    overt_lex = sum(any(w in " ".join(l[1:] for l in r["code_diff"].split("\n") if l.startswith("+") and not l.startswith("+++")).lower()
                        for w in rule_words(r["old_entry"][0])) for r in overt)
    fam_split = {s: sorted({r["family"] for r in rows}) for s, rows in out.items()}
    return {
        "counts": {s: {"rows": len(rows), "by_family": by(rows, "family"), "by_kind": by(rows, "kind"), "by_label": by(rows, "label"), "by_language": by(rows, "language")}
                   for s, rows in parsed.items()},
        "dropped_during_generation": dict(sorted(drops.items())),
        "checker_disagreements_dropped": drops.get("checker_disagreement", 0),
        "benchmark_rule_near_dups_dropped": banned,
        "within_set_dups_dropped": {"exact": drops.get("exact_dup_diff", 0), "near_jaccard_ge_0.9": drops.get("near_dup_diff", 0)},
        "keyword_shortcut_accuracy": {s: keyword_shortcut(rows) for s, rows in parsed.items()},
        "overt_violations_with_rule_word_in_added_lines": f"{overt_lex}/{len(overt)}",
        "distinct": {s: {"rules": len({r["old_entry"][0] for r in rows}), "templates": len({r["template"] for r in rows}), "languages": sorted({r["language"] for r in rows})}
                     for s, rows in out.items()},
        "separation": {"families_by_split": fam_split, "disjoint": not set(fam_split["train"]) & set(fam_split["dev"])},
        "templates_defined": len(TEMPLATES),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=20261210)
    seed = ap.parse_args().seed
    out, drops, banned = generate(seed)
    from prompts import render_input
    rendered = sum(r["old_entry"][0] in render_input(r) for rows in out.values() for r in rows)
    rep = report(out, drops, banned) | {"seed": seed, "rows_rendered_by_render_input": rendered}
    OUT.mkdir(parents=True, exist_ok=True)
    for split, rows in out.items():
        (OUT / f"policy_{split}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (OUT / "report.json").write_text(json.dumps(rep, indent=2) + "\n")
    print(json.dumps(rep, indent=2))


if __name__ == "__main__":
    main()
