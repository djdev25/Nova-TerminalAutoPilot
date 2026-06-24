import os
import sys
import time

# Import core planner
from planner import PlannerAgent
from llm_client import LLMClient

# Attempt voice libraries import with graceful fallback
VOICE_READY = False
try:
    import speech_recognition as sr
    import pyttsx3
    VOICE_READY = True
except ImportError:
    pass

class VoiceAssistant:
    """
    Voice Assistant wrapper for Nova.
    Converts spoken goals to text, drives the planner, and speaks progress reports aloud.
    """
    def __init__(self):
        self.engine = None
        if VOICE_READY:
            try:
                self.engine = pyttsx3.init()
                # Adjust voice rate (speed)
                self.engine.setProperty('rate', 180)
            except Exception:
                self.engine = None

    def speak(self, text: str):
        """
        Speaks text out loud.
        """
        print(f"[Voice Output] {text}")
        if self.engine:
            try:
                self.engine.say(text)
                self.engine.runAndWait()
            except Exception:
                pass

    def listen_for_goal(self) -> str:
        """
        Listens to microphone input and converts it to text.
        """
        if not VOICE_READY or not self.engine:
            print("\n[!] Voice recognition libraries or audio devices are not fully configured.")
            print("    Please install SpeechRecognition, pyttsx3, and PyAudio:")
            print("    $ pip install SpeechRecognition pyttsx3 pyaudio")
            print("    Falling back to keyboard text entry.")
            return input("\nEnter Goal Objective: ").strip()

        recognizer = sr.Recognizer()
        with sr.Microphone() as source:
            self.speak("Nova ready. Please speak your goal.")
            print("[*] Listening (speak now)...")
            try:
                recognizer.adjust_for_ambient_noise(source, duration=1)
                audio = recognizer.listen(source, timeout=8, phrase_time_limit=8)
                print("[*] Processing speech...")
                goal = recognizer.recognize_google(audio)
                self.speak(f"I heard: {goal}")
                return goal
            except sr.WaitTimeoutError:
                self.speak("Listening timed out. Falling back to keyboard input.")
                return input("\nEnter Goal Objective: ").strip()
            except sr.UnknownValueError:
                self.speak("Sorry, I could not understand the audio. Please type your goal.")
                return input("\nEnter Goal Objective: ").strip()
            except Exception as e:
                self.speak(f"Audio error: {str(e)}. Please type your goal.")
                return input("\nEnter Goal Objective: ").strip()

def run_voice_autopilot():
    assistant = VoiceAssistant()
    
    # Get user goal via voice
    user_goal = assistant.listen_for_goal()
    if not user_goal:
        print("[!] Goal cannot be empty.")
        return
        
    llm = LLMClient()
    if not llm.gemini_key and not llm.openai_key:
        assistant.speak("No API keys found. Enabling dry-run mode.")
        dry_run = True
    else:
        dry_run = False

    planner = PlannerAgent(llm_client=llm, dry_run=dry_run, interactive=False)
    
    # Custom voice callback to announce key updates aloud
    def voice_callback(agent: str, status: str, message: str, data=None):
        # Print status to screen
        color = "blue"
        if status == "success": color = "green"
        if status == "failed": color = "red"
        if status == "pending": color = "yellow"
        print(f"\033[94m[{agent.upper()} - {status.upper()}]\033[0m {message}")

        # Speak high-level updates
        if agent == "goal_agent" and status == "success":
            assistant.speak("Plan formulated. Beginning execution.")
        elif agent == "planner" and status == "running" and message.startswith("Task"):
            # e.g., "Task 1/4: Create Directory"
            assistant.speak(message)
        elif agent == "safety" and status == "failed":
            assistant.speak("Warning! Command blocked by safety policies.")
        elif agent == "recovery" and status == "running":
            assistant.speak("Error detected. Attempting self-healing recovery.")
        elif agent == "recovery" and status == "success":
            assistant.speak("Environment healed successfully.")
        elif agent == "planner" and status == "success" and "completed" in message:
            assistant.speak("Goal achieved successfully.")
        elif agent == "planner" and status == "failed":
            assistant.speak("Execution failed.")

    planner.set_callback(voice_callback)
    
    # Run the plan
    planner.execute_plan(user_goal)

if __name__ == "__main__":
    run_voice_autopilot()
