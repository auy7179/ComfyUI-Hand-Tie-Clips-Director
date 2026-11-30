"""Director subject definition guard, independent implementation.
Native supplies actual per-hop media maps. Never load media, alter schedules,
rewrite authored full prompts, or infer a person from an outfit."""
import re


def enabled(pin_mech, hop_script, swap, master_audio, refs, hand_tie=False):
    return (str(pin_mech) == "motion_context" and str(hop_script) == "next"
            and not swap and not str(master_audio or "").strip()
            and bool(refs) and not hand_tie)


def _labels(row, pictures, videos):
    tag = row["tag"]
    p = pictures.get(tag)
    v = videos.get(tag)
    pp = p if isinstance(p, (tuple, list)) else ([] if p is None else [p])
    vv = v if isinstance(v, (tuple, list)) else ([] if v is None else [v])
    return [f"<Picture {n}>" for n in pp] + [f"<Video {n}>" for n in vv]


def build_start(active, subjects, pictures, videos, retention):
    """Return the program-owned prefix and its identity lines, using actual
    ordinals (including selected bundle members). Retention remains Native."""
    by_subject = {}
    ret = []
    for row in active:
        labels = _labels(row, pictures, videos)
        if not labels:
            continue
        cites = ", ".join(labels)
        s = row.get("subject")
        if s is not None and row.get("retention") == "fully_preserved":
            by_subject.setdefault(s, []).extend(labels)
        detail = retention[row["retention"]]
        desc = f" ({row['desc']})" if row.get("desc") else ""
        ret.append((row, cites, desc, detail))
    lines = []
    for s in sorted(by_subject):
        info = (subjects or {}).get(s) or {}
        pics = ", ".join(dict.fromkeys(by_subject[s]))
        name = info.get("name")
        who = f"{name}, the person in {pics}" if name else f"the person in {pics}"
        lines.append(f"<Subject {s}> is {who}.")
        for extra in (info.get("locked"), info.get("context")):
            if extra:
                lines.append(f"<Subject {s}>: {extra}")
    if len(by_subject) > 1:
        names = ", ".join(f"<Subject {s}>" for s in sorted(by_subject))
        lines.append(f"{names} are separate people. Each one keeps the face from its own pictures throughout.")
    parts = []
    if lines:
        parts.append("subject_definitions:\n" + "\n".join(lines))
    if ret:
        retention_lines = []
        for row, cites, desc, detail in ret:
            subject = row.get('subject')
            wearer = (f" For <Subject {subject}>." if subject in by_subject
                      and row.get('retention') == 'partially_copy' else '')
            retention_lines.append(f"{cites}{desc}: {detail}.{wearer}")
        parts.append("retention_analysis:\n" + "\n".join(retention_lines))
    return "\n\n".join(parts), tuple(lines), frozenset(by_subject)


def subject_tag_map(subject_map, active, pictures, videos):
    """An attached non-identity plate is a media reference, not an actor.
    Leave inactive legacy/continuation aliases untouched (Native owns continuity)."""
    result = dict(subject_map)
    for row in active:
        if row.get("retention") != "fully_preserved" and _labels(row, pictures, videos):
            result.pop(row["tag"], None)
    return result


def audit_generated(block, lines, defined, row_voices, counts, start):
    """Diagnostics for the already-assembled Native block, before prefix/suffix.
    Only missing program-owned lines are an integrity error. Literal citations
    in creative or authored text are diagnostic, not rewritten. Audio is checked
    against Native standalone row voices, never inferred from soundtracks."""
    if lines and (not block.startswith('subject_definitions:\n')
                  or any(line not in block for line in lines)):
        raise RuntimeError('Director Subject Guardian: program-owned definitions changed during assembly')
    warnings = []
    # Quoted dialogue is not a source of reference citations.
    body = re.sub(r"<d(?:\s[^>]*)?>.*?</d>", "", block, flags=re.I | re.S)
    for kind, n in re.findall(r"<(Picture|Video|Audio)\s+(\d+)>", body):
        if not 1 <= int(n) <= counts.get(kind, 0):
            warnings.append(f"<{kind} {n}> outside Native media count")
    if start:
        for subject in sorted({int(s) for s in re.findall(r"<Subject (\d+)>", body)} - set(defined)):
            warnings.append(f"Subject {subject} has no active identity plate; review acting/voice/wardrobe")
        for audio, subject in row_voices:
            if subject not in defined:
                continue
            pat = rf"<Audio {audio}> is the voice-timbre reference for <Subject {subject}>(?: \(S\d+\))?\."
            if not re.search(pat, body):
                warnings.append(f"Audio {audio} has no canonical timbre binding to Subject {subject}")
    return list(dict.fromkeys(warnings))
