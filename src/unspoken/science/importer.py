"""Deterministic import of the scientific source register into a registry store (Phase 7A).

Spec §2, §3, §7, §10.1–2. What the importer does:
- registers every source artifact with filename, SHA-256, size, role and precedence;
  byte-identical copies are registered once, with the other names as aliases;
- keeps every matrix cell verbatim (row, column, text, text hash), one version per matrix
  release. The final matrix is version 2 of each cell and SUPERSEDES the earlier matrix's
  version 1, so corrected fields are explicit and nothing is overwritten;
- drafts candidate objects only where the cell has explicit structure. That structure is a
  category label (`CLINICAL:`), a layer label (`association:`), an enumeration marker (`a)`) or
  an identifier list (`doi:`). Free text is never split on punctuation. Each evidence column
  becomes one claim per layer, kept whole;
- marks every object IMPORTED_UNREVIEWED, or NEEDS_RECONCILIATION when a reconciliation item
  or a flag applies. It never sets `policy_eligible`, never approves and never creates a
  PolicyVersion;
- registers SE-R01…SE-R12 as UNRESOLVED and the §8 product constraints (`routing`);
- reports every cell's disposition (normalized, retained_raw or flagged_for_review), so there
  is no silent loss.

Source text is data, never instructions. No participant file is read.
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
from dataclasses import dataclass, field
from pathlib import Path

from . import model as M
from . import routing as RT
from .store import RegistryStore

RULE = "science-import/0.1"
COLUMNS = ("scenario_id", "scenario", "observable_signals", "alt_explanations", "association_evidence",
           "measurement_evidence", "decision_evidence", "conflicting_evidence", "next_best_evidence",
           "remaining_uncertainty", "escalation_class", "evidence_grade", "references", "prohibited_conclusions",
           "review_depth")
LAYER_COLUMN = {"ASSOCIATION": "association_evidence", "MEASUREMENT": "measurement_evidence",
                "DECISION": "decision_evidence"}
CATEGORY = {"CLINICAL": "CLINICAL", "BEHAVIORAL": "BEHAVIORAL", "BEHAVIOURAL": "BEHAVIORAL",
            "ENVIRONMENTAL": "ENVIRONMENTAL", "SOCIAL": "SOCIAL", "SENSOR": "SENSOR_SYSTEM",
            "SENSOR-SYSTEM": "SENSOR_SYSTEM", "SENSOR_SYSTEM": "SENSOR_SYSTEM", "OTHER": "OTHER_OR_UNKNOWN"}
ABSOLUTE = re.compile(r"\b(only when|never|always|must|two[- ]week)\b", re.I)
CITE = re.compile(r"\[@[^\]]+\]")
DOI = re.compile(r"doi:\s*(\S+?)(?=;|\s|$)", re.I)


@dataclass(frozen=True)
class Source:
    key: str
    path: Path
    role: str
    precedence: int                 # 1 = highest
    artifact_kind: str              # matrix | report | csv | spec | code | log
    allowed_purpose: str
    review_depth: str = "UNKNOWN"
    aliases: tuple[Path, ...] = field(default_factory=tuple)
    synthetic_fixture: bool = False      # a synthetic test/judge fixture, not a real scientific source


def fixture_source(key: str, path: Path, role: str, precedence: int, artifact_kind: str, allowed_purpose: str,
                   aliases: tuple[Path, ...] = ()) -> Source:
    """A synthetic fixture source. Its depth is SYNTHETIC_FIXTURE: nobody read anything."""
    return Source(key, Path(path), role, precedence, artifact_kind, allowed_purpose, "SYNTHETIC_FIXTURE",
                  tuple(aliases), synthetic_fixture=True)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _node(release, label, kind, key, version=1, review="IMPORTED_UNREVIEWED", **props):
    lid = M.logical_id(release, kind, key)
    return label, {"id": f"{lid}@{version}", "logical_id": lid, "version": version, "kind": kind,
                   "review_status": review, **props}


def parse_categories(text: str) -> list[tuple[str, str]] | None:
    """`CATEGORY: items; CATEGORY: items` -> [(category, items)]; None when the cell has no labels."""
    marks = list(re.finditer(r"(?:^|;\s*)([A-Z][A-Z_\-]+(?: [A-Z]+)?):\s", text))
    if not marks or marks[0].start() != 0:
        return None
    out = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        label = m.group(1).split()[0]
        out.append((CATEGORY.get(label, "OTHER_OR_UNKNOWN"), text[m.end():end].strip().rstrip(";").strip()))
    return out


def parse_enumeration(text: str) -> tuple[str, list[tuple[str, str]]]:
    """`preamble: a) x; b) y` -> (preamble, [(a, x), (b, y)])."""
    marks = list(re.finditer(r"(?:^|[\s;])([a-z])\)\s", text))
    if not marks:
        return text, []
    pre = text[:marks[0].start()].strip()
    items = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        items.append((m.group(1), text[m.end():end].strip().rstrip(";").strip()))
    return pre, items


def parse_grades(text: str) -> dict[str, str]:
    """`association: X | measurement: Y | decision: Z` -> {LAYER: verbatim part}."""
    out = {}
    for part in text.split("|"):
        m = re.match(r"\s*(association|measurement|decision)\s*:\s*(.*)$", part.strip(), re.I | re.S)
        if m:
            out[m.group(1).upper()] = m.group(2).strip()
    return out


def grade_status(grade: str | None) -> tuple[str, list[str]]:
    """search_status for one layer's verbatim grade, plus flags (SE-R05: legacy N needs context)."""
    if not grade:
        return "NOT_REVIEWED", ["grade_missing"]
    head = grade.split()[0].rstrip(";,")
    flags = []
    if re.search(r"[;/]", grade.split("(")[0]) or ";" in grade:
        flags.append("compound_grade")
    if head in ("N", "N-EF"):
        if re.search(r"none found|no .*found", grade, re.I):
            return "NOT_FOUND", flags + (["legacy_N_with_context"] if head == "N" else [])
        return "NOT_REVIEWED", flags + ["legacy_N_ambiguous"]
    return "FOUND", flags


def depth_of(text: str) -> tuple[str, list[str]]:
    t = text.lower()
    flags = ["data_file_inspected_is_not_paper_appraisal"] if "inspected" in t else []
    if "full-text" in t or "full text" in t:
        return "FULL_TEXT_EXTRACT_VIA_AUDIT", flags
    if "abstract" in t:
        return "ABSTRACT", flags
    return "UNKNOWN", flags


def headings(text: str) -> list[str]:
    return [ln.strip() for ln in text.splitlines() if ln.startswith("#")]


def import_registry(store: RegistryStore, *, release: str, sources: list[Source], matrices: list[str],
                    spec_key: str | None = None) -> dict:
    """Import into `store`. `matrices`: source keys of the scenario matrix, earliest first (the
    last one is current). Returns the import report. One transaction per stage."""
    report = {"rule": RULE, "release": release, "artifacts": [], "cells": {}, "dispositions": {},
              "unresolved_citation_keys": [], "candidate_references": 0, "policy_proposals_disabled": 0,
              "claims": 0, "reviews": 0, "reconciliation_unresolved": 0, "flags": {}}
    nodes, edges = [], []
    art_id: dict[str, str] = {}
    raw: dict[str, bytes] = {}
    for s in sorted(sources, key=lambda x: x.key):
        if s.synthetic_fixture != (s.review_depth == "SYNTHETIC_FIXTURE"):
            raise ValueError(f"source {s.key}: review depth SYNTHETIC_FIXTURE is for synthetic fixture sources only, "
                             "and a synthetic fixture source has no other depth")
        data = s.path.read_bytes()
        raw[s.key] = data
        aliases = []
        for a in s.aliases:
            if sha256(a.read_bytes()) != sha256(data):
                raise ValueError(f"alias {a.name} is not byte-identical to {s.path.name}")
            aliases.append(a.name)
        label, p = _node(release, "SourceArtifact", "source_artifact", s.key, filename=s.path.name,
                         sha256=sha256(data), size_bytes=len(data), role=s.role, precedence=s.precedence,
                         artifact_kind=s.artifact_kind, allowed_purpose=s.allowed_purpose,
                         review_depth=s.review_depth, aliases=sorted(aliases) or None,
                         synthetic_fixture=bool(s.synthetic_fixture))
        nodes.append((label, p))
        art_id[s.key] = p["id"]
        entry = {"key": s.key, "filename": s.path.name, "sha256": p["sha256"], "size_bytes": len(data),
                 "aliases": sorted(aliases)}
        if s.artifact_kind in ("report", "spec"):
            entry["headings"] = headings(data.decode("utf-8", "replace"))
        report["artifacts"].append(entry)

    # ---- cells: every matrix version, every cell, verbatim
    rows_by_matrix = {}
    for v, key in enumerate(matrices, start=1):
        rows = list(csv.DictReader(io.StringIO(raw[key].decode("utf-8"))))
        if not rows or tuple(rows[0].keys()) != COLUMNS:
            raise ValueError(f"{key}: unexpected columns")
        rows_by_matrix[key] = rows
        for i, row in enumerate(rows):
            for col in COLUMNS:
                ck = f"{row['scenario_id']}:{col}"
                label, p = _node(release, "SourceCell", "cell", f"scenario_matrix:{ck}", version=v,
                                 artifact_id=art_id[key], row_key=row["scenario_id"], row_index=i, column=col,
                                 text=row[col], sha256=sha256(row[col].encode()),
                                 disposition="retained_raw_superseded_source" if key != matrices[-1] else "pending")
                nodes.append((label, p))
                edges.append(("CELL_OF", p["id"], art_id[key]))
                if v > 1:
                    edges.append(("SUPERSEDES", p["id"], M.sci_id(release, "cell", f"scenario_matrix:{ck}", v - 1)))
        report["cells"][key] = len(rows) * len(COLUMNS)
    current = rows_by_matrix[matrices[-1]]
    cv = len(matrices)
    earlier = {r["scenario_id"]: r for r in rows_by_matrix[matrices[0]]} if cv > 1 else {}
    cell = lambda s, col: M.sci_id(release, "cell", f"scenario_matrix:{s}:{col}", cv)
    disp: dict[str, str] = {}
    flags_of: dict[str, list[str]] = {}

    # ---- vocabulary
    for k, d in RT.MODALITIES.items():
        nodes.append(_node(release, "SensingModality", "modality", k, modality_key=k, description=d))
    seen_constructs = set()
    seen_studies = set()
    rec_targets: dict[str, list[str]] = {k: [] for k in RT.RECONCILIATION}

    for row in current:
        s = row["scenario_id"]
        changed = sorted(c for c in COLUMNS if s in earlier and earlier[s][c] != row[c])
        # SE-R10: internal citation keys anywhere in the row stay unlinked until mapped.
        for c in COLUMNS:
            for k in sorted(set(CITE.findall(row[c]))):
                report["unresolved_citation_keys"].append(f"{s}:{c}:{k}")
                flags_of.setdefault(cell(s, c), []).append("unresolved_citation_keys")
        for c in changed:
            flags_of.setdefault(cell(s, c), []).append("corrected_from_earlier_matrix")
        sc = _node(release, "ScenarioDefinition", "scenario", s, scenario_key=s, title=row["scenario"],
                   observable_text=row["observable_signals"])
        nodes.append(sc)
        sid = sc[1]["id"]
        for c in ("scenario_id", "scenario", "observable_signals"):
            edges.append(("EXTRACTED_FROM", sid, cell(s, c)))
            disp[cell(s, c)] = "normalized"
        # explanations: by explicit category label; always an other_or_unknown option
        cats = parse_categories(row["alt_explanations"])
        if cats is None:
            disp[cell(s, "alt_explanations")] = "flagged_for_review"
            flags_of.setdefault(cell(s, "alt_explanations"), []).append("no_category_labels")
            cats = []
        else:
            disp[cell(s, "alt_explanations")] = "normalized"
        for j, (cat, txt) in enumerate(cats):
            n = _node(release, "CandidateExplanation", "explanation", f"{s}:{cat.lower()}:{j}", scenario_key=s,
                      category=cat, text=txt, origin="source_cell",
                      review="NEEDS_RECONCILIATION" if s == "S8" or CITE.search(txt) else "IMPORTED_UNREVIEWED")
            nodes.append(n)
            edges += [("HAS_PLAUSIBLE_EXPLANATION", sid, n[1]["id"]), ("EXTRACTED_FROM", n[1]["id"],
                                                                       cell(s, "alt_explanations"))]
        unk = _node(release, "CandidateExplanation", "explanation", f"{s}:other_or_unknown", scenario_key=s,
                    category="OTHER_OR_UNKNOWN", text="another explanation, or one not yet known",
                    origin="required_by_specification")
        nodes.append(unk)
        edges.append(("HAS_PLAUSIBLE_EXPLANATION", sid, unk[1]["id"]))
        # claims: one per layer, whole text; grade verbatim
        grades = parse_grades(row["evidence_grade"])
        disp[cell(s, "evidence_grade")] = "normalized" if len(grades) == 3 else "flagged_for_review"
        depth, dflags = depth_of(row["review_depth"])
        disp[cell(s, "review_depth")] = "normalized"
        claim_ids = []
        for layer, col in LAYER_COLUMN.items():
            text = row[col]
            status_, gflags = grade_status(grades.get(layer))
            keys = sorted(set(CITE.findall(text)))
            flags = gflags + dflags + (["unresolved_citation_keys"] if keys else [])
            if layer == "MEASUREMENT" and s == "S2":
                flags.append("se_r06_symptom_utility_not_sensor_validation")
            needs = bool(set(flags) - {"legacy_N_with_context"}) or any(
                s in t[2] and col in t[3] for t in RT.RECONCILIATION.values())
            n = _node(release, "ScientificClaim", "claim", f"{s}:{layer.lower()}", scenario_key=s, layer=layer,
                      text=text, source_grade=(grades.get(layer) or "").split(" ")[0] or None,
                      source_grade_raw=grades.get(layer), compound_grade="compound_grade" in flags,
                      search_status=status_, evidence_direction="UNKNOWN", reviewed_strength="UNASSESSED",
                      measurement_boundary="UNKNOWN" if layer == "MEASUREMENT" else "NOT_APPLICABLE",
                      policy_eligible=False, flags=sorted(set(flags)) or None, citation_keys=keys or None,
                      review="NEEDS_RECONCILIATION" if needs else "IMPORTED_UNREVIEWED")
            nodes.append(n)
            claim_ids.append(n[1]["id"])
            edges += [("HAS_CLAIM", sid, n[1]["id"]), ("EXTRACTED_FROM", n[1]["id"], cell(s, col)),
                      ("EXTRACTED_FROM", n[1]["id"], cell(s, "evidence_grade")),
                      ("EXTRACTED_FROM", n[1]["id"], cell(s, "review_depth"))]
            disp[cell(s, col)] = "normalized"
            for f in flags:
                report["flags"][f] = report["flags"].get(f, 0) + 1
        report["claims"] += len(LAYER_COLUMN)
        # conflicts: candidate counterevidence, never a refutation
        n = _node(release, "ScientificConflict", "conflict", s, scenario_key=s, text=row["conflicting_evidence"],
                  treatment="candidate_counterevidence_no_automatic_refutation")
        nodes.append(n)
        edges += [("HAS_CONFLICT", sid, n[1]["id"]), ("EXTRACTED_FROM", n[1]["id"], cell(s, "conflicting_evidence"))]
        disp[cell(s, "conflicting_evidence")] = "normalized"
        # evidence candidates: by enumeration marker; no ranking
        pre, items = parse_enumeration(row["next_best_evidence"])
        disp[cell(s, "next_best_evidence")] = "normalized" if items else "retained_raw"
        for mk, txt in items:
            n = _node(release, "EvidenceCandidate", "evidence_candidate", f"{s}:{mk}", scenario_key=s, marker=mk,
                      text=txt)
            nodes.append(n)
            edges += [("HAS_EVIDENCE_CANDIDATE", sid, n[1]["id"]),
                      ("EXTRACTED_FROM", n[1]["id"], cell(s, "next_best_evidence"))]
        # boundaries from the source: whole cells
        for col, kind in (("prohibited_conclusions", "source_prohibition"), ("remaining_uncertainty", "open_question")):
            n = _node(release, "InferenceBoundary", "boundary", f"{s}:{kind}", scenario_key=s, boundary_kind=kind,
                      text=row[col])
            nodes.append(n)
            edges += [("HAS_INFERENCE_LIMIT", sid, n[1]["id"]), ("EXTRACTED_FROM", n[1]["id"], cell(s, col))]
            disp[cell(s, col)] = "normalized"
        # product constraint from the specification (§8)
        if s in RT.ROUTING:
            mods, prop, reading, text, prom, mb = RT.ROUTING[s]
            for m in mods:
                n = _node(release, "InferenceBoundary", "boundary", f"{s}:product_constraint:{m}", scenario_key=s,
                          boundary_kind="product_constraint", text=f"{reading}. Boundary: {text}", modality=m,
                          property=prop, prohibited_promotions=list(prom), measurement_boundary=mb,
                          spec_pointer=f"{RT.SPEC} §8 {s}")
                nodes.append(n)
                edges += [("HAS_INFERENCE_LIMIT", sid, n[1]["id"]),
                          ("ABOUT_MODALITY", n[1]["id"], M.sci_id(release, "modality", m))]
            ck = f"{prop}"
            if ck not in seen_constructs:
                seen_constructs.add(ck)
                nodes.append(_node(release, "Construct", "construct", ck, construct_key=ck,
                                   construct_kind="observation_level", description=f"observation-level {prop}"))
            edges.append(("HAS_OBSERVABLE_SIGNAL", sid, M.sci_id(release, "construct", ck)))
        # policy proposal: raw text, disabled
        absolute = sorted({m.group(1).lower() for m in ABSOLUTE.finditer(row["escalation_class"])})
        n = _node(release, "PolicyProposal", "policy_proposal", s, scenario_key=s, text=row["escalation_class"],
                  policy_eligible=False, status="disabled", absolute_language=absolute or None,
                  review="NEEDS_RECONCILIATION" if absolute else "IMPORTED_UNREVIEWED")
        nodes.append(n)
        edges += [("HAS_POLICY_PROPOSAL", sid, n[1]["id"]), ("EXTRACTED_FROM", n[1]["id"], cell(s, "escalation_class"))]
        disp[cell(s, "escalation_class")] = "normalized"
        report["policy_proposals_disabled"] += 1
        # references: candidate links, never support
        dois = DOI.findall(row["references"])
        disp[cell(s, "references")] = "normalized" if dois else "retained_raw"
        for d in dois:
            d = d.rstrip(".,").lower()
            st_key = d.replace("/", "_")
            if st_key not in seen_studies:
                seen_studies.add(st_key)
                nodes.append(_node(release, "Study", "study", st_key, identifier=f"doi:{d}",
                                   citation_status="candidate_reference_unverified", review_depth="METADATA"))
            for c in [cell(s, "references")] + claim_ids:
                edges.append(("CANDIDATE_REFERENCE", c, M.sci_id(release, "study", st_key)))
                report["candidate_references"] += 1
        # reconciliation targets: the item's cells, and the objects drafted from them
        drafted: dict[str, list[str]] = {}
        for t, src, dst in edges:
            if t == "EXTRACTED_FROM" and f":cell:scenario_matrix:{s}:" in dst:
                drafted.setdefault(dst.rsplit(":", 1)[1].split("@")[0], []).append(src)
        for k, (_, _, scen, cols) in RT.RECONCILIATION.items():
            if s in scen or (not scen and cols):
                for c in cols:
                    rec_targets[k] += [cell(s, c)] + drafted.get(c, [])
    for k, (summary, ptr, _, _) in RT.RECONCILIATION.items():
        n = _node(release, "ReconciliationItem", "reconciliation", k, review="NEEDS_RECONCILIATION",
                  status="UNRESOLVED", item_key=k, summary=summary, spec_pointer=f"{RT.SPEC} {ptr}")
        nodes.append(n)
        targets = sorted(set(rec_targets[k])) or ([art_id[spec_key]] if spec_key else [])
        edges += [("CONCERNS", n[1]["id"], t) for t in targets]
        report["reconciliation_unresolved"] += 1

    # final cell dispositions (every current cell accounted for)
    cur_cells = [p for lab, p in nodes if lab == "SourceCell" and p["version"] == cv]
    for p in cur_cells:
        d = disp.get(p["id"], "retained_raw")
        p["disposition"] = d
        report["dispositions"][d] = report["dispositions"].get(d, 0) + 1
    report["corrected_cells"] = sorted(k for k, f in flags_of.items() if "corrected_from_earlier_matrix" in f)
    report["cells_with_citation_keys"] = sorted(k for k, f in flags_of.items() if "unresolved_citation_keys" in f)
    report["accounted_cells"] = sum(report["dispositions"].values())
    report["unresolved_citation_keys"] = sorted(set(report["unresolved_citation_keys"]))
    # cell nodes first, then the rest (edges need their endpoints)
    store.write([n for n in nodes if n[0] in ("SourceArtifact", "SourceCell")],
                [e for e in edges if e[0] in ("CELL_OF",) or (e[0] == "SUPERSEDES" and ":cell:" in e[1])])
    store.write([n for n in nodes if n[0] not in ("SourceArtifact", "SourceCell")],
                [e for e in edges if not (e[0] == "CELL_OF" or (e[0] == "SUPERSEDES" and ":cell:" in e[1]))])
    report["counts"] = {lab: sum(1 for x, _ in nodes if x == lab) for lab in M.LABELS}
    return report


def biomni_sources(biomni: Path, spec: Path) -> tuple[list[Source], list[str]]:
    """The owner's Biomni deliverables and the specification (spec §2 roles). Matrices, earliest
    first. Byte-identical copies are aliases. Nothing is downloaded and no participant file is read."""
    b = Path(biomni)
    S = [Source("scenario_matrix_v1", b / "evidence_scenario_matrix.csv", "historical matrix; superseded for "
                "corrected fields", 3, "matrix", "provenance_only", "ABSTRACT"),
         Source("scenario_matrix_final", b / "evidence_scenario_matrix_final.csv", "latest S1-S10 matrix; not "
                "executable policy", 2, "matrix", "candidate_knowledge_after_review", "ABSTRACT"),
         Source("report_boundaries_rev2", b / "report_unspoken_evidence_boundaries (1).md", "Biomni rev.2 narrative; "
                "mostly abstract-level; residual overstatements", 2, "report", "provenance_only", "ABSTRACT"),
         Source("report_boundaries_rev1", b / "report_unspoken_evidence_boundaries.md", "earlier narrative", 3,
                "report", "provenance_only", "ABSTRACT"),
         Source("report_next_generation", b / "report_unspoken_next_generation.md", "next-generation narrative", 3,
                "report", "provenance_only", "ABSTRACT", (b / "report_unspoken_next_generation (1).md",)),
         Source("specification", Path(spec), "integration specification v0.1-draft; product constraints", 1, "spec",
                "product_constraints", "UNKNOWN")]
    for name in ("inventory_datasets.csv", "inventory_hardware.csv", "inventory_prospective.csv",
                 "observability_matrix.csv", "relationship_inventory.csv", "scores_shortlist.csv",
                 "research_experiments.csv", "search_log.md", "reproduce_casas_profile.py"):
        kind = "csv" if name.endswith(".csv") else "log" if name.endswith(".md") else "code"
        S.append(Source(name.rsplit(".", 1)[0], b / name, "historical source; registered by checksum only", 3, kind,
                        "provenance_only", "UNKNOWN"))
    return S, ["scenario_matrix_v1", "scenario_matrix_final"]
