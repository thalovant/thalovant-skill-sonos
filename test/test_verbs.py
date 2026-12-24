"""Every intent of the skill becomes one verb of the `sonos` connector, in English and in French.

Each row is a sentence as a person says it, the intent file a pipeline names for it, and the
request the hub's router must receive. The message carries the sentence only, as it does from a
classifier pipeline: the slots are read back from the skill's own lines.
"""
from __future__ import annotations

import pytest
from house import answer, said

from thalovant_skill_sonos import INTENTS, verbs
from thalovant_skill_sonos.verbs import InvalidArgument

KITCHEN, CUISINE, SEJOUR = {"name": "kitchen"}, {"name": "cuisine"}, {"name": "séjour"}


def play(room: dict, query: str, kind: str, **more: str) -> dict:
    """The arguments of a `play_media` request."""
    return {"target": room, "media": {"query": query, "type": kind, **more}}


#: intent file, language, sentence, verb, args
ROWS = [
    # -- play ----------------------------------------------------------------------------------
    ("sonos.album", "en-US", "play the album Rumours in the kitchen", "play_media",
     play(KITCHEN, "Rumours", "album")),
    ("sonos.album", "en-US", "play the album Rumours by Fleetwood Mac from Spotify in the kitchen",
     "play_media", play(KITCHEN, "Rumours", "album", artist="Fleetwood Mac", provider="Spotify")),
    ("sonos.album", "en-US", "play Abbey Road album by The Beatles on the kitchen", "play_media",
     play(KITCHEN, "Abbey Road", "album", artist="The Beatles")),
    ("sonos.album", "fr-FR", "joue l'album Racine carrée de Stromae dans la cuisine", "play_media",
     play(CUISINE, "Racine carrée", "album", artist="Stromae")),
    ("sonos.album", "fr-FR", "mets l'album Rumours depuis Deezer sur le séjour", "play_media",
     play(SEJOUR, "Rumours", "album", provider="Deezer")),
    ("sonos.artist", "en-US", "play music by Beyoncé in the kitchen", "play_media",
     play(KITCHEN, "Beyoncé", "artist")),
    ("sonos.artist", "en-US", "play songs by AC/DC from Apple Music on the kitchen", "play_media",
     play(KITCHEN, "AC/DC", "artist", provider="Apple Music")),
    ("sonos.artist", "fr-FR", "joue de la musique de Zoé Bérubé dans la cuisine", "play_media",
     play(CUISINE, "Zoé Bérubé", "artist")),
    ("sonos.playlist", "en-US", "play the playlist Discover Weekly in the kitchen", "play_media",
     play(KITCHEN, "Discover Weekly", "playlist")),
    ("sonos.playlist", "en-US", "play my Road Trip playlist from Spotify in the kitchen", "play_media",
     play(KITCHEN, "Road Trip", "playlist", provider="Spotify")),
    ("sonos.playlist", "fr-FR", "lance une playlist Soirée d'été dans la cuisine", "play_media",
     play(CUISINE, "Soirée d'été", "playlist")),
    ("sonos.podcast", "en-US", "play the podcast Hidden Brain in the kitchen", "play_media",
     play(KITCHEN, "Hidden Brain", "podcast")),
    ("sonos.podcast", "fr-FR", "mets le balado Les Années lumière dans la cuisine", "play_media",
     play(CUISINE, "Les Années lumière", "podcast")),
    ("sonos.station", "en-US", "play the station FIP in the kitchen", "play_media",
     play(KITCHEN, "FIP", "radio")),
    ("sonos.station", "en-US", "play radio station KEXP from TuneIn in the kitchen", "play_media",
     play(KITCHEN, "KEXP", "radio", provider="TuneIn")),
    ("sonos.station", "fr-FR", "mets la radio France Inter depuis TuneIn dans la cuisine", "play_media",
     play(CUISINE, "France Inter", "radio", provider="TuneIn")),
    ("sonos.track", "en-US", "play the song Bohemian Rhapsody by Queen in the kitchen", "play_media",
     play(KITCHEN, "Bohemian Rhapsody", "track", artist="Queen")),
    ("sonos.track", "en-US", "play track Clair de lune in the kitchen", "play_media",
     play(KITCHEN, "Clair de lune", "track")),
    ("sonos.track", "fr-FR", "joue la chanson Formidable de Stromae dans la cuisine", "play_media",
     play(CUISINE, "Formidable", "track", artist="Stromae")),
    ("sonos.track", "fr-FR", "mets le morceau La Bohème sur le séjour", "play_media",
     play(SEJOUR, "La Bohème", "track")),
    # -- transport -----------------------------------------------------------------------------
    ("sonos.pause.music", "en-US", "pause the music in the kitchen", "playback",
     {"target": KITCHEN, "value": "pause"}),
    ("sonos.pause.music", "en-US", "pause the music", "playback", {"value": "pause"}),
    ("sonos.pause.music", "fr-FR", "mets la musique en pause dans la cuisine", "playback",
     {"target": CUISINE, "value": "pause"}),
    ("sonos.stop.music", "en-US", "stop the music on the kitchen", "playback",
     {"target": KITCHEN, "value": "stop"}),
    ("sonos.stop.music", "fr-FR", "arrête la musique dans la cuisine", "playback",
     {"target": CUISINE, "value": "stop"}),
    ("sonos.resume.music", "en-US", "resume the music in the kitchen", "playback",
     {"target": KITCHEN, "value": "play"}),
    ("sonos.resume.music", "fr-FR", "reprends la musique dans la cuisine", "playback",
     {"target": CUISINE, "value": "play"}),
    ("sonos.next.music", "en-US", "next song in the kitchen", "playback",
     {"target": KITCHEN, "value": "next"}),
    ("sonos.next.music", "en-US", "skip this song", "playback", {"value": "next"}),
    ("sonos.next.music", "fr-FR", "passe à la chanson suivante dans la cuisine", "playback",
     {"target": CUISINE, "value": "next"}),
    ("sonos.previous.music", "en-US", "play the previous track in the kitchen", "playback",
     {"target": KITCHEN, "value": "previous"}),
    ("sonos.previous.music", "fr-FR", "chanson précédente", "playback", {"value": "previous"}),
    ("sonos.shuffle.on", "en-US", "turn on shuffle in the kitchen", "shuffle",
     {"target": KITCHEN, "value": "on"}),
    ("sonos.shuffle.on", "fr-FR", "active la lecture aléatoire dans la cuisine", "shuffle",
     {"target": CUISINE, "value": "on"}),
    ("sonos.shuffle.off", "en-US", "disable shuffle mode", "shuffle", {"value": "off"}),
    ("sonos.shuffle.off", "fr-FR", "désactive le mode aléatoire dans la cuisine", "shuffle",
     {"target": CUISINE, "value": "off"}),
    ("sonos.repeat.on", "en-US", "turn on repeat mode in the kitchen", "repeat",
     {"target": KITCHEN, "value": "all"}),
    ("sonos.repeat.on", "fr-FR", "active la répétition", "repeat", {"value": "all"}),
    ("sonos.repeat.off", "en-US", "turn off repeat in the kitchen", "repeat",
     {"target": KITCHEN, "value": "off"}),
    ("sonos.repeat.off", "fr-FR", "arrête la répétition dans la cuisine", "repeat",
     {"target": CUISINE, "value": "off"}),
    # -- volume --------------------------------------------------------------------------------
    ("sonos.volume.up", "en-US", "turn up the volume in the kitchen", "volume",
     {"target": KITCHEN, "value": 10, "mode": "relative"}),
    ("sonos.volume.up", "fr-FR", "monte le son de la cuisine", "volume",
     {"target": CUISINE, "value": 10, "mode": "relative"}),
    ("sonos.volume.down", "en-US", "lower the volume in the kitchen", "volume",
     {"target": KITCHEN, "value": -10, "mode": "relative"}),
    ("sonos.volume.down", "fr-FR", "baisse le volume dans la cuisine", "volume",
     {"target": CUISINE, "value": -10, "mode": "relative"}),
    ("sonos.volume.louder", "en-US", "much louder in the kitchen", "volume",
     {"target": KITCHEN, "value": 30, "mode": "relative"}),
    ("sonos.volume.louder", "fr-FR", "monte beaucoup le son dans la cuisine", "volume",
     {"target": CUISINE, "value": 30, "mode": "relative"}),
    ("sonos.volume.quieter", "en-US", "make it a lot quieter in the kitchen", "volume",
     {"target": KITCHEN, "value": -30, "mode": "relative"}),
    ("sonos.volume.quieter", "fr-FR", "baisse beaucoup le volume du séjour", "volume",
     {"target": SEJOUR, "value": -30, "mode": "relative"}),
    ("sonos.volume.set", "en-US", "set the volume to 40 percent in the kitchen", "volume",
     {"target": KITCHEN, "value": 40, "mode": "absolute"}),
    ("sonos.volume.set", "en-US", "change the volume of the kitchen to twenty five", "volume",
     {"target": KITCHEN, "value": 25, "mode": "absolute"}),
    ("sonos.volume.set", "fr-FR", "règle le volume à quarante cinq pour cent dans la cuisine", "volume",
     {"target": CUISINE, "value": 45, "mode": "absolute"}),
    ("sonos.volume.set", "fr-FR", "mets le son du séjour à 30", "volume",
     {"target": SEJOUR, "value": 30, "mode": "absolute"}),
    ("sonos.mute", "en-US", "mute the kitchen speaker", "mute", {"target": KITCHEN}),
    ("sonos.mute", "fr-FR", "mets la cuisine en sourdine", "mute", {"target": CUISINE}),
    ("sonos.unmute", "en-US", "unmute the music in the kitchen", "unmute", {"target": KITCHEN}),
    ("sonos.unmute", "fr-FR", "remets le son dans la cuisine", "unmute", {"target": CUISINE}),
    # -- groups --------------------------------------------------------------------------------
    ("sonos.group", "en-US", "group the kitchen with the bedroom", "join",
     {"target": KITCHEN, "other": {"name": "bedroom"}}),
    ("sonos.group", "en-US", "add the bedroom to the kitchen", "join",
     {"target": KITCHEN, "other": {"name": "bedroom"}}),
    ("sonos.group", "fr-FR", "groupe la cuisine avec le séjour", "join",
     {"target": CUISINE, "other": SEJOUR}),
    ("sonos.group", "fr-FR", "ajoute l'entrée à la cuisine", "join",
     {"target": CUISINE, "other": {"name": "entrée"}}),
    ("sonos.group.all", "en-US", "play everywhere from the kitchen", "join_all", {"target": KITCHEN}),
    ("sonos.group.all", "en-US", "group all my sonos speakers", "join_all", {}),
    ("sonos.group.all", "fr-FR", "joue partout depuis la cuisine", "join_all", {"target": CUISINE}),
    ("sonos.ungroup", "en-US", "remove the kitchen from the group", "unjoin", {"target": KITCHEN}),
    ("sonos.ungroup", "fr-FR", "retire la cuisine du groupe", "unjoin", {"target": CUISINE}),
    # -- home theater --------------------------------------------------------------------------
    ("sonos.tv", "en-US", "switch the living room to tv", "home_theater",
     {"target": {"name": "living room"}, "value": "tv"}),
    ("sonos.tv", "fr-FR", "passe le séjour en mode télé", "home_theater",
     {"target": SEJOUR, "value": "tv"}),
    ("sonos.night.on", "en-US", "turn on night mode in the living room", "home_theater",
     {"target": {"name": "living room"}, "value": "night_on"}),
    ("sonos.night.on", "fr-FR", "active le mode nuit dans le séjour", "home_theater",
     {"target": SEJOUR, "value": "night_on"}),
    ("sonos.night.off", "en-US", "disable night sound on the living room", "home_theater",
     {"target": {"name": "living room"}, "value": "night_off"}),
    ("sonos.night.off", "fr-FR", "désactive le mode nuit dans le séjour", "home_theater",
     {"target": SEJOUR, "value": "night_off"}),
    ("sonos.speech.on", "en-US", "turn on speech enhancement in the living room", "home_theater",
     {"target": {"name": "living room"}, "value": "speech_on"}),
    ("sonos.speech.on", "fr-FR", "active l'amélioration des dialogues dans le séjour", "home_theater",
     {"target": SEJOUR, "value": "speech_on"}),
    ("sonos.speech.off", "en-US", "turn off dialog mode in the living room", "home_theater",
     {"target": {"name": "living room"}, "value": "speech_off"}),
    ("sonos.speech.off", "fr-FR", "désactive l'amélioration vocale dans le séjour", "home_theater",
     {"target": SEJOUR, "value": "speech_off"}),
    # -- questions -----------------------------------------------------------------------------
    ("sonos.what.is.playing", "en-US", "what is playing in the kitchen", "now_playing",
     {"target": KITCHEN}),
    ("sonos.what.is.playing", "en-US", "what is currently playing", "now_playing", {}),
    ("sonos.what.is.playing", "fr-FR", "qu'est-ce qui joue dans la cuisine", "now_playing",
     {"target": CUISINE}),
    ("sonos.which.artist", "en-US", "which artist is playing in the kitchen", "now_playing",
     {"target": KITCHEN}),
    ("sonos.which.artist", "fr-FR", "qui chante dans la cuisine", "now_playing", {"target": CUISINE}),
    ("sonos.speaker.info", "en-US", "give me information about the kitchen speaker", "speaker_info",
     {"target": KITCHEN}),
    ("sonos.speaker.info", "fr-FR", "donne-moi des informations sur l'enceinte cuisine", "speaker_info",
     {"target": CUISINE}),
    ("sonos.discovery", "en-US", "list my sonos speakers", "targets", {}),
    ("sonos.discovery", "fr-FR", "liste mes enceintes sonos", "targets", {}),
    ("sonos.service", "en-US", "list my music services", "sources", {}),
    ("sonos.service", "fr-FR", "quels sont mes services de musique", "sources", {}),
    # -- repeat one, speech level, the queue (left without a sentence in round 1) ----------------
    ("sonos.repeat.one", "en-US", "repeat this song in the kitchen", "repeat",
     {"target": KITCHEN, "value": "one"}),
    ("sonos.repeat.one", "en-US", "put this track on repeat", "repeat", {"value": "one"}),
    ("sonos.repeat.one", "fr-FR", "répète cette chanson dans la cuisine", "repeat",
     {"target": CUISINE, "value": "one"}),
    ("sonos.repeat.one", "fr-FR", "joue ce morceau en boucle", "repeat", {"value": "one"}),
    ("sonos.speech.level", "en-US", "set speech enhancement to 2 in the living room", "home_theater",
     {"target": {"name": "living room"}, "value": "speech_on", "level": 2}),
    ("sonos.speech.level", "en-US", "set the dialog level of the living room to level three",
     "home_theater", {"target": {"name": "living room"}, "value": "speech_on", "level": 3}),
    ("sonos.speech.level", "fr-FR", "règle l'amélioration vocale à 3 dans le séjour", "home_theater",
     {"target": SEJOUR, "value": "speech_on", "level": 3}),
    ("sonos.queue.add", "en-US", "add Formidable to the queue in the kitchen", "play_media",
     {"target": KITCHEN, "media": {"query": "Formidable", "enqueue": "add"}}),
    ("sonos.queue.add", "en-US", "add the album Rumours to the queue", "play_media",
     {"media": {"query": "Rumours", "type": "album", "enqueue": "add"}}),
    ("sonos.queue.add", "en-US", "queue up Hey Ya! in the kitchen", "play_media",
     {"target": KITCHEN, "media": {"query": "Hey Ya!", "enqueue": "add"}}),
    ("sonos.queue.add", "fr-FR", "ajoute Formidable à la file d'attente dans la cuisine", "play_media",
     {"target": CUISINE, "media": {"query": "Formidable", "enqueue": "add"}}),
    ("sonos.queue.add", "fr-FR", "ajoute l'album Racine carrée à la file de lecture", "play_media",
     {"media": {"query": "Racine carrée", "type": "album", "enqueue": "add"}}),
    ("sonos.queue.next", "en-US", "play Formidable next in the kitchen", "play_media",
     {"target": KITCHEN, "media": {"query": "Formidable", "enqueue": "next"}}),
    ("sonos.queue.next", "en-US", "play the song Formidable next", "play_media",
     {"media": {"query": "Formidable", "type": "track", "enqueue": "next"}}),
    ("sonos.queue.next", "fr-FR", "joue Formidable juste après dans la cuisine", "play_media",
     {"target": CUISINE, "media": {"query": "Formidable", "enqueue": "next"}}),
    ("sonos.queue.next", "fr-FR", "mets Formidable en prochaine chanson", "play_media",
     {"media": {"query": "Formidable", "enqueue": "next"}}),
    ("sonos.queue.next.up", "en-US", "what is playing next in the kitchen", "queue_next_up",
     {"target": KITCHEN}),
    ("sonos.queue.next.up", "en-US", "what is the next song", "queue_next_up", {}),
    ("sonos.queue.next.up", "fr-FR", "qu'est-ce qui joue ensuite dans la cuisine", "queue_next_up",
     {"target": CUISINE}),
    ("sonos.queue.next.up", "fr-FR", "quelle est la prochaine chanson", "queue_next_up", {}),
    ("sonos.queue.clear", "en-US", "clear the queue in the kitchen", "queue_clear", {"target": KITCHEN}),
    ("sonos.queue.clear", "en-US", "empty the queue", "queue_clear", {}),
    ("sonos.queue.clear", "fr-FR", "vide la file d'attente de la cuisine", "queue_clear",
     {"target": CUISINE}),
    # -- sleep timer -----------------------------------------------------------------------------
    ("sonos.sleep.set", "en-US", "set a sleep timer for 30 minutes", "sleep_timer", {"minutes": 30}),
    ("sonos.sleep.set", "en-US", "set the sleep timer for an hour in the kitchen", "sleep_timer",
     {"target": KITCHEN, "minutes": 60}),
    ("sonos.sleep.set", "en-US", "set a sleep timer on the kitchen for half an hour", "sleep_timer",
     {"target": KITCHEN, "minutes": 30}),
    ("sonos.sleep.set", "fr-FR", "mets une minuterie de sommeil de 45 minutes dans la cuisine",
     "sleep_timer", {"target": CUISINE, "minutes": 45}),
    ("sonos.sleep.set", "fr-FR", "règle la minuterie de veille à une heure", "sleep_timer",
     {"minutes": 60}),
    ("sonos.sleep.set", "fr-FR", "programme une minuterie de mise en veille de quatre-vingt-dix minutes sur le séjour",
     "sleep_timer", {"target": SEJOUR, "minutes": 90}),
    # « de une heure » is never said: the shortened forms are lines of their own, with no slot.
    ("sonos.sleep.set", "fr-FR", "mets une minuterie de sommeil d'une demi-heure", "sleep_timer",
     {"minutes": 30}),
    ("sonos.sleep.set", "fr-FR", "Mets une minuterie de sommeil d’une heure dans la cuisine", "sleep_timer",
     {"target": CUISINE, "minutes": 60}),
    ("sonos.sleep.set", "fr-FR", "règle la minuterie de veille d'une demi-heure sur sonos", "sleep_timer",
     {"minutes": 30}),
    ("sonos.sleep.after", "en-US", "stop the music in 20 minutes", "sleep_timer", {"minutes": 20}),
    ("sonos.sleep.after", "en-US", "turn off the music in the kitchen in two hours", "sleep_timer",
     {"target": KITCHEN, "minutes": 120}),
    ("sonos.sleep.after", "fr-FR", "arrête la musique dans une demi-heure", "sleep_timer",
     {"minutes": 30}),
    ("sonos.sleep.after", "fr-FR", "coupe la musique dans la cuisine dans 10 minutes", "sleep_timer",
     {"target": CUISINE, "minutes": 10}),
    ("sonos.sleep.cancel", "en-US", "cancel the sleep timer", "sleep_timer", {"minutes": 0}),
    ("sonos.sleep.cancel", "en-US", "turn off the sleep timer in the kitchen", "sleep_timer",
     {"target": KITCHEN, "minutes": 0}),
    ("sonos.sleep.cancel", "fr-FR", "annule la minuterie de sommeil", "sleep_timer", {"minutes": 0}),
    ("sonos.sleep.cancel", "fr-FR", "désactive la minuterie de veille dans la cuisine", "sleep_timer",
     {"target": CUISINE, "minutes": 0}),
    ("sonos.sleep.status", "en-US", "how long is left on the sleep timer", "sleep_timer_status", {}),
    ("sonos.sleep.status", "en-US", "is a sleep timer set in the kitchen", "sleep_timer_status",
     {"target": KITCHEN}),
    ("sonos.sleep.status", "fr-FR", "combien de temps reste-t-il sur la minuterie de sommeil",
     "sleep_timer_status", {}),
    ("sonos.sleep.status", "fr-FR", "quand est-ce que la musique s'arrête dans la cuisine",
     "sleep_timer_status", {"target": CUISINE}),
    # -- moving the music ------------------------------------------------------------------------
    ("sonos.transfer", "en-US", "move the music from the kitchen to the bedroom", "transfer",
     {"target": {"name": "bedroom"}, "other": KITCHEN}),
    ("sonos.transfer", "en-US", "transfer the music to the kitchen", "transfer", {"target": KITCHEN}),
    ("sonos.transfer", "en-US", "move the music to the kitchen", "transfer", {"target": KITCHEN}),
    ("sonos.transfer", "en-US", "move the music here", "transfer", {}),
    ("sonos.transfer", "en-US", "bring the music from the kitchen here", "transfer", {"other": KITCHEN}),
    ("sonos.transfer", "fr-FR", "déplace la musique de la cuisine vers le séjour", "transfer",
     {"target": SEJOUR, "other": CUISINE}),
    ("sonos.transfer", "fr-FR", "transfère la musique sur le séjour", "transfer", {"target": SEJOUR}),
    ("sonos.transfer", "fr-FR", "mets la musique ici", "transfer", {}),
    # -- inside a title --------------------------------------------------------------------------
    ("sonos.seek.forward", "en-US", "skip forward 30 seconds in the kitchen", "seek",
     {"target": KITCHEN, "value": "forward", "seconds": 30}),
    ("sonos.seek.forward", "en-US", "fast forward two minutes in this song", "seek",
     {"value": "forward", "seconds": 120}),
    ("sonos.seek.forward", "en-US", "fast forward the song", "seek", {"value": "forward"}),
    ("sonos.seek.forward", "fr-FR", "avance de 30 secondes dans la cuisine", "seek",
     {"target": CUISINE, "value": "forward", "seconds": 30}),
    ("sonos.seek.forward", "fr-FR", "avance rapide d'une minute dans cette chanson", "seek",
     {"value": "forward", "seconds": 60}),
    ("sonos.seek.back", "en-US", "go back 15 seconds in the kitchen", "seek",
     {"target": KITCHEN, "value": "back", "seconds": 15}),
    ("sonos.seek.back", "en-US", "rewind the song a minute", "seek", {"value": "back", "seconds": 60}),
    ("sonos.seek.back", "fr-FR", "recule de 10 secondes dans la cuisine", "seek",
     {"target": CUISINE, "value": "back", "seconds": 10}),
    ("sonos.seek.back", "fr-FR", "rembobine la chanson de vingt secondes", "seek",
     {"value": "back", "seconds": 20}),
    ("sonos.seek.restart", "en-US", "restart the song in the kitchen", "seek",
     {"target": KITCHEN, "value": "restart"}),
    ("sonos.seek.restart", "en-US", "play this track from the beginning", "seek", {"value": "restart"}),
    ("sonos.seek.restart", "fr-FR", "recommence la chanson dans la cuisine", "seek",
     {"target": CUISINE, "value": "restart"}),
    ("sonos.seek.restart", "fr-FR", "remets le morceau au début", "seek", {"value": "restart"}),
    # -- bass and treble -------------------------------------------------------------------------
    ("sonos.bass.set", "en-US", "set the bass to 5 in the kitchen", "tone",
     {"target": KITCHEN, "setting": "bass", "value": 5, "mode": "absolute"}),
    ("sonos.bass.set", "fr-FR", "règle les basses à 4 dans la cuisine", "tone",
     {"target": CUISINE, "setting": "bass", "value": 4, "mode": "absolute"}),
    ("sonos.bass.set", "en-US", "set the bass to -5 in the kitchen", "tone",
     {"target": KITCHEN, "setting": "bass", "value": -5, "mode": "absolute"}),
    ("sonos.bass.set", "fr-FR", "règle les basses à \u22125 dans la cuisine", "tone",
     {"target": CUISINE, "setting": "bass", "value": -5, "mode": "absolute"}),
    ("sonos.bass.up", "en-US", "turn up the bass in the kitchen", "tone",
     {"target": KITCHEN, "setting": "bass", "value": 2, "mode": "relative"}),
    ("sonos.bass.up", "en-US", "more bass on the sonos", "tone",
     {"setting": "bass", "value": 2, "mode": "relative"}),
    ("sonos.bass.up", "fr-FR", "monte les graves dans la cuisine", "tone",
     {"target": CUISINE, "setting": "bass", "value": 2, "mode": "relative"}),
    ("sonos.bass.down", "en-US", "lower the bass in the kitchen", "tone",
     {"target": KITCHEN, "setting": "bass", "value": -2, "mode": "relative"}),
    ("sonos.bass.down", "fr-FR", "baisse les basses du séjour", "tone",
     {"target": SEJOUR, "setting": "bass", "value": -2, "mode": "relative"}),
    ("sonos.treble.set", "en-US", "set the treble of the kitchen to minus three", "tone",
     {"target": KITCHEN, "setting": "treble", "value": -3, "mode": "absolute"}),
    ("sonos.treble.set", "fr-FR", "mets les aigus du séjour à moins 2", "tone",
     {"target": SEJOUR, "setting": "treble", "value": -2, "mode": "absolute"}),
    ("sonos.treble.up", "en-US", "turn the treble up in the kitchen", "tone",
     {"target": KITCHEN, "setting": "treble", "value": 2, "mode": "relative"}),
    ("sonos.treble.up", "fr-FR", "augmente les aigus sur le séjour", "tone",
     {"target": SEJOUR, "setting": "treble", "value": 2, "mode": "relative"}),
    ("sonos.treble.down", "en-US", "less treble in the kitchen", "tone",
     {"target": KITCHEN, "setting": "treble", "value": -2, "mode": "relative"}),
    ("sonos.treble.down", "fr-FR", "moins d'aigus dans la cuisine", "tone",
     {"target": CUISINE, "setting": "treble", "value": -2, "mode": "relative"}),
    # -- sound options ---------------------------------------------------------------------------
    ("sonos.loudness.on", "en-US", "turn on loudness in the kitchen", "sound_option",
     {"target": KITCHEN, "setting": "loudness", "value": "on"}),
    ("sonos.loudness.on", "fr-FR", "active le loudness dans la cuisine", "sound_option",
     {"target": CUISINE, "setting": "loudness", "value": "on"}),
    ("sonos.loudness.off", "en-US", "disable the loudness in the kitchen", "sound_option",
     {"target": KITCHEN, "setting": "loudness", "value": "off"}),
    ("sonos.loudness.off", "fr-FR", "désactive le loudness sur le séjour", "sound_option",
     {"target": SEJOUR, "setting": "loudness", "value": "off"}),
    ("sonos.crossfade.on", "en-US", "turn on crossfade", "sound_option",
     {"setting": "crossfade", "value": "on"}),
    ("sonos.crossfade.on", "fr-FR", "active le fondu enchaîné", "sound_option",
     {"setting": "crossfade", "value": "on"}),
    ("sonos.crossfade.off", "en-US", "turn off cross fade in the kitchen", "sound_option",
     {"target": KITCHEN, "setting": "crossfade", "value": "off"}),
    ("sonos.crossfade.off", "fr-FR", "désactive le fondu enchaîné dans la cuisine", "sound_option",
     {"target": CUISINE, "setting": "crossfade", "value": "off"}),
    ("sonos.subwoofer.on", "en-US", "turn on the subwoofer in the living room", "sound_option",
     {"target": {"name": "living room"}, "setting": "subwoofer", "value": "on"}),
    ("sonos.subwoofer.on", "fr-FR", "allume le caisson de basses du séjour", "sound_option",
     {"target": SEJOUR, "setting": "subwoofer", "value": "on"}),
    ("sonos.subwoofer.off", "en-US", "turn off the sub of the living room", "sound_option",
     {"target": {"name": "living room"}, "setting": "subwoofer", "value": "off"}),
    ("sonos.subwoofer.off", "fr-FR", "éteins le caisson de basses dans le séjour", "sound_option",
     {"target": SEJOUR, "setting": "subwoofer", "value": "off"}),
    ("sonos.surround.on", "en-US", "enable surround sound in the living room", "sound_option",
     {"target": {"name": "living room"}, "setting": "surround", "value": "on"}),
    ("sonos.surround.on", "fr-FR", "active le son surround dans le séjour", "sound_option",
     {"target": SEJOUR, "setting": "surround", "value": "on"}),
    ("sonos.surround.off", "en-US", "turn off the surround speakers in the living room", "sound_option",
     {"target": {"name": "living room"}, "setting": "surround", "value": "off"}),
    ("sonos.surround.off", "fr-FR", "coupe les enceintes surround du séjour", "sound_option",
     {"target": SEJOUR, "setting": "surround", "value": "off"}),
    # -- the speaker itself ----------------------------------------------------------------------
    ("sonos.light.on", "en-US", "turn on the light on the kitchen speaker", "device_option",
     {"target": KITCHEN, "setting": "status_light", "value": "on"}),
    ("sonos.light.on", "fr-FR", "allume la led de l'enceinte cuisine", "device_option",
     {"target": CUISINE, "setting": "status_light", "value": "on"}),
    ("sonos.light.off", "en-US", "turn off the status light in the kitchen", "device_option",
     {"target": KITCHEN, "setting": "status_light", "value": "off"}),
    ("sonos.light.off", "fr-FR", "éteins le voyant de la cuisine", "device_option",
     {"target": CUISINE, "setting": "status_light", "value": "off"}),
    ("sonos.buttons.lock", "en-US", "lock the buttons of the kitchen", "device_option",
     {"target": KITCHEN, "setting": "buttons", "value": "off"}),
    ("sonos.buttons.lock", "fr-FR", "verrouille les boutons de la cuisine", "device_option",
     {"target": CUISINE, "setting": "buttons", "value": "off"}),
    ("sonos.buttons.unlock", "en-US", "unlock the touch controls on the kitchen speaker", "device_option",
     {"target": KITCHEN, "setting": "buttons", "value": "on"}),
    ("sonos.buttons.unlock", "fr-FR", "déverrouille les commandes tactiles sur le séjour", "device_option",
     {"target": SEJOUR, "setting": "buttons", "value": "on"}),
    ("sonos.line.in", "en-US", "switch the kitchen to line in", "line_in", {"target": KITCHEN}),
    ("sonos.line.in", "en-US", "play the line in of the bedroom in the kitchen", "line_in",
     {"target": KITCHEN, "from": {"name": "bedroom"}}),
    ("sonos.line.in", "fr-FR", "passe la cuisine sur l'entrée ligne", "line_in", {"target": CUISINE}),
    ("sonos.line.in", "fr-FR", "joue l'entrée ligne du séjour dans la cuisine", "line_in",
     {"target": CUISINE, "from": SEJOUR}),
    ("sonos.battery", "en-US", "what is the battery level of the kitchen", "battery", {"target": KITCHEN}),
    ("sonos.battery", "en-US", "is the kitchen charging", "battery", {"target": KITCHEN}),
    ("sonos.battery", "fr-FR", "quel est le niveau de batterie de la cuisine", "battery",
     {"target": CUISINE}),
    ("sonos.battery", "fr-FR", "est-ce que la cuisine est en charge", "battery", {"target": CUISINE}),
]


@pytest.mark.parametrize(("intent", "lang", "sentence", "verb", "args"), ROWS,
                         ids=[f"{row[1]}:{row[2]}" for row in ROWS])
def test_a_sentence_becomes_its_verb(house, intent, lang, sentence, verb, args) -> None:
    house.hear(f"{intent}.intent", said(sentence, lang=lang))
    assert house.handed_back() == [], "the sentence was not read as one of the skill's own"
    request = house.router.last().data
    assert (request["connector"], request["verb"], request["args"]) == ("sonos", verb, args)
    assert request["lang"] == lang
    assert len(house.router.requests) == 1 and len(house.spoken()) == 1


@pytest.mark.parametrize("lang", ["en-US", "fr-FR"])
def test_every_intent_has_a_row_in_both_languages(lang) -> None:
    covered = {f"{row[0]}.intent" for row in ROWS if row[1] == lang}
    assert covered == set(INTENTS)


def test_the_mapping_covers_every_verb_of_the_contract_and_no_other(house) -> None:
    assert {row[3] for row in ROWS} == set(verbs.VERBS)


@pytest.mark.parametrize(("intent", "lang", "sentence", "verb", "args"),
                         [row for row in ROWS if row[0] != "sonos.album"][:12],
                         ids=lambda value: value if isinstance(value, str) else None)
def test_the_skill_s_own_line_wins_over_the_intent_the_pipeline_named(
        house, intent, lang, sentence, verb, args) -> None:
    """A classifier can name a neighbouring intent; the sentence itself settles it."""
    house.hear("sonos.album.intent", said(sentence, lang=lang))
    request = house.router.last().data
    assert (request["verb"], request["args"]) == (verb, args)


def test_slots_from_the_pipeline_are_used_when_the_sentence_is_a_paraphrase(house) -> None:
    sentence = said("could you put on some songs by Zoé Bérubé in the cuisine for me",
                    artist="Zoé Bérubé", speaker="the cuisine")
    house.hear("sonos.artist.intent", sentence)
    assert house.router.last().data["args"] == play(CUISINE, "Zoé Bérubé", "artist")


@pytest.mark.parametrize(("lang", "sentence", "first", "second"), [
    ("en-US", "play the song Stand by Me in the kitchen",
     play(KITCHEN, "Stand", "track", artist="Me"), play(KITCHEN, "Stand by Me", "track")),
    ("fr-FR", "joue le morceau Clair de lune dans la cuisine",
     play(CUISINE, "Clair", "track", artist="lune"), play(CUISINE, "Clair de lune", "track")),
    ("fr-FR", "joue l'album Histoire de Melody Nelson depuis Deezer dans la cuisine",
     play(CUISINE, "Histoire", "album", artist="Melody Nelson", provider="Deezer"),
     play(CUISINE, "Histoire de Melody Nelson", "album", provider="Deezer")),
])
def test_a_title_that_holds_the_word_by_is_asked_for_whole_when_the_split_finds_nothing(
        house, lang, sentence, first, second) -> None:
    house.router.script = [
        answer("music_not_found", "error", "not_found", query=first["media"]["query"]),
        answer("music_playing", title=second["media"]["query"], player="Cuisine")]
    house.hear("sonos.track.intent", said(sentence, lang=lang))
    asked = house.router.requests
    assert [request.data["args"] for request in asked] == [first, second]
    assert len(house.spoken()) == 1 and second["media"]["query"] in house.spoken()[0]


def test_the_split_reading_is_kept_when_it_is_found(house) -> None:
    house.router.default = answer("music_playing_by", title="Formidable", artist="Stromae")
    house.hear("sonos.track.intent", said("joue la chanson Formidable de Stromae dans la cuisine",
                                          lang="fr-FR"))
    assert len(house.router.requests) == 1


def test_a_whole_title_that_is_not_found_either_is_said_once(house) -> None:
    house.router.default = answer("music_not_found", "error", "not_found")
    house.hear("sonos.track.intent", said("play the song Stand by Me in the kitchen"))
    assert [request.data["args"]["media"].get("artist") for request in house.router.requests] == ["Me", None]
    assert house.spoken() == ["I couldn't find the song Stand by Me."]


# -- the request builders themselves ---------------------------------------------------------

def test_names_are_cleaned_and_bounded() -> None:
    assert verbs.text("  Séjour \n d'en haut ", verbs.MAX_NAME) == "Séjour d'en haut"
    for bad in ("", "   ", "x" * (verbs.MAX_NAME + 1), "<speak>cuisine</speak>", None, 7):
        with pytest.raises(InvalidArgument):
            verbs.text(bad, verbs.MAX_NAME)


def test_a_query_or_a_service_too_long_for_the_contract_is_refused() -> None:
    with pytest.raises(InvalidArgument):
        verbs.play("x" * (verbs.MAX_QUERY + 1), "track")
    with pytest.raises(InvalidArgument):
        verbs.play("Formidable", "track", provider="s" * (verbs.MAX_PROVIDER + 1))
    with pytest.raises(InvalidArgument):
        verbs.play("Formidable", "symphony")


def test_volume_stays_inside_the_contract() -> None:
    assert verbs.volume(100, None).args == {"value": 100, "mode": "absolute"}
    assert verbs.volume(-100, None, relative=True).args == {"value": -100, "mode": "relative"}
    for bad in (101, -1, 40.5, True, "40"):
        with pytest.raises(InvalidArgument):
            verbs.volume(bad, None)
    with pytest.raises(InvalidArgument):
        verbs.volume(-101, None, relative=True)


def test_a_speech_level_goes_only_with_speech_on() -> None:
    assert verbs.home_theater("speech_on", "séjour", 3).args == {
        "target": SEJOUR, "value": "speech_on", "level": 3}
    for value, level in (("speech_off", 1), ("tv", 0), ("speech_on", 5), ("speech_on", -1)):
        with pytest.raises(InvalidArgument):
            verbs.home_theater(value, "séjour", level)


def test_which_verbs_change_something() -> None:
    assert {verb for verb, mutating in verbs.VERBS.items() if not mutating} == {
        "now_playing", "speaker_info", "targets", "sources", "sleep_timer_status", "queue_next_up",
        "battery"}


def test_a_title_for_the_queue_says_where_it_goes_and_its_kind_only_when_one_was_said() -> None:
    assert verbs.play("Formidable", None, "cuisine", enqueue="next").args == {
        "target": CUISINE, "media": {"query": "Formidable", "enqueue": "next"}}
    assert verbs.play("Rumours", "album", enqueue="add").args == {
        "media": {"query": "Rumours", "type": "album", "enqueue": "add"}}
    with pytest.raises(InvalidArgument):
        verbs.play("Formidable", None, enqueue="later")


def test_a_sleep_timer_stays_inside_the_contract() -> None:
    assert verbs.sleep_timer(0, None).args == {"minutes": 0}
    assert verbs.sleep_timer(1439, "séjour").args == {"target": SEJOUR, "minutes": 1439}
    for bad in (-1, 1440, 30.5, True, "30"):
        with pytest.raises(InvalidArgument):
            verbs.sleep_timer(bad, None)


def test_a_jump_stays_inside_the_contract() -> None:
    assert verbs.seek("forward", None).args == {"value": "forward"}
    assert verbs.seek("back", "séjour", 3600).args == {"target": SEJOUR, "value": "back", "seconds": 3600}
    assert verbs.seek("restart", None).args == {"value": "restart"}
    for value, seconds in (("forward", 0), ("back", 3601), ("forward", 1.5), ("forward", True),
                           ("restart", 30), ("sideways", 30)):
        with pytest.raises(InvalidArgument):
            verbs.seek(value, None, seconds)


def test_bass_and_treble_stay_inside_the_contract() -> None:
    assert verbs.tone("bass", -10, "séjour").args == {
        "target": SEJOUR, "setting": "bass", "value": -10, "mode": "absolute"}
    assert verbs.tone("treble", 2, None, relative=True).args == {
        "setting": "treble", "value": 2, "mode": "relative"}
    for setting, value in (("bass", 11), ("treble", -11), ("bass", 2.5), ("bass", True), ("mid", 0)):
        with pytest.raises(InvalidArgument):
            verbs.tone(setting, value, None)


def test_an_option_is_one_the_contract_knows() -> None:
    assert verbs.sound_option("crossfade", True).args == {"setting": "crossfade", "value": "on"}
    assert verbs.device_option("buttons", False, "séjour").args == {
        "target": SEJOUR, "setting": "buttons", "value": "off"}
    with pytest.raises(InvalidArgument):
        verbs.sound_option("status_light", True)
    with pytest.raises(InvalidArgument):
        verbs.device_option("loudness", True)


def test_a_transfer_and_a_line_in_name_their_other_room_in_the_contract_s_own_key() -> None:
    assert verbs.transfer("séjour", "cuisine").args == {"target": SEJOUR, "other": CUISINE}
    assert verbs.transfer().args == {}
    assert verbs.line_in("cuisine", "séjour").args == {"target": CUISINE, "from": SEJOUR}
    assert verbs.line_in("cuisine").named == ["cuisine"]
    assert verbs.line_in(None, "séjour").named == ["séjour"]
