
#include <WiFi.h>
#include <PubSubClient.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

// ==================================================
// DISPLAY SETTINGS
// ==================================================

#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64

#define OLED1_ADDRESS 0x3C
#define OLED2_ADDRESS 0x3D

Adafruit_SSD1306 display1(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, -1);
Adafruit_SSD1306 display2(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, -1);

// ==================================================
// HARDWARE PINS
// ==================================================

#define PLAY_BUTTON 18
#define NEXT_BUTTON 19
#define POT_PIN 34

// ==================================================
// WIFI SETTINGS
// ==================================================

const char* WIFI_SSID = "Wokwi-GUEST";
const char* WIFI_PASS = "";

// ==================================================
// MQTT SETTINGS
// IMPORTANT: Python and ESP32 must use the same topic.
// ==================================================

const char* MQTT_SERVER = "broker.hivemq.com";
const int MQTT_PORT = 1883;

const char* BASE_TOPIC = "esp32music/demo-7f31";

String commandTopic  = String(BASE_TOPIC) + "/command";
String statusTopic   = String(BASE_TOPIC) + "/status";
String lyricsTopic   = String(BASE_TOPIC) + "/lyrics";
String volumeTopic   = String(BASE_TOPIC) + "/volume";
String songTopic     = String(BASE_TOPIC) + "/song";
String progressTopic = String(BASE_TOPIC) + "/progress";
String heartbeatTopic = String(BASE_TOPIC) + "/heartbeat";

// ==================================================
// MQTT OBJECTS
// ==================================================

WiFiClient wifiClient;
PubSubClient mqtt(wifiClient);

// ==================================================
// PLAYER VARIABLES
// ==================================================

bool isPlaying = false;

String playerStatus = "STARTING";
String currentSong = "Waiting for Python";
String currentLyrics = "Waiting for lyrics...";

int songProgress = 0;

bool previousPlay = HIGH;
bool previousNext = HIGH;

unsigned long lastPlayTime = 0;
unsigned long lastNextTime = 0;

unsigned long lastWiFiAttempt = 0;
unsigned long lastMQTTAttempt = 0;
unsigned long lastHeartbeat = 0;
unsigned long lastPotReadTime = 0;

int lastPublishedVolume = -1;

// ==================================================
// FUNCTION DECLARATIONS
// ==================================================

void showSongDisplay();
void showLyricsDisplay();
void drawProgressBar();
void mqttCallback(char* topic, byte* payload, unsigned int length);
bool connectWiFi();
bool reconnectMQTT();
void sendCommand(const char* command);
void readPotentiometer();

// ==================================================
// OLED 1 - SONG INFORMATION
// ==================================================

void drawProgressBar() {

    const int barX = 4;
    const int barY = 53;
    const int barWidth = 120;
    const int barHeight = 7;

    songProgress = constrain(songProgress, 0, 100);

    int filledWidth = ((barWidth - 2) * songProgress) / 100;

    display1.drawRect(
        barX,
        barY,
        barWidth,
        barHeight,
        SSD1306_WHITE
    );

    if (filledWidth > 0) {
        display1.fillRect(
            barX + 1,
            barY + 1,
            filledWidth,
            barHeight - 2,
            SSD1306_WHITE
        );
    }
}

void showSongDisplay() {

    display1.clearDisplay();

    display1.setTextColor(SSD1306_WHITE);
    display1.setTextSize(1);
    display1.setTextWrap(true);

    display1.setCursor(0, 0);
    display1.println("TAMIL MUSIC PLAYER");

    display1.drawLine(0, 11, 127, 11, SSD1306_WHITE);

    display1.setCursor(0, 16);
    display1.println(currentSong);

    display1.setTextWrap(false);

    display1.setCursor(0, 39);
    display1.print("STATUS: ");
    display1.println(playerStatus);

    drawProgressBar();

    display1.display();
}

// ==================================================
// OLED 2 - LYRICS
// ==================================================

void showLyricsDisplay() {

    display2.clearDisplay();

    display2.setTextColor(SSD1306_WHITE);
    display2.setTextSize(1);
    display2.setTextWrap(true);

    display2.setCursor(0, 0);
    display2.println("SONG LYRICS");

    display2.drawLine(0, 11, 127, 11, SSD1306_WHITE);

    display2.setCursor(0, 18);
    display2.println(currentLyrics);

    display2.display();
}

// ==================================================
// MQTT CALLBACK
// ==================================================

void mqttCallback(
    char* topic,
    byte* payload,
    unsigned int length
) {

    String receivedTopic = String(topic);
    String message = "";

    for (unsigned int i = 0; i < length; i++) {
        message += (char)payload[i];
    }

    message.trim();

    // STATUS
    if (receivedTopic == statusTopic) {

        playerStatus = message;

        isPlaying = (message == "PLAYING");

        Serial.print("Python status: ");
        Serial.println(playerStatus);

        showSongDisplay();
    }

    // LYRICS
    else if (receivedTopic == lyricsTopic) {

        currentLyrics = message;

        Serial.print("Lyrics: ");
        Serial.println(currentLyrics);

        showLyricsDisplay();
    }

    // SONG NAME
    else if (receivedTopic == songTopic) {

        currentSong = message;

        Serial.print("Song: ");
        Serial.println(currentSong);

        showSongDisplay();
    }

    // PROGRESS
    else if (receivedTopic == progressTopic) {

        int receivedProgress = message.toInt();

        songProgress = constrain(receivedProgress, 0, 100);

        showSongDisplay();
    }
}

// ==================================================
// WIFI CONNECTION
// ==================================================

bool connectWiFi() {

    Serial.println("Connecting to Wokwi WiFi...");

    WiFi.mode(WIFI_STA);

    WiFi.begin(WIFI_SSID, WIFI_PASS, 6);

    unsigned long startTime = millis();

    while (
        WiFi.status() != WL_CONNECTED &&
        millis() - startTime < 30000
    ) {

        delay(500);
        Serial.print(".");
    }

    Serial.println();

    if (WiFi.status() == WL_CONNECTED) {

        Serial.println("WIFI CONNECTED!");

        Serial.print("IP ADDRESS: ");
        Serial.println(WiFi.localIP());

        return true;
    }

    Serial.println("WIFI CONNECTION FAILED!");

    return false;
}

// ==================================================
// MQTT CONNECTION WITH LAST WILL
// ==================================================

bool reconnectMQTT() {

    Serial.println("Connecting to MQTT...");

    bool connected = mqtt.connect(
        "ESP32TamilPlayerDemo",
        heartbeatTopic.c_str(),
        0,
        true,
        "OFFLINE"
    );

    if (connected) {

        Serial.println("MQTT CONNECTED!");

        // Publish retained ONLINE state.
        mqtt.publish(
            heartbeatTopic.c_str(),
            "ONLINE",
            true
        );

        mqtt.subscribe(statusTopic.c_str());
        mqtt.subscribe(lyricsTopic.c_str());
        mqtt.subscribe(songTopic.c_str());
        mqtt.subscribe(progressTopic.c_str());

        playerStatus = "WAIT PYTHON";

        showSongDisplay();

        lastHeartbeat = millis();
        lastPublishedVolume = -1;

        Serial.println("MQTT SUBSCRIPTIONS READY!");

        return true;
    }

    Serial.print("MQTT CONNECTION FAILED: ");
    Serial.println(mqtt.state());

    return false;
}

// ==================================================
// SEND COMMAND
// ==================================================

void sendCommand(const char* command) {

    if (mqtt.connected()) {

        bool result = mqtt.publish(
            commandTopic.c_str(),
            command
        );

        if (result) {

            Serial.print("Command sent: ");
            Serial.println(command);

        } else {

            Serial.println("Command publish failed!");
        }
    }

    else {

        Serial.println("MQTT NOT CONNECTED!");

        playerStatus = "MQTT OFFLINE";

        showSongDisplay();
    }
}

// ==================================================
// POTENTIOMETER VOLUME CONTROL
// ==================================================

void readPotentiometer() {

    if (millis() - lastPotReadTime < 150) {
        return;
    }

    lastPotReadTime = millis();

    int potValue = analogRead(POT_PIN);

    int volume = map(
        potValue,
        0,
        4095,
        0,
        100
    );

    volume = constrain(volume, 0, 100);

    if (
        lastPublishedVolume == -1 ||
        abs(volume - lastPublishedVolume) >= 2
    ) {

        if (mqtt.connected()) {

            String volumeMessage = String(volume);

            if (
                mqtt.publish(
                    volumeTopic.c_str(),
                    volumeMessage.c_str()
                )
            ) {

                lastPublishedVolume = volume;

                Serial.print("Volume: ");
                Serial.print(volume);
                Serial.println("%");
            }
        }
    }
}

// ==================================================
// SETUP
// ==================================================

void setup() {

    Serial.begin(115200);

    pinMode(PLAY_BUTTON, INPUT_PULLUP);
    pinMode(NEXT_BUTTON, INPUT_PULLUP);

    analogReadResolution(12);

    Wire.begin(21, 22);

    // OLED 1
    if (
        !display1.begin(
            SSD1306_SWITCHCAPVCC,
            OLED1_ADDRESS
        )
    ) {

        Serial.println("OLED 1 FAILED!");

        while (true) {
            delay(1000);
        }
    }

    // OLED 2
    if (
        !display2.begin(
            SSD1306_SWITCHCAPVCC,
            OLED2_ADDRESS
        )
    ) {

        Serial.println("OLED 2 FAILED!");

        while (true) {
            delay(1000);
        }
    }

    Serial.println("BOTH OLEDs INITIALIZED!");

    showSongDisplay();
    showLyricsDisplay();

    // MQTT configuration
    mqtt.setServer(MQTT_SERVER, MQTT_PORT);
    mqtt.setCallback(mqttCallback);
    mqtt.setKeepAlive(30);
    mqtt.setBufferSize(512);

    // WiFi
    if (connectWiFi()) {
        reconnectMQTT();
    }
}

// ==================================================
// MAIN LOOP
// ==================================================

void loop() {

    // 1. WIFI RECONNECTION

    if (WiFi.status() != WL_CONNECTED) {

        if (millis() - lastWiFiAttempt >= 5000) {

            lastWiFiAttempt = millis();

            playerStatus = "WIFI LOST";

            showSongDisplay();

            connectWiFi();
        }

        return;
    }

    // 2. MQTT RECONNECTION

    if (!mqtt.connected()) {

        if (millis() - lastMQTTAttempt >= 3000) {

            lastMQTTAttempt = millis();

            reconnectMQTT();
        }
    }

    else {

        mqtt.loop();

        // Non-retained periodic heartbeat
        if (millis() - lastHeartbeat >= 1000) {

            mqtt.publish(
                heartbeatTopic.c_str(),
                "ONLINE"
            );

            lastHeartbeat = millis();
        }
    }

    // 3. POTENTIOMETER
    readPotentiometer();

    // 4. PLAY / PAUSE BUTTON

    bool playReading = digitalRead(PLAY_BUTTON);

    if (
        playReading == LOW &&
        previousPlay == HIGH &&
        millis() - lastPlayTime >= 250
    ) {

        lastPlayTime = millis();

        if (isPlaying) {
            sendCommand("PAUSE");
        }

        else {
            sendCommand("PLAY");
        }
    }

    previousPlay = playReading;

    // 5. NEXT BUTTON

    bool nextReading = digitalRead(NEXT_BUTTON);

    if (
        nextReading == LOW &&
        previousNext == HIGH &&
        millis() - lastNextTime >= 250
    ) {

        lastNextTime = millis();

        sendCommand("NEXT");
    }

    previousNext = nextReading;
}
