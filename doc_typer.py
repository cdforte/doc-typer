"""
Doc Typer

A desktop application that simulates typing text into any active window
at a configurable speed.

Features:
- Adjustable WPM range for dynamic typing speed
- Letter-by-letter typing simulation
- Countdown timer for switching focus
- Stop functionality and fail-safe abort

Usage:
1. Paste text into the input box
2. Set desired WPM range and countdown
3. Click "Start Typing" and switch to target window

Author: cdforte
"""

import random
import threading
import time
import tkinter as tk
from tkinter import messagebox, scrolledtext

import pyautogui


class DocTyperApp:
    """Main application window and typing logic."""

    def __init__(self, root: tk.Tk) -> None:
        """Initialize the app window, state, and PyAutoGUI settings."""
        self.root = root
        self.root.title("Doc Typer")
        self.root.geometry("760x620")

        # Track whether the user has requested the typing process to stop.
        self.stop_requested = False

        # Store the worker thread so we can prevent multiple runs at once.
        self.worker_thread = None

        # PyAutoGUI safety settings:
        # Moving the mouse to the top-left corner will abort the program.
        pyautogui.FAILSAFE = True
        pyautogui.PAUSE = 0

        self._build_ui()

    def _build_ui(self) -> None:
        """Create and lay out all interface elements."""
        container = tk.Frame(self.root, padx=12, pady=12)
        container.pack(fill="both", expand=True)

        instructions = (
            "Paste your essay below, choose a typing speed, then click Start.\n"
            "After you click Start, switch to your Google Doc during the countdown.\n"
            "Emergency stop: move your mouse to the TOP-LEFT corner of the screen."
        )
        tk.Label(
            container,
            text=instructions,
            justify="left",
            anchor="w"
        ).pack(fill="x", pady=(0, 10))

        # Text input area for the essay/content to be typed.
        text_frame = tk.Frame(container)
        text_frame.pack(fill="both", expand=True)

        tk.Label(text_frame, text="Essay text:").pack(anchor="w")
        self.text_box = scrolledtext.ScrolledText(
            text_frame,
            wrap="word",
            height=20,
            font=("Segoe UI", 10)
        )
        self.text_box.pack(fill="both", expand=True, pady=(4, 10))

        # Update the word count whenever the text changes.
        self.text_box.bind("<KeyRelease>", self.update_word_count)

        # Control section for WPM range, countdown, and delay settings.
        controls = tk.Frame(container)
        controls.pack(fill="x", pady=4)

        tk.Label(controls, text="WPM range (min-max):").grid(row=0, column=0, sticky="w")

        self.wpm_min_var = tk.StringVar(value="40")
        self.wpm_max_var = tk.StringVar(value="55")

        wpm_range_frame = tk.Frame(controls)
        wpm_range_frame.grid(row=0, column=1, padx=(8, 20), sticky="w")

        tk.Entry(wpm_range_frame, textvariable=self.wpm_min_var, width=6).pack(side="left")
        tk.Label(wpm_range_frame, text=" to ").pack(side="left")
        tk.Entry(wpm_range_frame, textvariable=self.wpm_max_var, width=6).pack(side="left")

        tk.Label(controls, text="Countdown (seconds):").grid(row=0, column=2, sticky="w")
        self.countdown_var = tk.StringVar(value="5")
        tk.Entry(
            controls,
            textvariable=self.countdown_var,
            width=10
        ).grid(row=0, column=3, padx=(8, 20), sticky="w")

        tk.Label(
            controls,
            text="Extra delay between words (sec):"
        ).grid(row=1, column=0, sticky="w", pady=(10, 0))

        self.extra_delay_var = tk.StringVar(value="0.00")
        tk.Entry(
            controls,
            textvariable=self.extra_delay_var,
            width=10
        ).grid(row=1, column=1, padx=(8, 20), sticky="w", pady=(10, 0))

        # Live word count display.
        self.word_count_label = tk.Label(controls, text="Words: 0")
        self.word_count_label.grid(row=1, column=2, columnspan=2, sticky="w", pady=(10, 0))

        # Buttons for start, stop, and clear actions.
        buttons = tk.Frame(container)
        buttons.pack(fill="x", pady=(14, 0))

        self.start_button = tk.Button(
            buttons,
            text="Start Typing",
            command=self.start_typing,
            width=16
        )
        self.start_button.pack(side="left")

        self.stop_button = tk.Button(
            buttons,
            text="Stop",
            command=self.request_stop,
            width=10,
            state="disabled"
        )
        self.stop_button.pack(side="left", padx=(10, 0))

        self.clear_button = tk.Button(
            buttons,
            text="Clear Text",
            command=self.clear_text,
            width=10
        )
        self.clear_button.pack(side="left", padx=(10, 0))

        # Status line at the bottom of the window.
        self.status_var = tk.StringVar(value="Ready")
        status = tk.Label(container, textvariable=self.status_var, anchor="w")
        status.pack(fill="x", pady=(14, 0))

    def update_word_count(self, event=None) -> None:
        """Count the words in the text box and update the label."""
        content = self.text_box.get("1.0", "end").strip()
        count = len(content.split()) if content else 0
        self.word_count_label.config(text=f"Words: {count}")

    def clear_text(self) -> None:
        """Clear the text box and reset basic UI state."""
        self.text_box.delete("1.0", "end")
        self.update_word_count()
        self.status_var.set("Ready")

    def request_stop(self) -> None:
        """Signal the typing thread to stop at the next safe opportunity."""
        self.stop_requested = True
        self.status_var.set("Stop requested...")

    def start_typing(self) -> None:
        """Validate settings and start the typing thread."""
        # Prevent starting again while typing is already in progress.
        if self.worker_thread and self.worker_thread.is_alive():
            messagebox.showinfo("Already running", "Typing is already in progress.")
            return

        text = self.text_box.get("1.0", "end").strip()
        if not text:
            messagebox.showerror("No text", "Paste some text first.")
            return

        # Validate user input settings.
        try:
            wpm_min = float(self.wpm_min_var.get())
            wpm_max = float(self.wpm_max_var.get())
            countdown = int(float(self.countdown_var.get()))
            extra_delay = float(self.extra_delay_var.get())

            if (
                wpm_min <= 0
                or wpm_max <= 0
                or wpm_min > wpm_max
                or countdown < 0
                or extra_delay < 0
            ):
                raise ValueError

        except ValueError:
            messagebox.showerror(
                "Invalid settings",
                "Enter a valid WPM range and positive numbers."
            )
            return

        self.stop_requested = False
        self.start_button.config(state="disabled")
        self.stop_button.config(state="normal")
        self.status_var.set(f"Starting in {countdown} seconds. Switch to your document now...")

        # Run typing in a separate thread so the UI stays responsive.
        self.worker_thread = threading.Thread(
            target=self._type_text,
            args=(text, wpm_min, wpm_max, countdown, extra_delay),
            daemon=True,
        )
        self.worker_thread.start()

    def _type_text(
        self,
        text: str,
        wpm_min: float,
        wpm_max: float,
        countdown: int,
        extra_delay: float
    ) -> None:
        """Handle the countdown and simulate typing into the active window."""
        try:
            # Countdown to allow user to switch to the target application.
            for remaining in range(countdown, 0, -1):
                if self.stop_requested:
                    self._finish("Stopped before typing started.")
                    return

                self._set_status(f"Starting in {remaining} seconds. Focus your Google Doc...")
                time.sleep(1)

            words = text.split()
            total_words = len(words)

            if total_words == 0:
                self._finish("Nothing to type.")
                return

            self._set_status(f"Typing {total_words} words...")

            # Iterate through each word and simulate typing with variable speed.
            for index, word in enumerate(words, start=1):
                if self.stop_requested:
                    self._finish(f"Stopped at word {index - 1} of {total_words}.")
                    return

                # Pick a WPM value within the user-provided range.
                current_wpm = random.uniform(wpm_min, wpm_max)

                # Convert the sampled WPM into the number of seconds allotted for this word.
                seconds_per_word = 60.0 / current_wpm

                # Compute delay per character.
                # This spreads the word's timing across its letters, then adds a small extra delay.
                char_delay = seconds_per_word / max(len(word), 1) + extra_delay

                # Type the word one character at a time.
                for char in word:
                    if self.stop_requested:
                        self._finish(f"Stopped at word {index - 1} of {total_words}.")
                        return

                    pyautogui.write(char)
                    time.sleep(char_delay)

                # Add a space after each word except the last one.
                if index < total_words:
                    pyautogui.write(" ")

                self._set_status(
                    f"Typed {index}/{total_words} words... Current WPM: {current_wpm:.1f}"
                )

            self._finish("Done typing.")

        except pyautogui.FailSafeException:
            self._finish("Aborted by fail-safe. Mouse moved to top-left corner.")
        except Exception as exc:
            self._finish(f"Error: {exc}")

    def _set_status(self, text: str) -> None:
        """Safely update the status label from the worker thread."""
        self.root.after(0, lambda: self.status_var.set(text))

    def _finish(self, message: str) -> None:
        """Reset button states and show the final status message."""
        def finish_ui() -> None:
            self.status_var.set(message)
            self.start_button.config(state="normal")
            self.stop_button.config(state="disabled")

        self.root.after(0, finish_ui)


def main() -> None:
    """Create the Tkinter root window and launch the application."""
    root = tk.Tk()
    app = DocTyperApp(root)
    app.update_word_count()
    root.mainloop()


if __name__ == "__main__":
    main()