🎵 ESP32 Tamil Music Player with Dual OLED Display

📌 Project Overview

The ESP32 Tamil Music Player is a hybrid Embedded Systems and IoT project that combines ESP32-based simulated software control with Python-based audio playback.
The system uses two OLED displays to display song information, playback status, progress and synchronized lyrics. User interactions are handled through push buttons and a potentiometer.MQTT communication connects the ESP32 simulation with a Python application running on a computer.

🎯 Project Objectives

- To develop an interactive music player using ESP32.
- To display song information and lyrics using two OLED displays.
- To implement music playback controls using push buttons.
- To control audio volume using a potentiometer.
- To establish communication between ESP32 and Python using MQTT.
- To synchronize lyrics with audio playback.

🛠️ Hardware Components

Component          |   Purpose
ESP32 DevKit       |  Main microcontroller
2 × OLED (SSD1306) |  Song information and                                      
                       lyrics display 
Push Buttons       |  Play/Pause and Next controls
Potentiometer      |  Volume adjustment
Computer/Laptop    |  Python-based audio playback

💻 Software and Technologies

- Arduino C/C++
- Python
- Wokwi Simulator
- MQTT Protocol
- Pygame
- Paho MQTT
- Mutagen
- Adafruit SSD1306 Library
- Adafruit GFX Library

⚙️ Key Features

1. Dual OLED Display: Displays song information and lyrics separately.
2. Play/Pause Control: Controls audio playback using a push button.
3. Next Song Selection: Switches between songs.
4. Volume Control: Adjusts audio volume using a potentiometer.
5. Lyrics Synchronization: Displays lyrics according to playback time.
6. MQTT Communication: Exchanges control commands and playback information between ESP32 and Python.
7. Playback Status: Displays the current playback status and progress.

🔄 Working Principle

The ESP32 acts as the main controller for user inputs and OLED display updates.

1. The ESP32 connects to Wi-Fi and establishes MQTT communication.
2. The push buttons detect user commands such as Play/Pause and Next.
3. The potentiometer provides analog input for volume adjustment.
4. The ESP32 publishes control commands and volume information through MQTT.
5. The Python application receives these commands and manages audio playback.
6. Python publishes song information, playback status, progress and synchronized lyrics.
7. The ESP32 receives the information and updates both OLED displays.

🏗️ System Architecture

       USER INPUT
           |
    ESP32 CONTROLLER
           |
      Wi-Fi / MQTT
           |
    PYTHON APPLICATION
           |
     AUDIO PLAYBACK
           |
      MQTT STATUS
           |
    ESP32 OLED DISPLAYS
       /         \
  SONG INFO     LYRICS

📂 Project Structure

ESP32-Tamil-Music-Player/

│

├── sketch.ino

├── diagram.json

├── libraries.txt

├── music_player.py

├── requirements.txt

├── wokwi-project.txt

├── README.md

│

└── images/
   
    ├── circuit.png
    
    ├── song-display.png
    
    ├── lyrics-display.png
    
    └── volume-control.png

🚀 How to Run the Project

1. ESP32 Simulation

- Open the Wokwi project.
- Start the ESP32 simulation.
- Verify Wi-Fi and MQTT connectivity.

2. Python Application

Install the required Python packages:

pip install -r requirements.txt

- Configure the MQTT broker and topic settings.
- Place legally obtained audio files in the appropriate local project directory.
- Configure corresponding lyric files if required.
- Run the Python application:

python music_player.py

3. Test the Features

- Test Play/Pause functionality.
- Test Next Song selection.
- Adjust the potentiometer to control volume.
- Verify song information on the first OLED.
- Verify synchronized lyrics on the second OLED.

🔮 Future Enhancements

- Physical hardware implementation.
- Improved user interface.
- Additional playback controls.
- Wireless mobile application integration.
- Enhanced audio management.

👩‍💻 Project Domain

Embedded Systems | Internet of Things (IoT) | Python | MQTT

📌 Project Status

Simulation and software implementation
