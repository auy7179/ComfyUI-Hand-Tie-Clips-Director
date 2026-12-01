"""Independent NEXT writer boundary. No native execution, no external dependencies."""
import copy
import math
import re


class ContractError(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise ContractError(message)


class Tags:
    def __init__(self, mapping):
        self.exact = {r['tag']: r for r in mapping}
        self.folded = {}
        for tag in self.exact:
            self.folded.setdefault(tag.casefold(), []).append(tag)

    def resolve(self, value, where, identity=False):
        need(isinstance(value, str), f'{where}: expected a tag string')
        s = value.strip()
        if s.startswith('@'):
            s = s[1:]
        if s in self.exact:
            tag = s
        else:
            matches = self.folded.get(s.casefold(), [])
            need(len(matches) == 1, f'{where}: unknown or ambiguous tag {value[:80]!r}')
            tag = matches[0]
        need(not identity or self.exact[tag]['role'] == 'identity', f'{where}: @{tag} is not an identity')
        return tag

    def prose(self, value, where):
        if not isinstance(value, str):
            return value
        return re.sub(r'@([A-Za-z0-9_-]+)', lambda m: '@' + self.resolve(m[1], where), value)


# Explicit silence is different from not supplying a script. No forced speech
# when the brief requests silence, nor invented speakers outside active identities.
SILENT = re.compile(r'ไม่มีบทพูด(?!\s*(?:ที่กำหนด|ให้|มาก่อน|ในบรีฟ))|ไม่(?:ต้อง)?พูด(?!\s*(?:เยอะ|มาก|ยาว))|ไม่ใช้บทพูด|ฉากเงียบ|\b(?:no (?:dialogue|speech|talking|spoken words)|wordless|nobody speaks|silent scene)\b', re.I)
QUOTE = re.compile(r'"([^"\n]+)"|“([^”\n]+)”')
SPEECH_VERB = re.compile(r'พูด|ถาม|ตอบ|บทพูด|กล่าว|บอก|\b(?:says?|asks?|answers?|replies|dialogue)\b', re.I)


def dialogue_policy(brief, seconds, talk, mapping):
    need(type(talk) in (int, float) and math.isfinite(talk) and 0 <= talk <= 100, 'TALK must be 0–100')
    resolver = Tags(mapping)
    identities = [r['tag'] for r in mapping if r['role'] == 'identity']
    locks = []
    if SPEECH_VERB.search(brief):
        for m in QUOTE.finditer(brief):
            words = m[1] or m[2]
            if not re.search(r'[\u0e01-\u0e5b]', words):
                continue
            # Only bind an explicit @identity in the local text before the quote.
            # A bare name is never guessed, and prior quotes cannot leak speaker.
            start = max(brief.rfind('\n', 0, m.start()), brief.rfind('"', 0, m.start()), brief.rfind('”', 0, m.start())) + 1
            lead = brief[start:m.start()]
            who = None
            found = re.findall(r'@([A-Za-z0-9_-]+)', lead)
            if len(found) == 1 and SPEECH_VERB.search(lead):
                who = resolver.resolve(found[0], 'Quoted speaker', identity=True)
            locks.append({'speaker': who, 'text': words})
    silent = bool(SILENT.search(brief)) or talk == 0
    need(not (silent and locks), 'TALK/explicit silence conflicts with quoted Thai dialogue; resolve the brief or TALK')
    need(not (locks and not identities), 'Quoted dialogue requires an active identity')
    # A density heuristic, not percent of screen time. Whole story before hops.
    target = 0 if silent or not identities else min(8, max(1, int(seconds * talk / 200 + 0.5)))
    if locks:
        target = max(target, len(locks))
    return {'language':'Thai','talk':talk,'mode':'silent' if silent else 'auto' if not locks else 'preserve_and_expand','allowed_speakers':identities,'target_turns':target,'locked_dialogue':locks}


def normalize_scene(scene, mapping):
    need(isinstance(scene, dict), 'Writer response must be a JSON object')
    out = copy.deepcopy(scene)
    tags = Tags(mapping)
    choices = out.get('member_choices', {})
    need(isinstance(choices, dict), 'member_choices must be an object: {"jay":[0,3]}')
    clean = {}
    for key, value in choices.items():
        tag = tags.resolve(key, 'member_choices key')
        need(tag not in clean, f'member_choices: duplicate canonical tag @{tag}')
        clean[tag] = value
    out['member_choices'] = clean
    beats = out.get('beats')
    need(isinstance(beats, list), 'beats must be an array')
    for n, beat in enumerate(beats, 1):
        need(isinstance(beat, dict), f'Beat {n}: expected object')
        for field in ('action','camera','sound'):
            if field in beat:
                beat[field] = tags.prose(beat[field], f'Beat {n} {field}')
        refs = beat.get('refs')
        need(isinstance(refs, list), f'Beat {n}: refs must be an array')
        beat['refs'] = list(dict.fromkeys(tags.resolve(x, f'Beat {n} refs') for x in refs))
        dialogue = beat.get('dialogue', [])
        need(isinstance(dialogue, list), f'Beat {n}: dialogue must be an array')
        for j, line in enumerate(dialogue, 1):
            need(isinstance(line, dict), f'Beat {n} dialogue {j}: expected object')
            line['speaker'] = tags.resolve(line.get('speaker'), f'Beat {n} dialogue {j} speaker', identity=True)
    for field in ('title','synopsis','emotional_arc'):
        if field in out:
            out[field] = tags.prose(out[field], field)
    return out


def check_speech(scene, policy):
    spoken = [d for b in scene['beats'] for d in b.get('dialogue', [])]
    if policy['mode'] == 'silent' or not policy['allowed_speakers']:
        need(not spoken, 'Brief requests silence: zero dialogue turns required')
    elif policy['target_turns']:
        need(bool(spoken), 'Speech policy: TALK is enabled; invent natural Thai dialogue even without quoted lines')
    # Consume each lock once; speaker ownership is checked when explicitly pinned.
    pool = list(spoken)
    for lock in policy['locked_dialogue']:
        match = next((i for i,d in enumerate(pool) if d.get('text') == lock['text'] and (lock['speaker'] is None or d.get('speaker') == lock['speaker'])), None)
        need(match is not None, 'Speech policy: missing/changed locked words or wrong speaker: ' + lock['text'][:65])
        pool.pop(match)


def repairable_error(exc):
    # Only the output-validation stage is retried. Transport/input errors never
    # cause a duplicate generation, and unknown identities are never guessed.
    return str(exc)[:500]
