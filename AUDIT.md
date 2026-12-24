# Audit

Known issues, what is not proven, and what was measured. Written 2026-12-24 for version 0.1.0, the first release,
from the test runs and measurements named in each section. A fixed issue is deleted from this
file, not struck through.

## Not proven

- **0.1.0 is a final version number, not a proof on a hub.** It is final because production hubs
  install from the stable channel only. What it was proven against is a simulated router and the
  real intent stages; everything in this section is still to be proven.
- **No request has reached a real home.** Every test speaks to a simulated router
  ([`test/house.py`](test/house.py)). The bridge's side of the `sonos` connector, the real
  router's timing, and a real speaker were not part of any run here. The first thing to do with
  this version is [suggestion 1](SUGGESTIONS.md#1-test-against-a-real-hub-bridge-and-speaker).
- **Not run on a hub.** The intent stages are the hub's, in the hub's order and at the hub's
  package versions, started by the tests in a local core
  ([`test/parsing.py`](test/parsing.py), `HUB`, `PROTOTYPE_CONFIG`, `ENCODER`). The speech
  recognizer in front of them, the hub's other skills beyond the four measured below, and the
  persona stages were not.
- **The 14 other locales are checked for form, not for meaning.** Their sentences load, each reads
  back as its own intent with its slots
  (`test_every_sentence_of_a_locale_reads_back_as_its_own_intent_with_its_slots` in
  [`test/test_lines.py`](test/test_lines.py)), and their dialogs hold the right placeholders
  (`thalovant-skillkit check`). Nobody who speaks those languages read them, and their sentences
  were not sent through the intent stages.
- **Speech recognition of names.** Every case is typed. What a recognizer makes of « Bureau de
  Zoé » is not measured.

## Known issues

1. **A sentence the words do not settle sends a wrong request first.** "Play the song Stand by Me
   in the kitchen" asks for "Stand" by "Me", then for "Stand by Me"
   (`SonosSkill._answer`, `_ask_again` in
   [`__init__.py`](thalovant_skill_sonos/__init__.py);
   `test_a_sentence_the_words_do_not_settle_is_asked_twice` in
   [`test/test_parsing.py`](test/test_parsing.py)). If a home really has a song "Stand" by an
   artist "Me", it plays.
2. **"The" before a title is dropped where a line allows an article there.** "Play The Daily
   podcast" asks for "Daily" (`HARD` in [`test/parsing.py`](test/parsing.py) holds the case with
   the value the skill sends).
3. **A room named with "in" or "on" inside it is split at the last one**
   ("Room on the Roof"), [`lines.py`](thalovant_skill_sonos/lines.py), `OwnLines.read`.
4. **With Music Assistant online, a room only Music Assistant knows gets "no such speaker"** for a
   sentence about volume, mute, pause, stop, resume, repeat, shuffle or grouping
   (`SonosSkill._ours`; `test_music_assistant_online_leaves_what_names_a_room_and_is_not_its_own`
   in [`test/test_gate.py`](test/test_gate.py)). The hub cannot know which system a room belongs
   to ([suggestion 8](SUGGESTIONS.md#8-let-the-router-say-which-music-system-a-room-belongs-to)).
5. **A sentence another skill hands back arrives in lower case**, so its title is sent as
   "rumours" ([suggestion 2](SUGGESTIONS.md#2-hand-a-sentence-back-in-the-letters-it-was-said-in-in-the-kit)).
   What this skill hands back keeps its letters (`SonosSkill.pass_on`;
   `test_a_sentence_is_handed_back_in_the_letters_it_was_said_in`).
6. **One handler thread waits for one home**, up to 13.5 s
   ([`connector.py`](thalovant_skill_sonos/connector.py), `ConnectorLink.ask`;
   `test_one_home_that_never_answers_does_not_hold_another_back` in
   [`test/test_households.py`](test/test_households.py) shows that a second home is not held
   back, not that threads never run out).
7. **In a home with Sonos and no other link, a few sentences meant for another system are read
   as Sonos sentences**: "what's playing on the TV" asks what plays in a room called "TV";
   "repeat this song" turns repeat on for the whole queue. See
   [the examples below](#sentences-of-the-other-skills).
8. **The 14 other locales have no word lists**: each has 58 files that hold one comment line,
   because the kit's locale check wants the same files in every locale
   (`test_every_intent_file_exists_in_every_locale_and_nothing_else_does` in
   [`test/test_contract.py`](test/test_contract.py)).
9. **46 dialogs are English in the 14 other locales**, and 19 say only that something failed
   ([the list](REFERENCE.md#languages)).
10. **No sentence for the queue, repeat one, or the speech level**
    ([suggestion 4](SUGGESTIONS.md#4-sentences-for-the-queue-repeat-one-and-the-speech-level)).
11. **`intents.yml` can turn red without a change here**: it compares this skill's published
    sentences with the other skills of the fleet, and fails when one of them later publishes the
    same sentence ([`.github/CI.md`](.github/CI.md)).

## Parsing

Measured with [`test/parsing.py`](test/parsing.py) (`python test/parsing.py`), which starts a real
OpenVoiceOS core with the stages of a Thalovant hub and a simulated router, sends each sentence as
a home with Sonos online, and compares the request that reaches the router with the expected one,
value by value and letter for letter. `test/test_parsing.py` runs the same cases in CI.

The stages, in the order a hub asks them: stop (high), converse, Padatious (high confidence only,
0.95), Adapt (high), model2vec prototypes (0.85), the persona (high), prototypes again (0.8), the
skills' fallbacks (low band), the persona (low). The template engine comes before the prototype
stage. Package versions of the run: ovos-core 3.7.5a1, ovos-padatious 2.3.2a1,
ovos-m2v-pipeline 0.38.0a1, ovos-workshop 9.10.1a1, Python 3.14.

The cases:

- **generated**: every sentence the published English and French intent lines stand for (each
  alternative, each optional part), with a concrete room, title, artist, service and level in the
  slots: 1,207 English, 1,259 French. The values hold capitals, accents, apostrophes, figures and
  signs ("Zoé's Office", "Été 67", "AC/DC", "99% Invisible", a service no list holds).
- **read, not published**: the sentences of `handed_back/`: 25 English, 65 French.
- **hard**: written by hand for what a line cannot show (a title with "by", "de" or "in" in it,
  all capitals, a service after "on"): 30 English, 27 French.

"Before" is the first state of this branch, which took the slots the stage handed over, as the
original skill did. "After" is this version. A request is right when the verb and every argument
are the expected ones.

| Cases | Stages | Tried | Matched | Right intent | Request right, before | Request right, after |
| --- | --- | --- | --- | --- | --- | --- |
| English, generated | hub order | 1,207 | 1,207 | 1,207 | 504 | 1,207 |
| English, generated | Padatious alone | 1,207 | 1,206 | 1,206 | 503 | 1,206 |
| English, generated | prototypes alone | 1,207 | 989 | 989 (before: 980 of 990) | 968 | 989 |
| English, read not published | hub order | 25 | 25 | 25 | not measured | 25 |
| English, read not published | Padatious alone | 25 | 4 | 4 | not measured | 4 |
| English, read not published | prototypes alone | 25 | 18 | 18 | not measured | 18 |
| English, hard | hub order | 30 | 30 | 30 | 7 of 29 | 30 |
| English, hard | prototypes alone | 30 | 13 | 13 | 12 matched of 29 | 13 |
| French, generated | hub order | 1,259 | 1,259 | 1,259 | 463 | 1,259 |
| French, generated | Padatious alone | 1,259 | 1,256 | 1,256 | 463 | 1,256 |
| French, generated | prototypes alone | 1,259 | 835 | 835 (before: 828 of 836) | 830 | 835 |
| French, read not published | hub order | 65 | 65 | 65 | not measured | 65 |
| French, read not published | Padatious alone | 65 | 14 | 14 | not measured | 14 |
| French, read not published | prototypes alone | 65 | 23 | 23 | not measured | 23 |
| French, hard | hub order | 27 | 27 | 27 | 5 of 26 | 27 |
| French, hard | prototypes alone | 27 | 7 | 7 | 7 matched of 26 | 7 |

What the table says:

- **On a hub, every case ends as the right request.** In hub order the template engine took 1,206
  of the 1,207 generated English sentences and 1,256 of the 1,259 French ones; the prototype stage
  took the English one and the fallback the three French ones. Of the sentences read but not
  published, the fallback took 5 English and 28 French, the prototype stage 16 and 23, the
  template engine 4 and 14.
- **The template engine's count moves by a few from one start to the next**, because it is trained
  at each start: alone it matched 1,205 then 1,206 English generated sentences and 1,259 then
  1,256 French ones in two runs of this version, 2 then 4 and 17 then 14 of the sentences read
  but not published. The hub-order result was the same in both runs: every case right. The
  prototype stage's counts did not move. The last run is shown.
- **Before, a request was wrong mostly because of case.** The template engine hands every slot in
  lower case: "rumours", "zoé's office". 1,153 of the 1,207 English requests were right when case
  was ignored, 504 letter for letter.
- **The prototype stage alone misses 218 of 1,207 English sentences and 424 of 1,259 French
  ones**: long titles, and short sentences that are mostly a room. It is not asked alone on a
  hub. What it does match now always ends on the right intent; before, 10 English and 8 French
  sentences it matched came with a neighbouring intent.
- **The generated sentences the template engine alone misses** (1 English, 3 French in the last
  run) name a music service it has no example of ("… from Community Radio Plus …", « … depuis
  Radio Communautaire Plus … »); its score falls under 0.95 and the prototype stage or the
  fallback takes the sentence.

Where a value is changed, and only there: [`slots.py`](thalovant_skill_sonos/slots.py), tested in
[`test/test_slots.py`](test/test_slots.py). Names are compared without regard to case or accents
(`fold_words`), in the code and in the tests alike; no test lower-cases a value to make it pass.

### Rooms no stage was told about

No room is registered with any stage. A hub serves many homes, and the rooms of one home as a
hub-wide list make another home's sentence score lower than no list at all. Sentences with rooms
the stages had never seen, on the hub's versions, prototype thresholds 0.85 and 0.8:

| Sentence | Prototype score | Prototypes alone | Hub order |
| --- | --- | --- | --- |
| next in the Séjour | 0.552 | missed | right, by the fallback or the template engine |
| next on office | 0.501 | missed | right, by the fallback or the template engine |
| Previous on Office | 0.646 | missed | right (`Office`) |
| next song in the Séjour | 0.941 | right | right |
| pause the music in the Séjour | 0.963 | right | right |
| stop the music in Bureau de Zoé | 0.813 | right | right |
| resume the music in the Cuisine | 0.902 | right | right |
| previous song in the Cuisine | 0.893 | right | right |
| play track Formidable by Stromae in Cuisine | 0.851 | right | right |
| play the song Formidable by Stromae in the Cuisine | 0.802 | right | right |
| play the album Racine carrée in the Séjour | 0.818 | right | right |
| play the station FIP in Bureau de Zoé | 0.717 | missed | right |
| turn up the volume in the Séjour | 0.952 | right | right |
| set the volume to 30 in the Cuisine | 0.759 | missed | right |
| mute the Séjour | 0.851 | matched, no room extracted: handed back | right |
| what is playing in the Bureau de Zoé | 0.729 | missed | right |
| group the Séjour with the Cuisine | 0.683 | missed | right |
| turn on night mode in the Séjour | 0.955 | right | right |
| pause Bureau de Zoé | 0.489 | missed | missed: no such line |
| pause the Bureau de Zoé | 0.570 | missed | missed: no such line |
| shuffle on in the Cuisine | 0.649 | missed | missed: no such line |
| suivante dans le Séjour | 0.721 | missed | right |
| chanson suivante dans le Séjour | 0.906 | right | right |
| mets la musique en pause dans le Bureau de Zoé | 0.768 | missed | right |
| arrête la musique dans la Cuisine | 0.857 | right | right |
| reprends la musique dans le Séjour | 0.936 | right | right |
| chanson précédente dans la Cuisine | 0.830 | right | right |
| joue la chanson Formidable de Stromae dans la Cuisine | 0.681 (as "artist") | missed | right |
| joue l'album Racine carrée dans le Séjour | 0.762 | missed | right |
| mets la radio FIP dans le Bureau de Zoé | 0.691 | missed | right |
| monte le son dans le Séjour | 0.933 | right | right |
| mets le volume à 30 dans la Cuisine | 0.688 | missed | right |
| coupe le son dans le Séjour | 0.921 | right | right |
| qu'est-ce qui joue dans le Bureau de Zoé | 0.711 | missed | right |
| groupe le Séjour avec la Cuisine | 0.672 | missed | right |
| active le mode nuit dans le Séjour | 0.944 | right | right |
| active la lecture aléatoire dans la Cuisine | 0.888 | right | right |
| pause dans le Bureau de Zoé | 0.465 (as "TV") | missed | right since the short forms were added, by the fallback |

English: 12 of 21 right with the prototype stage alone, 18 of 21 in hub order. French: 8 of 17
alone, 17 of 17 in hub order with the short forms.

What was done about it, and why:

- **The template engine is asked first.** That is the hub's own order; nothing had to change. It
  reads the room from the line, whatever the room is called.
- **Three short forms are unpublished lines** ("next / previous / pause in {speaker}", and the
  French ones). The template engine's score for "next on office" was 0.933 to 0.942 in one
  training, 0.878 to 0.884 in the next, and above 0.95 in a third: around its threshold. As
  unpublished lines the skill's fallback claims them every time
  (`test_a_room_no_stage_was_ever_told_about_reaches_the_home`).
- **Required words per intent** (`.required`) keep the prototype stage's far guesses away from the
  skill, instead of a room list pulling the right sentences in.
- **Not done: a room list of any kind**, and no line "pause {speaker}" without "in": it would
  also read "pause the video" in a home with Sonos.
- The room is sent as it was said; the home's bridge resolves it.

### The original skill's three failing parsing tests

The original's last CI run on its main branch had three failing end-to-end tests. Each has a test
here that passes; none is skipped or marked as an expected failure.

| Original test | Here | Why it is not the same test |
| --- | --- | --- |
| `test_every_english_template_on_alternate_pipelines[m2v-prototype-…]` | `test_every_english_line_ends_on_its_intent_whichever_stage_takes_it` | The original wanted every line matched by the prototype stage alone. That stage alone still misses 218 of 1,207, by its nature. The test asks what a hub needs: every line right in hub order, and no line given a wrong intent by the prototype stage. |
| `test_service_slot_accepts_runtime_advertised_names` | `test_a_service_the_list_does_not_hold_is_sent_as_it_was_said` | The original expected `community radio plus`; the request now holds "Community Radio Plus", as said. |
| `test_m2v_classifier_hydrates_freeform_entities` | `test_a_sentence_from_the_prototype_stage_reaches_the_home_with_its_slots` | Same sentence kind, checked on the request that reaches the router. |

Three tests of `test/test_parsing.py` skip themselves when the hubs' encoder cannot be downloaded
(a machine without network): the prototype-stage ones. They ran in every run counted below.

The original's `_hydrate_message_entities` ran when a stage handed the handler no slot at all
(the prototype stage): it parsed the sentence again with a second template engine, took that
engine's slots, and called another handler when that engine named another intent. It did nothing
for a sentence the template engine had matched, so the lower case stayed. What survives is its
purpose, not its code: the skill reads every sentence against its own lines (`lines.OwnLines`),
whichever stage matched, with a plain pattern per line and no second engine. That reading gives
the slots as said and corrects the intent; the stage's slots are used only for a sentence that is
none of the skill's lines.

## Beside the other skills of a hub

Measured on one laptop with the five skills in one core: this skill, and the Music Assistant,
Media, Home and Volume skills at the versions a hub runs, on the hub's stages and package
versions. The router is simulated and answers every request with "not found". Each sentence is
sent as a new home in one of two states: **Sonos only** (a Sonos link online, no other link) and
**all online** (Sonos, Music Assistant, a media server and Home Assistant links online). The
measuring tool is not in this repository: it loads the other skills, which this repository does
not depend on. "Before" is this branch before the changes listed under the tables.

### Sentences of this skill

Every English and French case of the [parsing](#parsing) section.

| Home | Who answered | English before | English after | French before | French after |
| --- | --- | --- | --- | --- | --- |
| Sonos only | tried | 1,256 | 1,262 | 1,341 | 1,351 |
| Sonos only | this skill | 1,255 | 1,262 | 1,332 | 1,349 |
| Sonos only | this skill, request right letter for letter | 1,239 | 1,244 | 1,307 | 1,320 |
| Sonos only | the Volume skill | 0 | 0 | 1 | 2 |
| Sonos only | no skill | 1 | 0 | 8 | 0 |
| all online | tried | 1,256 | 1,262 | 1,341 | 1,351 |
| all online | this skill (every request right) | 613 | 966 | 652 | 957 |
| all online | the Music Assistant skill | 258 | 239 | 203 | 187 |
| all online | no skill | 258 | 45 | 408 | 199 |
| all online | the Volume skill | 48 | 0 | 50 | 2 |
| all online | the Home skill | 56 | 6 | 22 | 0 |
| all online | the Media skill | 23 | 6 | 6 | 6 |

The "before" tool stopped listening too early when a sentence went through two hand-backs; the 1
English and 8 French sentences it counts under "no skill" in a Sonos-only home are that, not lost
sentences. The template engine is trained at each start and its scores move a little: between two
"after" runs, three English sentences changed column (Music Assistant 237 and 239, no skill 44 and
45, Media 9 and 6). The last run is shown.

What is left, with examples:

- **Sonos only, 18 English and 29 French requests in lower case.** Another skill's intent matched
  the sentence first (33 English, 50 French: Music Assistant 30 and 44, Media 3 and 4, Volume 0
  and 2) and handed it back in lower case; "play the album Rumours on the Kitchen" arrives as
  `rumours`, `kitchen`. Every other value of these requests is right.
- **Sonos only, 2 French sentences go to the Volume skill**: « baisse le volume de la Cuisine »,
  « baisse le son de l'Entrée ». Its own intent matches them first and it never hands back: it
  changes the volume of the device that heard the sentence.
- **All online, Music Assistant answers 239 English and 187 French sentences.** 221 and 162 start
  music or skip a track, which is the rule. The others are sentences its own intent matched first
  even though they name a room ("stop the music in the Kitchen", "group the Kitchen with the
  Living Room", "play tv on the Séjour") or name none ("pause the music").
- **All online, no skill answers 45 English and 199 French sentences.** This skill hands them back
  as the rule says, and the Music Assistant skill has no line for them: "next song on the
  Kitchen", "list my music services", "enable shuffle mode", "what is currently playing";
  « piste suivante », « mets le titre La Bohème sur la Chambre d'amis », « mets une playlist Été
  2024 sur la Cuisine », « mets le podcast Affaires sensibles sur le Bureau de Zoé ». In French
  122 of the 199 start music. On a hub whose last stage is a persona, the persona answers these.
- **All online, another skill answers 12 English and 8 French sentences wrongly**: "turn on repeat
  mode", "turn on shuffle mode", "turn off shuffle" (Home, 6, through its fallback: "Home
  Assistant is taking too long"); "pause music", "resume music", "go back to the previous song",
  "pause on the Séjour", "previous on my Den" (Media, 6: its own intent matches first and it
  acts on the screen); « passe mon Salon sur la télévision », « mets la Cuisine sur la
  télévision », « passe à la piste suivante », « mets la piste suivante dans le Séjour »
  (Media, 6); the two Volume sentences.

### Sentences of the other skills

Every sentence of the four other skills in the fleet's sentence index, with a value in each slot:
how many this skill answered.

| Sentences of | Home | English tried | Answered here, before | after | French tried | Answered here, before | after |
| --- | --- | --- | --- | --- | --- | --- | --- |
| the Music Assistant skill | Sonos only | 308 | 77 | 69 | 865 | 111 | 105 |
| the Media skill | Sonos only | 1,211 | 41 | 28 | 1,420 | 110 | 75 |
| the Home skill | Sonos only | 2,475 | 33 | 0 | 2,695 | 0 | 0 |
| the Volume skill | Sonos only | 945 | 0 | 0 | 274 | 2 | 2 |
| the Music Assistant skill | all online | 308 | 0 | 1 | 865 | 0 | 2 |
| the Media skill | all online | 1,211 | 0 | 8 | 1,420 | 0 | 0 |
| the Home skill | all online | 2,475 | 0 | 0 | 2,695 | 0 | 0 |
| the Volume skill | all online | 945 | 0 | 0 | 274 | 0 | 2 |

The Home skill's sentences were last measured before the film and queue words were added to the
word lists; those lists only take sentences away from this skill. A level slot was filled with a
word in the "before" run and with "30" in the "after" run.

In a home with Sonos only, the other skill has no link and hands its sentence back; this skill
then reads it. Most of what it answers is what the person wants from the only music system of
the home: "next song", "pause the music", "turn shuffle off", "what is playing", « chanson
suivante », « mets la musique en pause », « joue l'album … sur le Séjour ». What is wrong, with
examples:

- **A word that is no room is sent as the room.** "mute the music player" (room `music player`),
  "ungroup the speakers" (`speakers`), « baisse le son de la musique » (`musique`), « coupe le son
  sur le lecteur de musique », « arrête la musique dans toutes les pièces » (`toutes les
  pièces`). The home answers "no such speaker". 9 English and 15 French sentences of the Music
  Assistant skill.
- **"the tv" is read as a room**, in a home with Sonos and no media server: "what's playing on the
  tv" (16), "set the volume of the tv to 30" (12); « qu'est-ce qui passe sur la télé » (16),
  « mets le volume de la télé à 30 » (32), « monte le son de la télé », « baisse le son de la
  télé » (20), « mets la Cuisine sur la télé » (7, read as the TV input of the room "Cuisine").
  A Sonos room can be called "TV", so the word is not refused.
- **A neighbouring meaning.** "repeat this song" is sent as repeat all (4: the skill has no
  repeat-one sentence), "which speakers are playing music" as what is playing (4), "play my
  favorite music on shuffle" as shuffle on (1).
- **All online: 8 English sentences of the Media skill**, "what's playing on the French tv": its
  own intent does not match a screen name of two words and the sentence reaches this skill, which
  asks the home for the room "French tv". 1 English sentence of the Music Assistant skill, "mute
  the music in the Zoé Bérubé", is kept here because it names a room (the rule above).
- **2 French sentences of the Volume skill**, in both kinds of home: « baisse le son de
  Formidable », « baisse le volume de la lampe du salon ». The Volume skill's own line holds no
  such name; "de …" reads as a room here.
- The 2 French sentences of the Music Assistant skill answered with all online are a level slot
  filled with a title (« mets le volume de la musique à Formidable »): this skill says that is no
  volume. Not a sentence a person says.

### What was changed because of these numbers

- **The Music Assistant rule.** The first version handed back every sentence that does not say
  "Sonos" when Music Assistant is online, as the connector contract words it. 258 English and 408
  French sentences then had no answer and 127 and 78 a wrong one. Now a sentence that names a
  room and is not about starting music or skipping a track stays here, and so does what only a
  Sonos does (`Intent.music_assistant_too`, `Intent.sonos_only`, `SonosSkill._ours`).
- **Word lists** per intent, English and French: `.required` and `.blacklist`
  ([REFERENCE.md](REFERENCE.md#word-lists)), read by the stages and by `SonosSkill._kept_away`.
  In a home with Sonos only they took the Home skill's sentences answered here from 33 to 0
  ("turn off the lamps" was read as "turn off shuffle"), and the Media skill's from 41 to 28 in
  English and 110 to 75 in French (« monte le son du film », « mets un film au hasard sur la
  télé »).
- **A sentence is handed back in the letters it was said in** (`SonosSkill.pass_on`).
- **The fallback refuses a room of more than five words** (`MAX_ROOM_WORDS`): "pause the music in
  the kitchen and then tell me the time" is no room.

## What was run

All on one laptop, 2026-12-24, one pytest process at a time. No test was skipped in any run
(the hubs' encoder was downloaded).

| What | With | Result |
| --- | --- | --- |
| `pytest` (whole suite) | Python 3.12, current releases: thalovant-skillkit 0.44.0, ovos-core 3.8.1a1, ovos-padatious 2.3.9a1, ovos-m2v-pipeline 0.38.2a2 | 2,534 passed in 89 s |
| `pytest` | Python 3.11, same releases | 2,534 passed in 101 s |
| `pytest` | Python 3.14, same releases | 2,534 passed in 101 s |
| `pytest` | Python 3.14, the hub's versions: thalovant-skillkit 0.43.1, ovos-core 3.7.5a1, ovos-padatious 2.3.2a1, ovos-m2v-pipeline 0.38.0a1, ovos-workshop 9.10.1a1 | 2,534 passed in 104 s |
| `pytest` | Python 3.12, thalovant-skillkit 0.41.0, the lowest version `pyproject.toml` allows | 2,534 passed in 92 s |
| the tests without a core | thalovant-skillkit 0.40.0 | 1,042 of 2,497 fail: `speakable()` takes no language there |
| `.github/scripts/check_installed.py` | the built wheel, installed in a clean environment outside the checkout | 418 passed |
| `ruff check .` | | clean |
| `thalovant-skillkit check --no-fleet` | | ok: the skill keeps its contracts |
| `thalovant-skillkit check --fleet-only` | the fleet's public sentence index | ok: no sentence here is another skill's. 2,443 notes (575 English, 616 French) that the fleet's classifier reads a sentence as another skill's; that classifier was trained without this skill and is not a stage of the hubs measured here |
| `thalovant-skillkit check-artifacts`, `twine check --strict` | wheel and source archive | ok |
| `python test/parsing.py` | the hub's versions | [the table above](#parsing) |

The runs above were made on the code reviewed as 0.1.0a1. For 0.1.0 only the version number, the
documents and one test of the release workflow changed: the whole suite was run again on Python
3.12 with the current releases (2,535 passed), with `ruff check .`, `thalovant-skillkit check` and
`check-artifacts` on the 0.1.0 wheel and source archive. The other rows were not repeated.

The checks of the pull request on GitHub run the same suite on Python 3.11, 3.12 and 3.14.

## Technical debt

- The fleet check wants the same files in every locale, so 812 word-list files of the 14 other
  locales hold one comment line.
- `connector.py`, `lines.py` and `slots.py` are in this repository; a hub's other connector skills
  would write the same. They belong in SkillKit once it has them.
- The intent handler blocks while the home answers (known issue 6).

## Security

- The skill opens no socket and reads no file outside its package
  (`test_no_module_reaches_a_speaker_or_a_network` in
  [`test/test_contract.py`](test/test_contract.py)). Its only way out is a message to the router.
- Which home a request belongs to is the router's stamp on the utterance, never something the
  skill or the speaking client writes (`test_a_stamp_that_names_another_device_is_not_believed`,
  `test_a_link_the_client_wrote_itself_is_not_believed` in [`test/test_gate.py`](test/test_gate.py)).
- Nothing about a home stays on the hub between two requests
  (`test_nothing_about_a_home_stays_on_the_skill`, `test_no_module_keeps_a_table_that_grows`,
  `test_ten_homes_asking_at_once_each_hear_their_own_music` in
  [`test/test_households.py`](test/test_households.py)).
- Text from a home (titles, rooms, services) is cleaned before it is spoken, and bounded in length
  (`test_a_title_from_outside_is_cleaned_before_it_is_said`, `test_a_very_long_title_is_cut` in
  [`test/test_dialogs.py`](test/test_dialogs.py)).
- A sentence longer than the reader's bound is not read at all
  (`test_a_very_long_sentence_is_not_read_at_all`, `test_reading_a_long_sentence_stays_fast` in
  [`test/test_lines.py`](test/test_lines.py)).
- No secret is in the repository; the release workflow reads its tokens from the repository's
  secrets and runs only on a tag.
