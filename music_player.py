
import os
import re
import time
import pygame
import paho.mqtt.client as mqtt

from mutagen.mp3 import MP3


# ==================================================
# MQTT SETTINGS
# ==================================================

MQTT_SERVER = "broker.hivemq.com"
MQTT_PORT = 1883

BASE_TOPIC = "esp32music/demo-7f31"

COMMAND_TOPIC = BASE_TOPIC + "/command"
STATUS_TOPIC = BASE_TOPIC + "/status"
LYRICS_TOPIC = BASE_TOPIC + "/lyrics"
VOLUME_TOPIC = BASE_TOPIC + "/volume"
SONG_TOPIC = BASE_TOPIC + "/song"
PROGRESS_TOPIC = BASE_TOPIC + "/progress"
HEARTBEAT_TOPIC = BASE_TOPIC + "/heartbeat"

HEARTBEAT_TIMEOUT = 12.0

# ==================================================
# FILE LOCATIONS
# ==================================================

FOLDER = os.path.dirname(os.path.abspath(__file__))


# ==================================================
# PLAYLIST
# ==================================================

PLAYLIST = [
    {
        "name": "Aathikaalai Malai Thaane",
        "audio": "aathikaalai.mp3",
        "lyrics": "aathikaalai.lrc"
    },

    {
        "name": "Bodhai Kaname",
        "audio": "Bodhai-Kaname.mp3",
        "lyrics": "Bodhai-Kaname.lrc"
    },

    {
        "name": "Ordinary Person",
        "audio": "Ordinary Person.mp3",
        "lyrics": "Ordinary Person.lrc"
    }
]

current_song_index = 0


# ==================================================
# VERIFY FILES
# ==================================================

for song in PLAYLIST:

    audio_path = os.path.join(FOLDER, song["audio"])
    lyrics_path = os.path.join(FOLDER, song["lyrics"])

    if not os.path.isfile(audio_path):
        raise FileNotFoundError(
            f"Missing audio file: {audio_path}"
        )

    if not os.path.isfile(lyrics_path):
        raise FileNotFoundError(
            f"Missing lyrics file: {lyrics_path}"
        )

print("All playlist files found!")


# ==================================================
# LRC LYRICS LOADER
# ==================================================

def load_lyrics(filename):

    lyrics = []

    timestamp_pattern = re.compile(
        r"\[(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?\]"
    )

    with open(
        filename,
        "r",
        encoding="utf-8-sig"
    ) as file:

        for line in file:

            line = line.strip()

            matches = timestamp_pattern.findall(line)

            if not matches:
                continue

            lyric_text = timestamp_pattern.sub(
                "",
                line
            ).strip()

            if not lyric_text:
                continue

            for minutes, seconds, fraction in matches:

                timestamp = (
                    int(minutes) * 60 +
                    int(seconds)
                )

                if fraction:

                    timestamp += (
                        int(fraction) /
                        (10 ** len(fraction))
                    )

                lyrics.append(
                    (timestamp, lyric_text)
                )

    lyrics.sort(key=lambda item: item[0])

    if not lyrics:

        raise ValueError(
            f"No timestamped lyrics found: {filename}"
        )

    return lyrics


# ==================================================
# INITIALIZE PYGAME
# ==================================================

pygame.init()
pygame.mixer.init()

SONG_END_EVENT = pygame.USEREVENT + 1

pygame.mixer.music.set_endevent(SONG_END_EVENT)


# ==================================================
# PLAYER VARIABLES
# ==================================================

playing = False
paused = False

LYRICS = []

song_duration = 0.0

song_started_at = 0.0
elapsed_before_pause = 0.0

current_lyric_index = -1

song_end_handled = False

last_progress_publish = 0.0

esp32_online = False
last_heartbeat = 0.0


# ==================================================
# LOAD CURRENT SONG
# ==================================================

def load_current_song():

    global LYRICS
    global song_duration

    song = PLAYLIST[current_song_index]

    audio_path = os.path.join(
        FOLDER,
        song["audio"]
    )

    lyrics_path = os.path.join(
        FOLDER,
        song["lyrics"]
    )

    # Load audio
    pygame.mixer.music.load(audio_path)

    # Read actual MP3 duration using absolute path
    song_duration = MP3(audio_path).info.length

    # Load matching lyrics
    LYRICS = load_lyrics(lyrics_path)

    print("\n================================")
    print("SONG:", song["name"])
    print("DURATION:", round(song_duration, 2), "seconds")
    print("LYRICS:", len(LYRICS))
    print("================================")


# ==================================================
# MQTT PUBLISH FUNCTIONS
# ==================================================

def publish_status(client):

    if playing and paused:
        status = "PAUSED"

    elif playing:
        status = "PLAYING"

    else:
        status = "STOPPED"

    client.publish(
        STATUS_TOPIC,
        status,
        retain=True
    )

    print("Status:", status)


def publish_song_name(client):

    song_name = PLAYLIST[current_song_index]["name"]

    client.publish(
        SONG_TOPIC,
        song_name,
        retain=True
    )

    print("Current song:", song_name)


def publish_lyrics(client, lyric):

    client.publish(
        LYRICS_TOPIC,
        lyric,
        retain=True
    )

    print("Lyrics:", lyric)


def publish_progress(client, progress=None):

    if progress is None:
        progress = get_song_progress()

    progress = max(0, min(100, int(progress)))

    client.publish(
        PROGRESS_TOPIC,
        str(progress),
        retain=True
    )


def publish_player_state(client):

    publish_song_name(client)

    publish_status(client)

    publish_lyrics(
        client,
        "Press PLAY to start"
    )

    publish_progress(client, 0)


# ==================================================
# SONG TIMER
# ==================================================

def reset_song_timer():

    global song_started_at
    global elapsed_before_pause
    global current_lyric_index
    global last_progress_publish

    song_started_at = time.monotonic()

    elapsed_before_pause = 0.0

    current_lyric_index = -1

    last_progress_publish = 0.0


def get_elapsed_time():

    if paused:
        return elapsed_before_pause

    if not playing:
        return 0.0

    return max(
        0.0,
        time.monotonic() - song_started_at
    )


def get_song_progress():

    if song_duration <= 0:
        return 0

    elapsed = get_elapsed_time()

    progress = (
        elapsed / song_duration
    ) * 100

    return max(
        0,
        min(100, int(progress))
    )


# ==================================================
# STOP PLAYER
# ==================================================

def stop_player(client, reason):

    global playing
    global paused
    global song_end_handled

    print("\nSTOPPING PLAYER:", reason)

    pygame.mixer.music.stop()

    playing = False
    paused = False

    song_end_handled = True

    reset_song_timer()

    publish_progress(client, 0)

    publish_lyrics(
        client,
        "Press PLAY to start"
    )

    publish_status(client)


# ==================================================
# START SONG
# ==================================================

def start_song(client):

    global playing
    global paused
    global song_end_handled

    song = PLAYLIST[current_song_index]

    print("\nStarting:", song["name"])

    # Stop old playback and clear stale end events
    pygame.mixer.music.stop()

    pygame.event.clear(SONG_END_EVENT)

    # Load new song and matching lyrics
    load_current_song()

    # Reset timer before starting playback
    playing = False
    paused = False

    reset_song_timer()

    song_end_handled = False

    # Start actual MP3 playback
    pygame.mixer.music.play()

    song_started_at = time.monotonic()

    playing = True
    paused = False

    # Immediately update all displays
    publish_song_name(client)

    publish_lyrics(
        client,
        "Waiting for lyrics..."
    )

    publish_status(client)

    publish_progress(client, 0)

    print("NOW PLAYING:", song["name"])


# ==================================================
# NEXT SONG
# ==================================================

def next_song(client):

    global current_song_index

    current_song_index = (
        current_song_index + 1
    ) % len(PLAYLIST)

    print("\nNEXT SONG SELECTED")

    start_song(client)


# ==================================================
# UPDATE LYRICS
# ==================================================

def update_lyrics(client):

    global current_lyric_index

    if not playing or paused:
        return

    elapsed = get_elapsed_time()

    latest_index = -1

    for index, (timestamp, lyric) in enumerate(LYRICS):

        if elapsed >= timestamp:
            latest_index = index
        else:
            break

    if latest_index != current_lyric_index:

        current_lyric_index = latest_index

        if latest_index >= 0:

            lyric = LYRICS[latest_index][1]

            publish_lyrics(
                client,
                lyric
            )


# ==================================================
# SONG FINISHED HANDLER
# ==================================================

def handle_song_finished(client):

    global song_end_handled

    if not playing or paused or song_end_handled:
        return

    song_end_handled = True

    print("\nSONG FINISHED!")

    publish_progress(client, 100)

    # Move to next song automatically
    next_song(client)


# ==================================================
# HEARTBEAT HANDLER
# ==================================================

def handle_heartbeat_timeout(client):

    global esp32_online
    global last_heartbeat

    if not esp32_online:
        return

    elapsed = (
        time.monotonic() - last_heartbeat
    )

    if elapsed > HEARTBEAT_TIMEOUT:

        print(
            "\nESP32 HEARTBEAT TIMEOUT!"
        )

        esp32_online = False

        stop_player(
            client,
            "ESP32 connection lost"
        )


# ==================================================
# MQTT CALLBACK: CONNECT
# ==================================================

def on_connect(
    client,
    userdata,
    flags,
    reason_code,
    properties
):

    print(
        "\nMQTT CONNECTED:",
        reason_code
    )

    client.subscribe(COMMAND_TOPIC)
    client.subscribe(VOLUME_TOPIC)
    client.subscribe(HEARTBEAT_TOPIC)

    publish_player_state(client)


# ==================================================
# MQTT CALLBACK: MESSAGE
# ==================================================

def on_message(client, userdata, message):

    global playing
    global paused
    global elapsed_before_pause
    global song_started_at
    global esp32_online
    global last_heartbeat

    topic = message.topic

    payload = message.payload.decode(
        "utf-8",
        errors="replace"
    ).strip()

    # ----------------------------------------------
    # HEARTBEAT
    # ----------------------------------------------

    if topic == HEARTBEAT_TOPIC:

        heartbeat_status = payload.upper()

        if heartbeat_status == "ONLINE":

            esp32_online = True

            last_heartbeat = time.monotonic()

            print("ESP32 ONLINE")

        elif heartbeat_status == "OFFLINE":

            print(
                "\nESP32 OFFLINE MESSAGE RECEIVED!"
            )

            esp32_online = False

            stop_player(
                client,
                "ESP32 reported OFFLINE"
            )

        return

    # Ignore commands and volume while ESP32 is offline.
    if not esp32_online:
        return

    # ----------------------------------------------
    # VOLUME
    # ----------------------------------------------

    if topic == VOLUME_TOPIC:

        try:

            volume = int(payload)

            volume = max(
                0,
                min(100, volume)
            )

            pygame.mixer.music.set_volume(
                volume / 100.0
            )

            print(
                f"Volume changed: {volume}%"
            )

        except ValueError:

            print("Invalid volume received!")

        return

    # ----------------------------------------------
    # MUSIC COMMANDS
    # ----------------------------------------------

    if topic != COMMAND_TOPIC:
        return

    command = payload.upper()

    print(
        "\nCOMMAND RECEIVED:",
        command
    )

    # PLAY / RESUME
    if command == "PLAY":

        if playing and paused:

            pygame.mixer.music.unpause()

            song_started_at = (
                time.monotonic() -
                elapsed_before_pause
            )

            paused = False

            print("SONG RESUMED")

            publish_status(client)

        elif not playing:

            start_song(client)

    # PAUSE
    elif command == "PAUSE":

        if playing and not paused:

            elapsed_before_pause = get_elapsed_time()

            pygame.mixer.music.pause()

            paused = True

            print("SONG PAUSED")

            publish_status(client)

    # NEXT
    elif command == "NEXT":

        next_song(client)

    # STOP
    elif command == "STOP":

        stop_player(
            client,
            "STOP command received"
        )


# ==================================================
# MQTT CLIENT
# ==================================================

client = mqtt.Client(
    callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
    client_id="TamilPlayerPythonDemo"
)

client.on_connect = on_connect
client.on_message = on_message


# ==================================================
# MAIN PROGRAM
# ==================================================

try:

    print("\n================================")
    print("ESP32 TAMIL MUSIC PLAYER")
    print("================================")

    print("Connecting to MQTT...")

    client.connect(
        MQTT_SERVER,
        MQTT_PORT,
        60
    )

    print("Waiting for ESP32...")

    last_reconnect_attempt = 0.0

    while True:

        # ------------------------------------------
        # PROCESS MQTT NETWORK EVENTS
        # ------------------------------------------

        result = client.loop(timeout=0.05)

        # Reconnect Python if its broker connection fails.
        if result != mqtt.MQTT_ERR_SUCCESS:

            current_time = time.monotonic()

            if current_time - last_reconnect_attempt >= 3:

                last_reconnect_attempt = current_time

                print("Python MQTT connection lost. Reconnecting...")

                try:

                    client.reconnect()

                except (
                    OSError,
                    mqtt.MQTTException
                ) as error:

                    print(
                        "MQTT reconnect failed:",
                        error
                    )

        # ------------------------------------------
        # ESP32 HEARTBEAT MONITORING
        # ------------------------------------------

        handle_heartbeat_timeout(client)

        # ------------------------------------------
        # UPDATE LYRICS
        # ------------------------------------------

        if playing and not paused:

            update_lyrics(client)

        # ------------------------------------------
        # PROCESS PYGAME SONG-END EVENTS
        # ------------------------------------------

        for event in pygame.event.get():

            if (
                event.type == SONG_END_EVENT
                and playing
                and not paused
            ):

                handle_song_finished(client)

        # ------------------------------------------
        # FALLBACK SONG-END CHECK
        # ------------------------------------------

        if (
            playing
            and not paused
            and song_duration > 0
        ):

            elapsed = get_elapsed_time()

            if (
                elapsed >= song_duration - 0.3
                and not pygame.mixer.music.get_busy()
            ):

                handle_song_finished(client)

        # ------------------------------------------
        # UPDATE PROGRESS EVERY 500 ms
        # ------------------------------------------

        if playing and not paused:

            current_time = time.monotonic()

            if (
                current_time - last_progress_publish
                >= 0.5
            ):

                publish_progress(client)

                last_progress_publish = current_time

        # Keep the main loop responsive
        time.sleep(0.02)


except KeyboardInterrupt:

    print("\nMusic player stopped by user.")


except Exception as error:

    print("\nUNEXPECTED ERROR:")
    print(error)

    raise


finally:

    print("\nClosing music player...")

    try:
        pygame.mixer.music.stop()
    except pygame.error:
        pass

    try:
        client.disconnect()
    except Exception:
        pass

    pygame.quit()

    print("PROGRAM CLOSED")
