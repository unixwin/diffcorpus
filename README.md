# diffcorpus — 统一差分语料包

把散落在审计/找茬/修复工作区里的差分测试语料整合为一个成形资产包。
每条用例是一个 shell 片段，runner 将它分别交给 **GNU bash 5.3.20（oracle）**
与目标 shell 以 `-c` 非交互运行，归一化后逐项比对 stdout / stderr / 退出码 / 超时。
期望不落金标，全部由 oracle 在运行时现场给出。

## 构成

| 分区 | 来源 | 数量 |
|---|---|---|
| `cases/` | audit-r1/r2（原 rubash-audit/mytests 的 cases.py + cases2.py） | 246 |
| `cases/` | hunt-r1（原 rubash-hunt-runs/2026-10-25-r1，case 语义 + job 控制） | 60 |
| `cases-gnu/`（默认不加载） | GNU bash 5.3 官方 tests/ 试点转换 | 6 / 全量 83 文件待定 |

主语料按领域分文件（29 个领域），逐例出处、原始类别与分节见 `MANIFEST.md` /
`manifest.json`；逐例另含**平台适用性**标注（`platform`：linux-only / posix /
windows-ok / android-constrained / all / unknown，及命中规则 `platform_rule`)，
为将来在 Windows/macOS/Android 上跑全量预留分流依据。GNU 分区的逐文件盘点
（含同一套平台标注）见 `gnu-tests-manifest.json`。
整合与校验结论见 `REPORT.md`。

两份历史快照的差异见[历史结果的来源](#历史结果的来源)。

## 跑法

```bash
cd ~/workspace/diffcorpus
# 对 rubash（任意二进制）：结果写 results-rubash.json
python3 runner.py --target rubash --rubash /path/to/rubash
# 对 niubash：results-niubash.json（NIUBASH 环境变量可覆盖路径）
python3 runner.py --target niubash
# oracle 自检（包健康度，应全过）：results-gnu.json
python3 runner.py --target gnu
# 只跑子集 / 带上 GNU 试点分区
python3 runner.py --target rubash --rubash /path/to/rubash --only pe01
python3 runner.py --target rubash --rubash /path/to/rubash --include-gnu --only gnu-
```

环境变量 `GNU_BASH` / `RUBASH` / `NIUBASH` 可覆盖二进制路径（与原 audit runner 同名同义）。
每例隔离临时目录、固定 `LC_ALL=C TZ=UTC PATH=/usr/bin:/bin HOME=<tmp>`、超时 8s；
stderr 归一化二进制路径/名、临时目录随机后缀与时间数值后比较（真实差异保留）。

失败标注：`gl08`、`ms10` 是已定谳的稳定失败集，输出记为 `FAIL(known-stable)` 并单列；
其余失败记为 NEW。退出码：无 NEW 失败为 0，否则为 1。

## 历史结果的来源

[整合校验报告 §4](REPORT.md) 和 [validate.log](validate.log) 对应 **304/306**。
两份快照均未保存 `target`、跑测日期或被测提交号。下表按 JSON 中的 `rubash` 路径辨认构建，
提交号指文件首次进入 diffcorpus 的提交。

| 快照 | 被测路径（相对工作区） | 通过 | 已知失败 | 其他失败 | 入库提交 |
|---|---|---:|---|---:|---|
| [results.json](results.json) | `rubash-audit/rubash/target/release/rubash` | 279/306 | gl08、ms10 | 25 | `8d09d7d` |
| [results-validate-rubash.json](results-validate-rubash.json) | `rubash-150/integration/rubash/target/debug/rubash` | 304/306 | gl08、ms10 | 0 | `46e9976` |

据报告，debug 构建的源码树与校验时上游 `ec279df1` 的树相同。audit 的 release 构建版本未知。
`pf203` 的 GNU 输出记录了当时的 Unix 秒数，release 为 `1793239133`（2026-10-29 UTC），
debug 为 `1792929755`（2026-10-25 UTC）。按运行机时钟，release 快照较晚，无法由此推断源码新旧。

两份记录均指向 `rubash-audit/gnu-bash-5.3.20/bin/bash`，输入与默认 `cases/` 的 306 条逐项一致，
不含 GNU 试点。每次都在同一条记录内比较归一化后的 stdout、stderr、退出码和超时状态。
跨快照的 GNU 输出仅在 `pf203`（时间）和 `sb01`（临时路径）不同，两例在各自跑测中均通过。
release 的 `new_failures` 恰好是 debug 通过的那 25 条。仅凭这些记录无法将差异归因于构建模式。

在仓库根目录可直接复核已保存的结果，无需执行被测 shell。若本地已覆盖快照，请使用 `8d09d7d` 的文件。

```bash
python3 - <<'PY'
import json
from pathlib import Path
from runner import KNOWN_STABLE, load_all_cases

cases = load_all_cases()
for name in ("results.json", "results-validate-rubash.json"):
    data = json.loads(Path(name).read_text(encoding="utf-8"))
    rows = data["results"]
    assert [(r["id"], r["category"], r["script"]) for r in rows] == cases
    failed = []
    for r in rows:
        passed = all(r["gnu"][k] == r["rubash"][k] for k in ("stdout", "stderr", "exit", "timeout"))
        assert passed == r["pass"], r["id"]
        if not passed:
            failed.append(r["id"])
    known = [i for i in failed if i in KNOWN_STABLE]
    new = [i for i in failed if i not in KNOWN_STABLE]
    assert (known, new) == (data["known_stable_failures"], data["new_failures"])
    assert (len(rows), len(rows) - len(failed), len(failed)) == (data["total"], data["pass"], data["fail"])
    print(name, len(rows) - len(failed), "/", len(rows), known, new)
PY
```

未指定 `--target` 时 runner 默认写入 `results.json`。新跑测请用 `--out` 指定独立文件，
避免覆盖历史快照。新结果顶层记录实际选择的 `target`（默认 `rubash`）和
`run_date_utc`（ISO 8601 格式的 UTC 开始时间）。可用 `--profile debug` 或
`--profile release` 填写 `profile`，用 `--commit-sha` 填写被测二进制对应的源码
`commit_sha`（完整的 40 或 64 位十六进制提交号）。

两项可独立省略，缺省时值及对应的 `profile_source` 或 `commit_sha_source` 均为
`unknown`。手动提供的项标为 `user-provided`，仅检查格式，未核验二进制来源。
runner 不根据路径或语料仓库的提交推断构建信息。

## 再生

```bash
python3 tools/import_sources.py    # 从三源重建 cases/ + manifest.json（脚本逐字保真）
python3 tools/gnu_inventory.py     # 重建 gnu-tests-manifest.json
python3 tools/convert_gnu.py       # 重建 cases-gnu/ 试点六条
python3 tools/build_manifest_md.py # 重建 MANIFEST.md
```
