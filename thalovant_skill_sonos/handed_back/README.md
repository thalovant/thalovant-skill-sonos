# Sentences this skill reads but does not publish

On a shared hub one sentence has one owner. "Next song", or "joue l'album {album} sur {speaker}",
is published word for word by another skill of the fleet, so it cannot also be an intent line of
this one (`thalovant-skillkit check` refuses a duplicate).

The other skill hands such a sentence back when the household that spoke has none of its links.
The pipeline then offers it to the next skill: a stage whose nearest example is one of this
skill's lines gives it to this skill, and otherwise this skill's fallback claims it
(`SonosSkill.can_answer`). Either way the sentence still has to be read: which intent it is, which
album, which room. The files here hold those sentences, one
folder per locale and one file per intent (`<intent name>.lines`, same syntax as an intent file).
`thalovant_skill_sonos/lines.py` reads them next to the published lines. They are never registered
as intents and never train a classifier.

A few short forms with a room are here too ("next in {speaker}", "pause dans {speaker}"). Nothing
names them a duplicate; they are kept away from the stages because a line that short, published,
scores close to other skills' sentences ("next on the list"). Unpublished, this skill reads them
only after every published intent of the hub has had the sentence.

Since 0.2.0 the folders also hold the bare queue sentences ("add {query} to the queue", "play
{query} next", "clear the queue"), "repeat this song", "restart this song" and "move the music to
{speaker}": the Music Assistant skill publishes them word for word, and this skill reads them
when that skill hands them back.

Since 0.2.2 the English folder holds two lines in a tense nobody says to a speaker: "stopped (the)
music" and "skipped this / the song / track". A hub's speech recognition wrote "stopped" for
"stop" and "skipped" for "skip". With a room those forms are published lines; without one they
are kept here, because "stop the music" and "skip this song" are another skill's sentences and a
published line beside them would be asked before that skill. One case sits between the two: a
published line with a room also reads "skipped the song on the music player", where the words in
the room's place name no room (`slots.NOT_ROOMS`). It is then the request "skip the song on the
music player" is, a published line too: sent without a room, after the other skills were asked.

Any other sentence is here because the fleet check named it a duplicate when the locale tree was built. If
the other skill drops the sentence, it can move back to `locale/<locale>/intents/`.
