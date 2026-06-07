# Codex Claude DeepSeek Stock Manual Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and verify a formal Word operation manual for using Codex to control local Claude Code, with DeepSeek V4 Pro and skills, for A-share and A-share ETF swing-stock research.

**Architecture:** Produce a deterministic document pipeline: a Python manuscript/builder script creates the DOCX from structured sections, a verification script checks required content and document readability, and the Documents skill render workflow verifies visual layout before delivery. The generated Word file is the only final user-facing deliverable.

**Tech Stack:** Python, `python-docx`, bundled Codex document dependencies, LibreOffice render via Documents skill `render_docx.py`, git.

---

## File Structure

- Create: `work/generate_stock_manual.py`  
  Builds the Word manual with explicit styles, headings, tables, callouts, checklists, task templates, skill drafts, and disclaimer sections.
- Create: `work/verify_stock_manual.py`  
  Opens the generated DOCX, extracts paragraphs/tables, and verifies required chapters and constraints.
- Create: `work/rendered_stock_manual/`  
  Internal QA directory for rendered page PNGs and optional PDF.
- Create: `outputs/Codex指挥ClaudeCode与DeepSeekV4Pro辅助选股操作手册.docx`  
  Final deliverable.
- Modify: `docs/superpowers/plans/2026-06-07-codex-claude-deepseek-stock-manual.md`  
  Track implementation checklist progress.

## Task 1: Resolve Document Runtime And Design Tokens

**Files:**
- Read: Documents skill `references/design_presets.md`
- Read: Documents skill `references/header_templates.md`
- No output file changes except checklist updates.

- [ ] **Step 1: Load workspace document dependencies**

Run: use `codex_app.load_workspace_dependencies`.

Expected: output lists usable Python runtime and document libraries.

- [ ] **Step 2: Read design preset reference**

Run:

```bash
sed -n '1,260p' /Users/xiaoweibubailan/.codex/plugins/cache/openai-primary-runtime/documents/26.601.10930/skills/documents/references/design_presets.md
```

Expected: output includes preset tokens for `compact_reference_guide` or equivalent dense operator-reference style.

- [ ] **Step 3: Read header template reference**

Run:

```bash
sed -n '1,220p' /Users/xiaoweibubailan/.codex/plugins/cache/openai-primary-runtime/documents/26.601.10930/skills/documents/references/header_templates.md
```

Expected: output includes a professional first-page header pattern suitable for a handbook/manual.

- [ ] **Step 4: Choose preset**

Use `compact_reference_guide` unless the reference file shows a closer alias for dense operator manuals. Apply a restrained technical palette, explicit margins, explicit heading styles, real Word lists, and table geometry.

## Task 2: Write Verification Script First

**Files:**
- Create: `work/verify_stock_manual.py`
- Test target: `outputs/Codex指挥ClaudeCode与DeepSeekV4Pro辅助选股操作手册.docx`

- [ ] **Step 1: Create the failing verifier**

Create `work/verify_stock_manual.py` with this exact behavior:

```python
from __future__ import annotations

import sys
from pathlib import Path

from docx import Document


OUTPUT = Path("outputs/Codex指挥ClaudeCode与DeepSeekV4Pro辅助选股操作手册.docx")

REQUIRED_PHRASES = [
    "本机 AI 选股指挥链路",
    "账户与策略前提",
    "Codex 总控流程",
    "Claude Code + DeepSeek V4 Pro 执行流程",
    "选股策略框架",
    "每日/每周 SOP",
    "可复制任务模板与 skill 草案",
    "附录：数据源、风险声明、失败处理",
    "1 万元",
    "A 股与 A 股 ETF",
    "1-4 周",
    "进取波段",
    "最多 2-3 个",
    "8%-12%",
    "12%-25%",
    "用户 -> Codex -> 本机 Claude Code -> DeepSeek V4 Pro + skills",
    "非投资建议",
    "skill 草案",
    "未经完整 TDD 验证",
]


def collect_text(doc: Document) -> str:
    parts: list[str] = []
    for paragraph in doc.paragraphs:
        parts.append(paragraph.text)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                parts.append(cell.text)
    return "\n".join(parts)


def main() -> int:
    if not OUTPUT.exists():
        print(f"missing output: {OUTPUT}")
        return 1

    doc = Document(str(OUTPUT))
    text = collect_text(doc)
    missing = [phrase for phrase in REQUIRED_PHRASES if phrase not in text]

    if missing:
        print("missing required phrases:")
        for phrase in missing:
            print(f"- {phrase}")
        return 1

    if len(doc.paragraphs) < 120:
        print(f"too few paragraphs: {len(doc.paragraphs)}")
        return 1

    if len(doc.tables) < 6:
        print(f"too few tables: {len(doc.tables)}")
        return 1

    print("stock manual verification passed")
    print(f"paragraphs={len(doc.paragraphs)} tables={len(doc.tables)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 2: Run verifier and confirm RED**

Run:

```bash
python work/verify_stock_manual.py
```

Expected: FAIL with `missing output: outputs/Codex指挥ClaudeCode与DeepSeekV4Pro辅助选股操作手册.docx`.

- [ ] **Step 3: Commit verifier**

Run:

```bash
git add work/verify_stock_manual.py docs/superpowers/plans/2026-06-07-codex-claude-deepseek-stock-manual.md
git commit -m "test: add stock manual verifier"
```

Expected: commit succeeds.

## Task 3: Build Word Manual Generator

**Files:**
- Create: `work/generate_stock_manual.py`
- Create: `outputs/Codex指挥ClaudeCode与DeepSeekV4Pro辅助选股操作手册.docx`

- [ ] **Step 1: Create document generator**

Create `work/generate_stock_manual.py` using `python-docx`. The script must:

- Set page size and margins explicitly.
- Define title, subtitle, heading, body, caption, table, checklist, and callout styles.
- Build the 8 required chapters from the approved design spec.
- Include at least 6 tables:
  - Role responsibility matrix.
  - Strategy scoring table.
  - Data source and usage table.
  - Risk veto table.
  - Daily/weekly SOP table.
  - Template inventory table.
- Include all required templates:
  - Codex 总控提示词.
  - Claude Code 盘前筛选任务模板.
  - Claude Code 数据抓取任务模板.
  - DeepSeek V4 Pro 候选复核任务模板.
  - DeepSeek V4 Pro 反方审查任务模板.
  - 风控官任务模板.
  - 盘后复盘模板.
  - 盘前筛选员 skill 草案.
  - 候选复核员 skill 草案.
  - 风控官 skill 草案.
  - 复盘员 skill 草案.
- Save exactly to `outputs/Codex指挥ClaudeCode与DeepSeekV4Pro辅助选股操作手册.docx`.

- [ ] **Step 2: Run generator**

Run:

```bash
python work/generate_stock_manual.py
```

Expected: stdout includes `saved outputs/Codex指挥ClaudeCode与DeepSeekV4Pro辅助选股操作手册.docx`.

- [ ] **Step 3: Run verifier and confirm GREEN**

Run:

```bash
python work/verify_stock_manual.py
```

Expected: PASS with `stock manual verification passed`.

## Task 4: Render And Visual QA

**Files:**
- Read: `outputs/Codex指挥ClaudeCode与DeepSeekV4Pro辅助选股操作手册.docx`
- Create: `work/rendered_stock_manual/page-*.png`
- Optional create: `work/rendered_stock_manual/*.pdf`

- [ ] **Step 1: Render DOCX**

Run with the bundled Documents skill renderer:

```bash
python /Users/xiaoweibubailan/.codex/plugins/cache/openai-primary-runtime/documents/26.601.10930/skills/documents/render_docx.py outputs/Codex指挥ClaudeCode与DeepSeekV4Pro辅助选股操作手册.docx --output_dir work/rendered_stock_manual --emit_pdf
```

Expected: PNG pages appear in `work/rendered_stock_manual/`. If LibreOffice is missing, record the exact failure and continue with structural QA only.

- [ ] **Step 2: Inspect rendered pages**

Open representative page PNGs with `view_image`, including page 1, a middle page with tables/templates, and the final page.

Expected: no clipped text, overlapping text, broken tables, missing glyphs, or excessive blank gaps.

- [ ] **Step 3: Fix layout if needed**

If visual QA finds issues, update `work/generate_stock_manual.py`, regenerate the DOCX, rerun `work/verify_stock_manual.py`, and render again.

Expected: all checks pass before final delivery.

## Task 5: Final Commit And Delivery

**Files:**
- Commit: `work/generate_stock_manual.py`
- Commit: `work/verify_stock_manual.py`
- Commit: `outputs/Codex指挥ClaudeCode与DeepSeekV4Pro辅助选股操作手册.docx`
- Commit: `docs/superpowers/plans/2026-06-07-codex-claude-deepseek-stock-manual.md`

- [ ] **Step 1: Check git status**

Run:

```bash
git status --short
```

Expected: only planned files are modified or untracked.

- [ ] **Step 2: Commit final deliverable**

Run:

```bash
git add work/generate_stock_manual.py work/verify_stock_manual.py outputs/Codex指挥ClaudeCode与DeepSeekV4Pro辅助选股操作手册.docx docs/superpowers/plans/2026-06-07-codex-claude-deepseek-stock-manual.md
git commit -m "docs: add Codex Claude DeepSeek stock manual"
```

Expected: commit succeeds.

- [ ] **Step 3: Final response**

Respond with a short summary and link only the final DOCX from `outputs/`. Mention whether render QA passed or, if LibreOffice was unavailable, that structural QA passed but visual render QA could not be completed.

## Self-Review

Spec coverage:

- The plan creates the final Word file in `outputs/`.
- The verifier enforces the approved 8 chapters and key constraints.
- The generator task includes the local orchestration chain and all required templates/skill drafts.
- The render task follows the Documents skill render-and-inspect gate.
- The final response discipline matches the projectless output rule.

Placeholder scan:

- No unresolved placeholders or unspecified test commands remain.
- The only conditional language is the explicit LibreOffice fallback required by the Documents skill.

Type consistency:

- Output path is identical across generator, verifier, renderer, and final delivery.
- The required phrase list matches the approved design spec.
