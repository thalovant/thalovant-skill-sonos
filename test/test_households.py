"""Many households on one hub: requests cross in time and no answer reaches the wrong home.

A hub is shared. Two homes both have a "Cuisine", their devices can carry the same session id
(a client that never set one is "default"), and their requests and answers interleave. The link
the skill asks through (SkillKit's `ConnectorLink`) keeps one wait per request id and nothing
else, so each home hears its own answer. It lets four requests wait at once: more homes than
that are asked here four at a time, and `test_connector.py` has the fifth that is told to try
again.
"""
from __future__ import annotations

import random
import threading
import time

import pytest
from house import STAMP, answer, hub_error, said

WHAT = "sonos.what.is.playing.intent"


def device_of(sent) -> str:
    """The device a message is about, from the router's stamp."""
    return sent.context["thalovant_home"]["device"]


def heard_by(house) -> dict[str, list[str]]:
    """What each device was told."""
    told: dict[str, list[str]] = {}
    for speech in house.speech():
        told.setdefault(device_of(speech), []).append(speech.data["utterance"])
    return told


def ask_in_thread(house, intent: str, sentence) -> threading.Thread:
    """Run one handler as the hub does: on its own thread, blocked until its answer."""
    worker = threading.Thread(target=house.hear, args=(intent, sentence), daemon=True)
    worker.start()
    return worker


def test_two_homes_with_the_same_room_and_session_get_their_own_answers(house) -> None:
    house.router.mode = "hold"
    zoe = said("qu'est-ce qui joue dans la cuisine", lang="fr-FR", device="101", session="default")
    noe = said("qu'est-ce qui joue dans la cuisine", lang="fr-FR", device="202", session="default")
    first = ask_in_thread(house, WHAT, zoe)
    house.router.wait_for(1)
    second = ask_in_thread(house, WHAT, noe)
    requests = {device_of(request): request for request in house.router.wait_for(2)}

    # Same words, same room name, same session id: only the request id and the stamp differ.
    assert requests["101"].data["args"] == requests["202"].data["args"] == {"target": {"name": "cuisine"}}
    assert requests["101"].context[STAMP]["session_id"] == requests["202"].context[STAMP]["session_id"]
    assert requests["101"].data["request_id"] != requests["202"].data["request_id"]
    assert house.skill.home.in_flight() == 2

    # The answers come back in the other order, interleaved with the `routed` notices.
    house.router.routed(requests["202"])
    house.router.routed(requests["101"])
    house.router.respond(requests["202"], answer("music_now_playing_by", "query_answer",
                                                 title="Formidable", artist="Noé Lévêque", player="Cuisine"))
    second.join(3)
    assert heard_by(house) == {"202": ["Formidable de Noé Lévêque, sur Cuisine."]}
    assert house.skill.home.in_flight() == 1  # the first home is still waiting for its own
    house.router.respond(requests["101"], answer("music_now_playing_by", "query_answer",
                                                 title="Racine carrée", artist="Zoé Bérubé", player="Cuisine"))
    first.join(3)

    assert heard_by(house) == {"202": ["Formidable de Noé Lévêque, sur Cuisine."],
                               "101": ["Racine carrée de Zoé Bérubé, sur Cuisine."]}
    assert house.skill.home.in_flight() == 0


def test_an_answer_stamped_for_another_turn_does_not_wake_this_one(house) -> None:
    house.router.mode = "hold"
    worker = ask_in_thread(house, WHAT, said("what is playing in the kitchen", device="101", session="turn-a"))
    request = house.router.wait_for(1)[0]
    house.router.routed(request)
    house.router.respond(request, answer("music_now_playing", "query_answer", title="Someone else's"),
                         session_id="turn-b")
    time.sleep(0.05)
    assert house.spoken() == []
    house.router.respond(request, answer("music_now_playing", "query_answer", title="Formidable"))
    worker.join(3)
    assert house.spoken() == ["Formidable, on kitchen."]


def test_ten_homes_asking_four_at_a_time_each_hear_their_own_music(house) -> None:
    house.router.mode = "hold"
    homes = [str(1000 + n) for n in range(10)]
    rooms = ("kitchen", "cuisine", "séjour")
    asked = [(home, room) for home in homes for room in rooms]
    random.Random(7).shuffle(asked)
    seen = 0
    for start in range(0, len(asked), 4):
        wave = asked[start:start + 4]
        workers = [ask_in_thread(house, WHAT, said(f"what is playing in the {room}", device=home,
                                                   session="default"))
                   for home, room in wave]
        requests = house.router.wait_for(seen + len(wave))[seen:]
        seen += len(wave)
        assert house.skill.home.in_flight() == len(wave)
        # The answers come back in another order than the questions went, half of them before
        # their `routed`.
        random.Random(start).shuffle(requests)
        for request in requests[::2]:
            house.router.routed(request)
        for request in requests:
            home, room = device_of(request), request.data["args"]["target"]["name"]
            house.router.respond(request, answer("music_now_playing", "query_answer",
                                                 title=f"Chanson {home} {room}", player=room))
        for worker in workers:
            worker.join(5)
            assert not worker.is_alive()
        assert house.skill.home.in_flight() == 0
    assert len({request.data["request_id"] for request in house.router.requests}) == 30

    told = heard_by(house)
    assert sorted(told) == homes
    for home in homes:
        assert sorted(told[home]) == sorted(f"Chanson {home} {room}, on {room}." for room in rooms)


def test_one_home_that_never_answers_does_not_hold_another_back(house) -> None:
    link = house.skill.home
    link.routed_wait, link.answer_wait = 0.2, 0.6
    house.router.mode = "hold"
    slow = ask_in_thread(house, WHAT, said("what is playing in the kitchen", device="101", session="default"))
    quick = ask_in_thread(house, WHAT, said("what is playing in the kitchen", device="202", session="default"))
    requests = {device_of(request): request for request in house.router.wait_for(2)}
    for request in requests.values():
        house.router.routed(request)
    started = time.monotonic()
    house.router.respond(requests["202"], answer("music_now_playing", "query_answer", title="Formidable"))
    quick.join(2)
    assert time.monotonic() - started < 0.3
    assert heard_by(house) == {"202": ["Formidable, on kitchen."]}
    slow.join(3)
    assert heard_by(house)["101"] == list(house.lines("link.timeout", "en-US"))
    # The slow home's answer arrives after all: nobody is waiting, nobody hears it.
    house.router.respond(requests["101"], answer("music_now_playing", "query_answer", title="Too late"))
    assert sum(len(lines) for lines in heard_by(house).values()) == 2
    assert link.in_flight() == 0


def test_a_hub_error_for_one_home_is_not_said_to_another(house) -> None:
    house.router.mode = "hold"
    down = ask_in_thread(house, "sonos.pause.music.intent",
                         said("pause the music in the kitchen", device="101", session="default"))
    up = ask_in_thread(house, "sonos.pause.music.intent",
                       said("pause the music in the kitchen", device="202", session="default"))
    requests = {device_of(request): request for request in house.router.wait_for(2)}
    house.router.respond(requests["101"], hub_error("agent_unavailable", delivered=False))
    house.router.routed(requests["202"])
    house.router.respond(requests["202"], answer("music_paused", player="Kitchen"))
    down.join(3)
    up.join(3)
    assert heard_by(house) == {"101": list(house.lines("link.offline", "en-US")), "202": ["Paused."]}


def test_nothing_about_a_home_stays_on_the_skill(house) -> None:
    """After any number of requests the skill holds what it held before the first one.

    What it reads from its own locale files is left out: the lines, the vocabularies and the
    word lists of a language are read once, at the first sentence in that language.
    """
    link = house.skill.home
    before = {name: repr(value) for name, value in vars(house.skill).items()
              if name not in ("_own_lines", "_voc_cache", "_lang_resources", "_resources",
                              "_phrase_files")}
    house.router.default = answer("music_playing_by", title="Racine carrée", artist="Zoé Bérubé",
                                  player="Séjour")
    for device in ("101", "202", "303"):
        house.hear("sonos.album.intent", said("joue l'album Racine carrée de Zoé Bérubé dans le séjour",
                                              lang="fr-FR", device=device, session=f"s-{device}"))
        house.hear("sonos.volume.set.intent", said("règle le volume à 30 dans le séjour", lang="fr-FR",
                                                   device=device, session=f"s-{device}"))
    after = {name: repr(value) for name, value in vars(house.skill).items() if name in before}
    assert after == before
    assert link.in_flight() == 0
    held = repr({name: value for name, value in vars(link).items() if name not in ("bus", "_handlers")})
    held += repr(house.skill._phrase_files)  # the word lists: a language's own, and no home's
    for word in ("Racine", "Zoé", "séjour", "Séjour", "101", "202", "303", "s-101"):
        assert word not in held


@pytest.mark.parametrize("module", ["__init__", "verbs", "lines"])
def test_no_module_keeps_a_table_that_grows(module) -> None:
    """Module-level names are constants: tables written in the source, never filled at run time."""
    import ast
    from pathlib import Path

    import thalovant_skill_sonos

    source = (Path(thalovant_skill_sonos.__file__).parent / f"{module}.py").read_text(encoding="utf-8")
    for node in ast.parse(source).body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                for name in ast.walk(target):
                    if isinstance(name, ast.Name):
                        assert name.id.isupper() or name.id.startswith("__") or name.id == "extract_number", \
                            f"{module}.py: {name.id} is module-level state"
            empty = isinstance(node.value, (ast.Dict, ast.List, ast.Set)) and not (
                getattr(node.value, "keys", None) or getattr(node.value, "elts", None))
            assert not empty, f"{module}.py:{node.lineno}: an empty module-level container"
