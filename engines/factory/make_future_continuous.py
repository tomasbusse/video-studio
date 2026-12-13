#!/usr/bin/env python3
"""Writes the 12 chapter episodes (6 German-audience, 6 English-audience) of the Future Continuous lesson film.
Each chapter is one course-test episode; the factory builds them and film_join.py joins them per language.
Source: englisch-lehrer.com/lessons/future-continuous (its own example sentences). Page register: du."""
import json, shutil, sys
from pathlib import Path

OUT = Path(sys.argv[1]); TOM_JPG = Path(sys.argv[2])
HER = {"voice": "Aoede"}
TOM = {"voice": "Charon", "presenter": "presenter-tom.jpg", "presenter_mouth": [170, 110, 280, 295],
       "presenter_prompt": ("A friendly English teacher explains something simple to a student. He speaks directly to the camera, "
                            "saying every word of the audio clearly, with clearly visible lip and jaw movement. "
                            "Natural small head movements, lively eyes, occasional nod and smile, relaxed shoulders. "
                            "Static camera, soft daylight.")}
NOTEXT = " No text, no subtitles, no logos. Audio: soft room ambience, no clear speech, no music."
PIKA = {
 1: "Morning in a bright modern office meeting room. Five colleagues sit around a table with laptops and coffee, one woman points at a chart on a wall screen while the others listen and take notes. A wall clock is visible. Natural window light, medium wide shot, slow gentle push-in." + NOTEXT,
 2: "Early morning inside a modern German high-speed train. A businesswoman in her thirties sits by the window with a closed laptop and a coffee cup, looking out at the passing countryside, relaxed. Soft morning light, medium shot, gentle camera sway." + NOTEXT,
 3: "Split office scene: in the foreground a man presents slides to a small audience in a conference room; through a glass wall behind him another team sits around a table in a lively negotiation, shaking hands and passing papers. Bright daylight, medium wide shot, slow push-in." + NOTEXT,
 4: "A friendly office corridor. A man leans into the doorway of a colleague's office and asks something with a polite smile; the woman at the desk looks up from her laptop, smiles and nods. Warm daylight, medium shot, slow push-in." + NOTEXT,
 5: "A tidy office desk. A desk phone lights up and rings; a woman in her forties reaches over and picks up the receiver with a smile while glancing at a calendar on her monitor. Natural light, close medium shot, shallow depth of field." + NOTEXT,
 6: "A sunny sandy beach by a calm blue sea. A man in his forties lies on a sun lounger under a parasol with sunglasses and a cold drink, completely relaxed; gentle waves in the background. Bright holiday light, medium shot, slow push-in." + NOTEXT,
}

def b(text, style="item", color=None, at=0.1, strike=None):
    d = {"text": text, "style": style, "at": at}
    if color: d["color"] = color
    if strike: d["strike_at"] = strike
    return d

def line(i, say, *board): return {"id": i, "say": say, "board": list(board)}

J_DE1 = {"clip": "methode-de-03-keine-abstrakte-grammatik", "in": 0.25, "out": 9.6, "label": "James, Trainer bei Simmonds",
         "board": [b("Keine abstrakte", "big", at=0.6), b("Grammatik!", "big", "y", at=1.6), b("Sprache für deinen Alltag", "item", "b", at=6.5)]}
J_EN1 = {"clip": "notfluent-en-01-intro-james-20-years", "in": 0.35, "out": 6.8, "label": "James, trainer at Simmonds",
         "board": [b("James Simmonds", "big", at=0.9), b("English teacher", "item", "y", at=2.6), b("20+ years of experience", "item", at=4.9)]}
def j_muscle(de): return {"clip": "notfluent-en-03-brain-is-a-muscle", "in": 0.0, "out": 7.1,
         "label": "James, Trainer bei Simmonds" if de else "James, trainer at Simmonds",
         "board": [b("Das Gehirn ist kein Schwamm –" if de else "The brain is not a sponge –", "small", at=2.2),
                   b("ein Muskel!" if de else "a muscle!", "big", "y", at=4.4), b("Also: üben!" if de else "So: practise!", "item", "b", at=6.0)]}

DE = {
 1: dict(HER, title="Future Continuous: Was läuft dann gerade?", caption="morgen, 10 Uhr",
    intro=[line("i1", "Hallo! Morgen um zehn: Was passiert dann gerade?", b("Morgen um zehn: Was läuft dann?", "small", at=0.2)),
           line("i2", "Du sagst: I'll be sitting in a meeting.", b("I'll be sitting", "big", "y", at=0.3), b("in a meeting.", "item", "y", at=0.62)),
           line("i3", "Das ist das Future Continuous.", b("→ Future Continuous", "item", "b", at=0.25))],
    lines=[line("m1", "This time tomorrow, I'll be sitting in the budget meeting.", b("This time tomorrow,", "small", at=0.02), b("I'll be sitting", "item", "y", at=0.35), b("in the budget meeting.", "item", "y", at=0.6)),
           line("m2", "Die Handlung läuft dann schon.", b("→ läuft dann schon", "item", "b", at=0.2))],
    james=J_DE1,
    outro=[line("o1", "Jetzt du: Was machst du morgen um zehn?", b("Jetzt du:", "small", at=0.0), b("At ten, I'll be …", "big", "y", at=0.4)),
           line("o2", "Sag es laut!", b("Sag es laut!", "item", "b", at=0.0))]),
 2: dict(TOM, title="Die Form: will be + -ing", caption="morgen, 8 Uhr",
    intro=[line("i1", "Hi! Die Form ist ganz einfach.", b("Die Form:", "small", at=0.3)),
           line("i2", "Will be und dann die ing-Form.", b("will be + -ing", "big", "y", at=0.05)),
           line("i3", "Zum Beispiel: I'll be working.", b("I'll be working.", "item", "y", at=0.45))],
    lines=[line("m1", "At eight tomorrow, she'll be travelling to Berlin.", b("At eight tomorrow,", "small", at=0.02), b("she'll be travelling", "item", "y", at=0.4), b("to Berlin.", "item", "y", at=0.75)),
           line("m2", "Die Verneinung: She won't be working.", b("Verneinung:", "small", at=0.0), b("She won't be working.", "item", "b", at=0.42))],
    outro=[line("o1", "Jetzt du: Heute Abend um acht. Was machst du dann gerade?", b("Jetzt du: heute Abend um acht", "small", at=0.0), b("At eight, I'll be …", "big", "y", at=0.5)),
           line("o2", "Sag es laut!", b("Sag es laut!", "item", "b", at=0.0))]),
 3: dict(HER, title="Zwei Dinge gleichzeitig: while", caption="nächste Woche",
    intro=[line("i1", "Zwei Dinge passieren gleichzeitig in der Zukunft?", b("Zwei Dinge gleichzeitig?", "small", at=0.1)),
           line("i2", "Dann hilft dir: while.", b("while", "big", "y", at=0.55)),
           line("i3", "Nach while steht die Gegenwart.", b("while + Gegenwart", "item", "b", at=0.1))],
    lines=[line("m1", "While I'm presenting, the Munich team will be negotiating.", b("While I'm presenting,", "item", "y", at=0.02), b("the Munich team", "item", at=0.42), b("will be negotiating.", "item", "y", at=0.62)),
           line("m2", "Beides läuft parallel.", b("→ parallel", "item", "b", at=0.15))],
    outro=[line("o1", "Jetzt du: While I'm cooking, my friend will be …", b("Jetzt du:", "small", at=0.0), b("While I'm cooking, …", "big", "y", at=0.25)),
           line("o2", "Sag den Satz zu Ende!", b("Sag den Satz zu Ende!", "item", "b", at=0.0))]),
 4: dict(TOM, title="Höflich nach Plänen fragen", caption="im Büro",
    intro=[line("i1", "Du willst höflich nach Plänen fragen?", b("Höflich nach Plänen fragen:", "small", at=0.2)),
           line("i2", "Sag: Will you be joining us?", b("Will you be joining us?", "item", "y", at=0.3)),
           line("i3", "Das klingt zurückhaltend und freundlich.", b("→ klingt freundlich", "item", "b", at=0.2))],
    lines=[line("m1", "Will you join us? Das klingt wie eine Bitte.", b("Will you join us?", "item", at=0.0), b("→ eher eine Bitte", "small", at=0.5)),
           line("m2", "Will you be joining us? Das fragt nur nach dem Plan.", b("Will you be joining us?", "item", "y", at=0.0), b("→ fragt nach dem Plan", "small", at=0.55))],
    outro=[line("o1", "Jetzt du: Frag höflich: Benutzt du morgen das Auto?", b("Benutzt du morgen das Auto?", "small", at=0.3), b("Will you be …?", "big", "y", at=0.6)),
           line("o2", "Sag es laut!", b("Sag es laut!", "item", "b", at=0.0))]),
 5: dict(HER, title="will oder will be + -ing?", caption="typischer Fehler",
    intro=[line("i1", "Achtung, zwei Formen!"),
           line("i2", "I'll answer the phone. Das entscheidest du jetzt.", b("I'll answer the phone.", "item", at=0.0), b("→ Entscheidung jetzt", "small", at=0.55)),
           line("i3", "At ten, I'll be presenting. Das läuft dann gerade.", b("At ten, I'll be presenting.", "item", "y", at=0.0), b("→ läuft dann gerade", "small", at=0.6))],
    lines=[line("m1", "Typischer Fehler: Tomorrow I with a client will be talking.", b("Typischer Fehler:", "small", at=0.0), b("I with a client", "item", at=0.4, strike=1.1), b("will be talking.", "item", at=0.68, strike=1.2)),
           line("m2", "Richtig: I'll be talking with a client.", b("Richtig:", "small", at=0.0), b("I'll be talking", "item", "y", at=0.3), b("with a client.", "item", "y", at=0.62))],
    outro=[line("o1", "Jetzt du: Morgen um neun telefonierst du gerade mit einem Kunden.", b("Morgen um neun: Kundentelefonat", "small", at=0.2), b("I'll be talking …", "big", "y", at=0.6)),
           line("o2", "Sag den ganzen Satz!", b("Sag den ganzen Satz!", "item", "b", at=0.0))]),
 6: dict(TOM, title="Zusammenfassung und Übung", caption="nächste Woche",
    intro=[line("i1", "Kurz zusammengefasst.", b("Kurz zusammengefasst:", "small", at=0.1)),
           line("i2", "Will be und die ing-Form: für das, was dann gerade läuft.", b("will be + -ing", "big", "y", at=0.0), b("→ läuft dann gerade", "item", at=0.55)),
           line("i3", "Und für höfliche Fragen nach Plänen.", b("→ höfliche Planfragen", "item", at=0.25))],
    lines=[line("m1", "This time next week, I'll be lying on the beach.", b("This time next week,", "small", at=0.02), b("I'll be lying", "item", "y", at=0.42), b("on the beach.", "item", "y", at=0.7)),
           line("m2", "Und meine Kollegen? They'll be working.", b("They'll be working.", "item", "b", at=0.5))],
    james=j_muscle(True),
    outro=[line("o1", "Jetzt du: Was machst du nächste Woche um diese Zeit?", b("Nächste Woche um diese Zeit …", "small", at=0.2), b("I'll be …", "big", "y", at=0.6)),
           line("o2", "Mehr Übungen findest du auf Simmonds online.", b("Mehr: simmonds.online", "item", "b", at=0.3))]),
}
EN = {
 1: dict(HER, title="Future continuous: what will be happening then?", caption="tomorrow, 10 o'clock",
    intro=[line("i1", "Hello! Ten o'clock tomorrow: what will be happening then?", b("Ten o'clock tomorrow:", "small", at=0.2), b("what will be happening?", "small", at=0.55)),
           line("i2", "You say: I'll be sitting in a meeting.", b("I'll be sitting", "big", "y", at=0.3), b("in a meeting.", "item", "y", at=0.62)),
           line("i3", "That's the future continuous.", b("→ future continuous", "item", "b", at=0.3))],
    lines=[line("m1", "This time tomorrow, I'll be sitting in the budget meeting.", b("This time tomorrow,", "small", at=0.02), b("I'll be sitting", "item", "y", at=0.35), b("in the budget meeting.", "item", "y", at=0.6)),
           line("m2", "The action is already in progress.", b("→ already in progress", "item", "b", at=0.3))],
    james=J_EN1,
    outro=[line("o1", "Your turn: what will you be doing at ten tomorrow?", b("Your turn:", "small", at=0.0), b("At ten, I'll be …", "big", "y", at=0.45)),
           line("o2", "Say it out loud!", b("Say it out loud!", "item", "b", at=0.0))]),
 2: dict(TOM, title="The form: will be + -ing", caption="tomorrow, 8 o'clock",
    intro=[line("i1", "Hi! The form is simple.", b("The form:", "small", at=0.3)),
           line("i2", "Will be, plus the verb ending in ing.", b("will be + -ing", "big", "y", at=0.05)),
           line("i3", "For example: I'll be working.", b("I'll be working.", "item", "y", at=0.45))],
    lines=[line("m1", "At eight tomorrow, she'll be travelling to Berlin.", b("At eight tomorrow,", "small", at=0.02), b("she'll be travelling", "item", "y", at=0.4), b("to Berlin.", "item", "y", at=0.75)),
           line("m2", "The negative: She won't be working.", b("Negative:", "small", at=0.0), b("She won't be working.", "item", "b", at=0.4))],
    outro=[line("o1", "Your turn: eight o'clock tonight. What will you be doing?", b("Your turn: eight tonight", "small", at=0.0), b("At eight, I'll be …", "big", "y", at=0.5)),
           line("o2", "Say it out loud!", b("Say it out loud!", "item", "b", at=0.0))]),
 3: dict(HER, title="Two things at once: while", caption="next week",
    intro=[line("i1", "Two things happening at the same time in the future?", b("Two things at the same time?", "small", at=0.1)),
           line("i2", "Then use: while.", b("while", "big", "y", at=0.55)),
           line("i3", "After while, use the present.", b("while + present", "item", "b", at=0.1))],
    lines=[line("m1", "While I'm presenting, the Munich team will be negotiating.", b("While I'm presenting,", "item", "y", at=0.02), b("the Munich team", "item", at=0.42), b("will be negotiating.", "item", "y", at=0.62)),
           line("m2", "Both actions run in parallel.", b("→ in parallel", "item", "b", at=0.3))],
    outro=[line("o1", "Your turn: While I'm cooking, my friend will be …", b("Your turn:", "small", at=0.0), b("While I'm cooking, …", "big", "y", at=0.25)),
           line("o2", "Finish the sentence!", b("Finish the sentence!", "item", "b", at=0.0))]),
 4: dict(TOM, title="Asking politely about plans", caption="at the office",
    intro=[line("i1", "Want to ask politely about someone's plans?", b("Asking politely about plans:", "small", at=0.2)),
           line("i2", "Say: Will you be joining us?", b("Will you be joining us?", "item", "y", at=0.3)),
           line("i3", "It sounds gentle and friendly.", b("→ gentle and friendly", "item", "b", at=0.2))],
    lines=[line("m1", "Will you join us? That sounds like a request.", b("Will you join us?", "item", at=0.0), b("→ more like a request", "small", at=0.5)),
           line("m2", "Will you be joining us? That only asks about the plan.", b("Will you be joining us?", "item", "y", at=0.0), b("→ asks about the plan", "small", at=0.55))],
    outro=[line("o1", "Your turn: ask politely. Is your colleague using the car tomorrow?", b("The car, tomorrow: ask politely", "small", at=0.3), b("Will you be …?", "big", "y", at=0.6)),
           line("o2", "Say it out loud!", b("Say it out loud!", "item", "b", at=0.0))]),
 5: dict(HER, title="will or will be + -ing?", caption="a typical mistake",
    intro=[line("i1", "Careful: two forms!"),
           line("i2", "I'll answer the phone. You decide that now.", b("I'll answer the phone.", "item", at=0.0), b("→ a decision now", "small", at=0.55)),
           line("i3", "At ten, I'll be presenting. That is in progress then.", b("At ten, I'll be presenting.", "item", "y", at=0.0), b("→ in progress then", "small", at=0.6))],
    lines=[line("m1", "A typical mistake: Tomorrow I with a client will be talking.", b("Typical mistake:", "small", at=0.0), b("I with a client", "item", at=0.4, strike=1.1), b("will be talking.", "item", at=0.68, strike=1.2)),
           line("m2", "Correct: I'll be talking with a client.", b("Correct:", "small", at=0.0), b("I'll be talking", "item", "y", at=0.3), b("with a client.", "item", "y", at=0.62))],
    outro=[line("o1", "Your turn: nine o'clock tomorrow, you're on a call with a client.", b("Nine tomorrow: a client call", "small", at=0.2), b("I'll be talking …", "big", "y", at=0.6)),
           line("o2", "Say the whole sentence!", b("Say the whole sentence!", "item", "b", at=0.0))]),
 6: dict(TOM, title="Summary and practice", caption="next week",
    intro=[line("i1", "A quick summary.", b("A quick summary:", "small", at=0.1)),
           line("i2", "Will be plus the ing form: for what is in progress at a future time.", b("will be + -ing", "big", "y", at=0.0), b("→ in progress then", "item", at=0.55)),
           line("i3", "And for polite questions about plans.", b("→ polite plan questions", "item", at=0.25))],
    lines=[line("m1", "This time next week, I'll be lying on the beach.", b("This time next week,", "small", at=0.02), b("I'll be lying", "item", "y", at=0.42), b("on the beach.", "item", "y", at=0.7)),
           line("m2", "And my colleagues? They'll be working.", b("They'll be working.", "item", "b", at=0.5))],
    james=j_muscle(False),
    outro=[line("o1", "Your turn: what will you be doing this time next week?", b("This time next week …", "small", at=0.2), b("I'll be …", "big", "y", at=0.6)),
           line("o2", "Find more practice on Simmonds online.", b("More: simmonds.online", "item", "b", at=0.3))]),
}

for lang, film in (("de", DE), ("en", EN)):
    for n, ch in film.items():
        d = OUT / lang / f"ch{n}"; d.mkdir(parents=True, exist_ok=True)
        ep = {"slug": f"fc-{lang}-{n}", "title": ch["title"], "voice": ch["voice"], "presenter_px": 480,
              "end_pad": 0}   # chapters are joined: no empty presenter box at the chapter change
        if lang == "en": ep["tts_language"] = "en-GB"
        for k in ("presenter", "presenter_mouth", "presenter_prompt"):
            if k in ch: ep[k] = ch[k]
        ep["intro"] = ch["intro"]
        ep["scene"] = {"pika_prompt": PIKA[n], "caption": ch["caption"], "lines": ch["lines"]}
        if "james" in ch: ep["james"] = ch["james"]
        ep["outro"] = ch["outro"]
        (d / "episode.json").write_text(json.dumps(ep, ensure_ascii=False, indent=1))
        if "presenter" in ch: shutil.copy(TOM_JPG, d / "presenter-tom.jpg")
print("wrote", sum(1 for _ in OUT.glob("*/ch*/episode.json")), "episodes to", OUT)
