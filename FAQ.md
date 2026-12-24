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

## Where do I set the default music service, or the room of a device?

On the home bridge. The hub holds no setting for this skill, because a hub serves many homes.

## Why is part of what it says in English in my language?

Only English and French are complete. The 14 other languages keep the original skill's
translations where one fits; the short confirmations ("Paused.") have none yet and are English.
[The list](REFERENCE.md#languages). A translation is a change to one file under
`thalovant_skill_sonos/locale/<language>/dialog/`: replace the line, remove the
`# English: no translation yet` comment above it.

## Can two homes with a room of the same name get each other's music?

No. The skill never chooses a home: the router binds each request to the device that spoke, and
an answer is matched on its own request id and the turn's session.
[`test/test_households.py`](test/test_households.py) runs two homes with the same room name and
the same session id, and ten homes at once.

## How do I run the tests?

[README](README.md#develop). They need no speaker and no hub. The parsing tests download one
7 MB model the first time.

## Who made it?

Thalovant, from the original skill by its authors (see [LICENSE](LICENSE)). Not commissioned or
supported by Sonos, Inc.
