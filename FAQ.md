# Common questions

## Can I use this on my own OpenVoiceOS device to control speakers on my network?

No. This skill never reaches a speaker. Use the original,
[smartgic/skill-sonos-controller](https://github.com/smartgic/skill-sonos-controller), which
talks to the speakers directly.

## I installed it and it never answers. Why?

It answers only when the hub's home router says that the home that spoke has a Sonos link. On a
device without that router, or in a home whose bridge has no Sonos connector, the skill hands
every sentence back and says nothing. That is on purpose: on a shared hub most homes have no
Sonos, and they must not hear about it.

## The hub refuses to install 0.3.0: it wants thalovant-skillkit 0.46.0.

Since 0.3.0 the skill asks the home through SkillKit's client of the home router
(`thalovant_skillkit.connector`), which is new in thalovant-skillkit 0.46.0, and
[`pyproject.toml`](pyproject.toml) requires that version. A hub image pins SkillKit by hash, so
an image that carries an older SkillKit refuses the install. Release only after hubs carry SkillKit 0.46.0: the hub image pins SkillKit by hash (0.43.1 today), so on an older image this version's install is refused.
Version 0.2.2 is the last one for an older image.

## It said "Too many requests right now. Try again in a moment."

Either the hub's router said so for your home, or four requests to Sonos were already waiting
for their homes on that hub when yours arrived. In the second case your request was not sent:
say it again. Since 0.3.0 at most four wait at once (the limit of SkillKit's client,
`MAX_IN_FLIGHT`), because each one holds a thread the answers also need
([known issue 6](AUDIT.md#known-issues)).

## "Pause the music" went to Music Assistant, not to Sonos.

When the home has Music Assistant online, a sentence without a room, and any sentence that starts
music or skips a track, is Music Assistant's unless it says "Sonos". Say "pause the Sonos" or
"play the album Rumours on Sonos". The hub does not know which rooms belong to which system, so a
room alone does not send "play … in the kitchen" to Sonos.

## And "pause the music in the kitchen" went to Sonos, with Music Assistant online.

A sentence about a named room's volume, mute, pause, stop, resume, repeat, shuffle, grouping or
what plays there stays with this skill. The Music Assistant skill has no sentence for most of
them: handed back, they were answered by nobody, or by the skill that changes the volume of the
device you talk to ([the measurement](AUDIT.md#beside-the-other-skills-of-a-hub)). If the room is
not a Sonos room, this skill says it cannot find that speaker.

## Why did it look for the song "Stand" by "Me"?

"Play the song Stand by Me" fits two lines: a song and its artist, or a song. The skill asks for
the song and artist first; when the home has no such song it asks for the whole title, and only
then says what it could not find. The same happens with a title that ends like a room ("Message
in a Bottle").

## Does it keep the capitals and accents of what I said?

Yes. "Play the song Hey Ya! by OutKast in Zoé's Office" is sent with those letters. Only three
things are changed, in `thalovant_skill_sonos/slots.py`: the article of a room ("the Kitchen" is
`Kitchen`), a level ("thirty percent" is `30`), and a music service said after "on" («sur
Spotify»), which goes to the request's `provider`.

## "Volume up" changed my device, not the speaker.

A volume or mute sentence with no room is about the device you are talking to. Name the room or
say "Sonos": "turn up the volume in the kitchen", "turn down the Sonos".

## "Set a timer for 30 minutes" did not set a sleep timer.

That sentence is the Timer skill's. Say "sleep timer", or what you want: "set a sleep timer for 30
minutes", "stop the music in 30 minutes", « arrête la musique dans 30 minutes ». In a home without
a Sonos link both are handed back, and "set a sleep timer for 30 minutes" becomes a timer named
"sleep".

## "Turn off the light" did nothing on the speaker.

A light, a battery, buttons, bass, treble, loudness, a subwoofer: with no speaker named these are
another skill's sentences, or nobody's, and this skill hands them back. Name the room or say
"Sonos": "turn off the status light on the kitchen speaker", "what is the Sonos battery level",
"more bass in the living room". A sleep timer and crossfade do not need a room.

## "Skip forward 30 seconds" did not move the song.

Without a room, "Sonos" or a word for the music, that sentence is about a video in a home with a
screen, and this skill hands it back. Say "skip forward 30 seconds in the kitchen", "skip forward
30 seconds in this song", "go back 15 seconds on the Sonos".

## "Skip the song" on a radio answered that it can't be skipped.

A radio station has no next song, no position to move in, no list of what comes next and
nothing to repeat, and the speaker says so before anything is sent. The answer names what was
asked: "Office is set to a source that has no next or previous song, such as a radio station."
For shuffle or crossfade it is "… a source that does not allow that …". You hear the same when
the room is stopped with the station still loaded: it is the source the room is set to that
refuses, whether it plays or not. Pause and stop work on a radio.

## I said "skip the song in the office" and nothing happened.

The hub's speech recognition writes what it heard, and this skill reads what was written. On a
hub with 0.2.1 it wrote "skipped the song in the office" for one voice, "stopped music in the
office" for "stop the music in the office" for another, and "which sonospeakers do I have" for
"which Sonos speakers do I have": none of the three was a sentence of the skill, and no request
was sent. Since 0.2.2 the skill reads "skipped" where it reads "skip", "stopped" where it reads
"stop" and "sonospeakers" where it reads "Sonos speakers", in English. That is three forms that
were seen, not every way a sentence can be heard wrong: if nothing happens, say it again. In the
other languages no such form is read; nobody has seen what a recognizer writes there.

## The hub's log says "sentences registered for …; none for hi-IN".

That line is written once when the skill loads. It names each language of the hub the skill has
sentences in, with the number of intents that can be said in it out of 69, and the languages of
the hub it has none in. English and French have all 69; the 14 other locales have the 35 of
version 0.1.0; a language without a locale folder (Hindi) has none. Until 0.2.1 the same was
written as one warning or error per intent and language, 344 lines on a hub with ten languages.

## « Dans le bureau » did not find my room named "Office".

The room is sent to your home as you said it, without its article, with the language you spoke.
This skill has no table that turns « bureau » into "Office": it runs on a hub that serves many
homes and does not know yours. Finding the room is the home bridge's part: update the bridge to
0.8.1 or newer, which finds a room said in another language, and put your household's own words
for its rooms in the bridge's `[adapters.sonos.room_names]` setting.

## Why does my language have intent files with no sentence in them?

The sentences for what 0.2.0 added (sleep timer, bass, queue, battery and the others) exist in
English and French. Nobody has written them in the 14 other languages, and a machine translation
is not published as something a person says. The files are there because the kit's check wants
every language to carry every file; a file with no sentence registers nothing. To add a language,
replace the two comment lines of the file with sentences that use the same slots.

## Where do I set the default music service, or the room of a device?

On the home bridge. The hub holds no setting for this skill, because a hub serves many homes.

## Why is part of what it says in English in my language?

Only English and French are complete. The 14 other languages keep the original skill's
translations where one fits; the short confirmations ("Paused.") and the reasons something could
not be done ("That speaker has no battery.") have none yet and are English.
[The list](REFERENCE.md#languages). A translation is a change to one file under
`thalovant_skill_sonos/locale/<language>/dialog/`: replace the line, remove the
`# English: no translation yet` comment above it.

## Can two homes with a room of the same name get each other's music?

No. The skill never chooses a home: the router binds each request to the device that spoke, and
an answer is matched on its own request id and the turn's session.
[`test/test_households.py`](test/test_households.py) runs two homes with the same room name and
the same session id at the same moment, and ten homes four at a time. The matching itself is
SkillKit's (`thalovant_skillkit.connector.ConnectorLink`), which has the same test of its own.

## How do I run the tests?

[README](README.md#develop). They need no speaker and no hub. The parsing tests download one
7 MB model the first time.

## Who made it?

Thalovant, from the original skill by its authors (see [LICENSE](LICENSE)). Not commissioned or
supported by Sonos, Inc.
