"""Offline localization and data-integrity checks.

Run from anywhere with Python 3: python3 /path/to/tests/localization.py
The Git checkout must contain the original Simplified Chinese baseline.
"""
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASELINE = "b2959c0"
LANGUAGES = ("Tc", "En", "Jp", "Kr", "Other")
LOCALE_TABLES = {
    "BattleInfo.json", "Conversation.json", "DisplayVariant.json",
    "GameEvent.json", "HeroModInfo.json", "InteractOption.json",
}
PLACEHOLDERS = re.compile(r"FORMULAVAL|FORMULANAME|\{\d+\}|%[ds]")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def check_translations(source, localized, context):
    tokens = sorted(PLACEHOLDERS.findall(source))
    for language, text in zip(LANGUAGES, localized):
        check(isinstance(text, str) and text.strip(), f"{context}: empty {language}")
        check(sorted(PLACEHOLDERS.findall(text)) == tokens,
              f"{context}: {language} changed a placeholder")
        if language in ("En", "Jp", "Kr"):
            check(text != source, f"{context}: {language} retained the source")
    check(localized[-1] == localized[1], f"{context}: Other must use English")


def check_table(name, baseline, current):
    check(len(baseline) == len(current), f"{name}: row count changed")
    messages = choices = 0
    for number, (before, after) in enumerate(zip(baseline, current), 1):
        context = f"{name}, record {number}"
        check(before.keys() == after.keys(), f"{context}: field set changed")
        permitted = set()
        for key in before:
            if key.endswith("En") and before.get(key[:-2]):
                root = key[:-2]
                fields = [root + language for language in LANGUAGES]
                check_translations(before[root], [after[field] for field in fields],
                                   f"{context}/{root}")
                permitted.update(fields)
                messages += 1

        if name == "Conversation.json" and before["option"]:
            source_choices = before["option"].split("#")
            translated_choices = after["option"].split("#")
            check(len(source_choices) == len(translated_choices),
                  f"{context}: option count changed")
            for source, localized in zip(source_choices, translated_choices):
                a, b = source.split("&"), localized.split("&")
                check(len(a) == len(b) == 9, f"{context}: invalid option field count")
                check(a[:4] == b[:4], f"{context}: choice changed its condition, label or events")
                check_translations(a[1], b[4:], f"{context}/option {a[1]}")
                choices += 1
            permitted.add("option")

        for key in before.keys() - permitted:
            check(before[key] == after[key], f"{context}: {key} changed")
    return messages, choices


def main():
    tracked = subprocess.check_output(
        ["git", "ls-tree", "--name-only", BASELINE], cwd=ROOT, text=True
    ).splitlines()
    messages = choices = 0
    for name in sorted(path for path in tracked if path.endswith(".json")):
        raw = subprocess.check_output(["git", "show", f"{BASELINE}:{name}"], cwd=ROOT)
        baseline = json.loads(raw)
        current = json.loads((ROOT / name).read_bytes())
        if name in LOCALE_TABLES:
            text_count, choice_count = check_table(name, baseline, current)
            messages += text_count
            choices += choice_count
        else:
            check(current == baseline, f"{name}: configuration changed")
    check(messages > 0 and choices > 0, "no localization was checked")
    print(f"{messages} text fields and {choices} choices validated in {len(LANGUAGES)} locales.")
    print("All Simplified Chinese fields, game conditions, formulas, and event references match the baseline.")


if __name__ == "__main__":
    main()
