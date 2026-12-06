import os
import shutil
import customtkinter as ctk
from pathlib import Path
from tkinter import filedialog
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import json
import ctypes
from uuid import UUID
#++++++++++
#utils

SETTINGS_FILE = "settings.json"
settingschanged = False
def get_default_settings():
    """Default folder settings using known Windows locations or empty strings."""
    return {
        "watch_path": os.path.join(os.environ['USERPROFILE'], 'Downloads'),
        "image_path": os.path.join(os.environ['USERPROFILE'], 'Pictures'),
        "video_path": os.path.join(os.environ['USERPROFILE'], 'Videos'),
        "document_path": os.path.join(os.environ['USERPROFILE'], 'Documents'),
        "audio_path": os.path.join(os.environ['USERPROFILE'], 'Music'),
        "archive_path": "",
        "setup_path": "",
        "misc_path": "",
    }

def load_settings():
    """Load settings from the JSON file or return defaults."""
    global settingschanged
    try:
        if (not settingschanged):
            return get_default_settings()
            settingschanged = True
        else:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return get_default_settings()

def save_settings(settings):
    """Save the current settings to the JSON file."""
    global settingschanged
    settingschanged = True
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=4)
    

def get_file_type(file_path):
    """Returns the file category based on its extension."""
    ext = os.path.splitext(file_path)[1].lower()
    name = os.path.basename(file_path).lower()

    if ext in [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff", ".webp", ".jfif"]:
        return "image"
    elif ext in [".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv"]:
        return "video"
    elif ext in [".pdf", ".doc", ".docx", ".txt", ".ppt", ".pptx", ".xls", ".xlsx"]:
        return "document"
    elif ext in [".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a"]:
        return "audio"
    elif ext in [".zip", ".rar", ".7z", ".tar", ".gz"]:
        return "archive"
    elif (ext in [".exe"] and "setup" in name) or (ext in [".msi"]) or ("install" in name and ext in [".exe", ".msi"]):
        return "setup"
    else:
        return "misc"


#[======]

class SettingsWindow(ctk.CTkToplevel):
    def __init__(self, master, current_settings, on_save_callback=None):
        super().__init__(master)
        self.title("⚙ Settings")
        self.geometry("520x480")
        self.settings = current_settings
        self.on_save_callback = on_save_callback
        self.entries = {}

        # Main layout
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # Scrollable frame for settings
        scroll_frame = ctk.CTkScrollableFrame(self)
        scroll_frame.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="nsew")

        row = 0
        for key, value in self.settings.items():
            label = ctk.CTkLabel(scroll_frame, text=f"{key.replace('_', ' ').title()}:")
            label.grid(row=row, column=0, padx=10, pady=8, sticky="e")

            entry = ctk.CTkEntry(scroll_frame, width=300)
            entry.insert(0, value)
            entry.grid(row=row, column=1, padx=10, pady=8, sticky="w")

            browse_btn = ctk.CTkButton(
                scroll_frame, text="📁", width=30, height=28,
                command=lambda k=key, e=entry: self.browse_folder(k, e)
            )
            browse_btn.grid(row=row, column=2, padx=(0, 10), pady=8)

            self.entries[key] = entry
            row += 1

        # Save button at bottom
        save_btn = ctk.CTkButton(
            self, text="💾 Save Settings", width=180, height=40,
            command=self.save
        )
        save_btn.grid(row=1, column=0, pady=(0, 20))

    def browse_folder(self, key, entry_widget):
        folder = filedialog.askdirectory()
        if folder:
            entry_widget.delete(0, "end")
            entry_widget.insert(0, folder)

    def save(self):
        for key, entry in self.entries.items():
            self.settings[key] = entry.get()
        save_settings(self.settings)
        if self.on_save_callback:
            self.on_save_callback(self.settings)
        self.destroy()


# ----- FileOrganizerApp.py -----

ctk.set_appearance_mode("dark")  # "light", "dark", "system"
ctk.set_default_color_theme("blue")  # You can try "green", "dark-blue", etc.

def shorten_path(path, max_length=100):
    return path if len(path) <= max_length else "..." + path[-(max_length - 3):]

def get_download_folder():
    if os.name == 'nt':
        from ctypes import windll, create_unicode_buffer
        CSIDL_PERSONAL = 5
        buffer = create_unicode_buffer(512)
        windll.shell32.SHGetSpecialFolderPathW(None, buffer, CSIDL_PERSONAL, 0)
        return str(Path(buffer.value) / 'Downloads')
    else:
        return str(Path.home() / 'Downloads')

class FileMoverHandler(FileSystemEventHandler):
    def __init__(self, settings, log_callback):
        self.settings = settings
        self.log_callback = log_callback

    def on_created(self, event):
        if event.is_directory:
            return
        src_path = event.src_path
        file_type = get_file_type(src_path)
        dest_folder = self.settings.get(f"{file_type}_path")
        self.log_callback(f"📥 Detected: {os.path.basename(src_path)}")

        if dest_folder:
            try:
                os.makedirs(dest_folder, exist_ok=True)
                dest_path = os.path.join(dest_folder, os.path.basename(src_path))
                if os.path.exists(dest_path):
                    self.log_callback(f"⚠️ Already exists: {dest_path}")
                    return
                shutil.move(src_path, dest_path)
                self.log_callback(f"✅ Moved to {file_type.upper()} folder: {dest_path}")
            except Exception as e:
                self.log_callback(f"❌ Error: {e}")

    def organize_existing_files(self, watch_path):
        for file_path in Path(watch_path).iterdir():
            if file_path.is_file():
                event = type('event', (object,), {})()
                event.src_path = str(file_path)
                event.is_directory = False
                self.on_created(event)

class FileOrganizerApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("ORGO")
        self.geometry("750x460")
        self.settings = load_settings()
        self.is_running = False
        self.observer = None

        # Layout container
        self.container = ctk.CTkFrame(self, corner_radius=20)
        self.container.pack(expand=True, fill="both", padx=20, pady=20)

        # Title
        self.title_label = ctk.CTkLabel(
            self.container, text="ORGO - Auto File Organizer", font=ctk.CTkFont(size=24, weight="bold")
        )
        self.title_label.pack(pady=(20, 10))

        # Start/Stop button
        self.start_button = ctk.CTkButton(
            self.container,
            text="▶ Start",
            command=self.toggle_watching,
            fg_color="#00cc66",
            hover_color="#00994d",
            font=ctk.CTkFont(size=16, weight="bold"),
            width=160,
            height=50,
            corner_radius=10,
        )
        self.start_button.pack(pady=(10, 15))

        # Log box
        self.log_box = ctk.CTkTextbox(
            self.container, width=650, height=200, corner_radius=10, font=("Consolas", 12)
        )
        self.log_box.pack(pady=(10, 10))
        self.log_box.configure(state="disabled")


        # Settings button
        self.settings_button = ctk.CTkButton(
            self.container,
            text="⚙ Settings",
            command=self.change_settings,
            font=ctk.CTkFont(size=14),
            fg_color="#333333",
            hover_color="#444444",
            width=180,
            height=40,
        )
        self.settings_button.pack(pady=(5, 20))

    def log_message(self, message):
        shortened = shorten_path(message)
        self.log_box.configure(state="normal")
        self.log_box.insert("end", shortened + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def toggle_watching(self):
        if not self.is_running:
            self.start_button.configure(text="⏹ Stop", fg_color="#cc0000", hover_color="#990000")
            self.start_watching()
        else:
            self.stop_watching()
            self.start_button.configure(text="▶ Start", fg_color="#00cc66", hover_color="#00994d")

    def start_watching(self):
        self.is_running = True
        watch_path = self.settings.get("watch_path") or get_download_folder()
        self.event_handler = FileMoverHandler(self.settings, self.log_message)
        self.observer = Observer()
        self.observer.schedule(self.event_handler, watch_path, recursive=False)
        self.observer.start()
        self.log_message(f"👁 Watching folder: {watch_path}")
        self.event_handler.organize_existing_files(watch_path)

    def stop_watching(self):
        if self.observer:
            self.observer.stop()
            self.observer.join()
            self.observer = None
        self.is_running = False
        self.log_message("⏹ Stopped watching.")

    def change_settings(self):
        SettingsWindow(self, self.settings, on_save_callback=self.on_settings_saved)

    def on_settings_saved(self, new_settings):
        self.settings = new_settings
        self.log_message("✅ Settings updated.")


if __name__ == "__main__":
    app = FileOrganizerApp()
    app.mainloop()

