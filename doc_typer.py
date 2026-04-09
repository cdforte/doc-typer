# Version 2 - Letter-by-letter typing
# Improved realism by typing characters individually

import threading
import time
import tkinter as tk
from tkinter import messagebox, scrolledtext

import pyautogui


class DocTyperApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Doc Typer")
        self.root.geometry("760x620")

        self.stop_requested = False
        self.worker_thread = None

        pyautogui.FAILSAFE = True  # Move mouse to top-left corner to abort.
        pyautogui.PAUSE = 0

        self._build_ui()

    def _build_ui(self) -> None:
        container = tk.Frame(self.root, padx=12, pady=12)
        container.pack(fill="both", expand=True)

        instructions = (
            "Paste your essay below, choose a typing speed, then click Start.\n"
            "After you click Start, switch to your Google Doc during the countdown.\n"
            "Emergency stop: move your mouse to the TOP-LEFT corner of the screen."
        )
        tk.Label(container, text=instructions, justify="left", anchor="w").pack(fill="x", pady=(0, 10))

        text_frame = tk.Frame(container)
        text_frame.pack(fill="both", expand=True)

        tk.Label(text_frame, text="Essay text:").pack(anchor="w")
        self.text_box = scrolledtext.ScrolledText(text_frame, wrap="word", height=20, font=("Segoe UI", 10))
        self.text_box.pack(fill="both", expand=True, pady=(4, 10))
        self.text_box.bind("<KeyRelease>", self.update_word_count)

        controls = tk.Frame(container)
        controls.pack(fill="x", pady=4)

        tk.Label(controls, text="Words per minute:").grid(row=0, column=0, sticky="w")
        self.wpm_var = tk.StringVar(value="45")
        tk.Entry(controls, textvariable=self.wpm_var, width=10).grid(row=0, column=1, padx=(8, 20), sticky="w")

        tk.Label(controls, text="Countdown (seconds):").grid(row=0, column=2, sticky="w")
        self.countdown_var = tk.StringVar(value="5")
        tk.Entry(controls, textvariable=self.countdown_var, width=10).grid(row=0, column=3, padx=(8, 20), sticky="w")

        tk.Label(controls, text="Extra delay between words (sec):").grid(row=1, column=0, sticky="w", pady=(10, 0))
        self.extra_delay_var = tk.StringVar(value="0.00")
        tk.Entry(controls, textvariable=self.extra_delay_var, width=10).grid(row=1, column=1, padx=(8, 20), sticky="w", pady=(10, 0))

        self.word_count_label = tk.Label(controls, text="Words: 0")
        self.word_count_label.grid(row=1, column=2, columnspan=2, sticky="w", pady=(10, 0))

        buttons = tk.Frame(container)
        buttons.pack(fill="x", pady=(14, 0))

        self.start_button = tk.Button(buttons, text="Start Typing", command=self.start_typing, width=16)
        self.start_button.pack(side="left")

        self.stop_button = tk.Button(buttons, text="Stop", command=self.request_stop, width=10, state="disabled")
        self.stop_button.pack(side="left", padx=(10, 0))

        self.clear_button = tk.Button(buttons, text="Clear Text", command=self.clear_text, width=10)
        self.clear_button.pack(side="left", padx=(10, 0))

        self.status_var = tk.StringVar(value="Ready")
        status = tk.Label(container, textvariable=self.status_var, anchor="w")
        status.pack(fill="x", pady=(14, 0))

    def update_word_count(self, event=None) -> None:
        content = self.text_box.get("1.0", "end").strip()
        count = len(content.split()) if content else 0
        self.word_count_label.config(text=f"Words: {count}")

    def clear_text(self) -> None:
        self.text_box.delete("1.0", "end")
        self.update_word_count()
        self.status_var.set("Ready")

    def request_stop(self) -> None:
        self.stop_requested = True
        self.status_var.set("Stop requested...")

    def start_typing(self) -> None:
        if self.worker_thread and self.worker_thread.is_alive():
            messagebox.showinfo("Already running", "Typing is already in progress.")
            return

        text = self.text_box.get("1.0", "end").strip()
        if not text:
            messagebox.showerror("No text", "Paste some text first.")
            return

        try:
            wpm = float(self.wpm_var.get())
            countdown = int(float(self.countdown_var.get()))
            extra_delay = float(self.extra_delay_var.get())
            if wpm <= 0 or countdown < 0 or extra_delay < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid settings", "Enter valid positive numbers.")
            return

        self.stop_requested = False
        self.start_button.config(state="disabled")
        self.stop_button.config(state="normal")
        self.status_var.set(f"Starting in {countdown} seconds. Switch to your document now...")

        self.worker_thread = threading.Thread(
            target=self._type_text,
            args=(text, wpm, countdown, extra_delay),
            daemon=True,
        )
        self.worker_thread.start()

    def _type_text(self, text: str, wpm: float, countdown: int, extra_delay: float) -> None:
        try:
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

            seconds_per_word = 60.0 / wpm
            self._set_status(f"Typing {total_words} words...")

            for index, word in enumerate(words, start=1):
                if self.stop_requested:
                    self._finish(f"Stopped at word {index - 1} of {total_words}.")
                    return

                # Type each character individually
                for char in word:
                    if self.stop_requested:
                        self._finish(f"Stopped at word {index - 1} of {total_words}.")
                        return
                    pyautogui.write(char)
                    time.sleep((seconds_per_word / max(len(word),1)) + (extra_delay / max(len(word),1)))

                # Add space after each word except last
                if index < total_words:
                    pyautogui.write(" ")

                self._set_status(f"Typed {index}/{total_words} words...")
                time.sleep(seconds_per_word + extra_delay)

            self._finish("Done typing.")

        except pyautogui.FailSafeException:
            self._finish("Aborted by fail-safe. Mouse moved to top-left corner.")
        except Exception as exc:
            self._finish(f"Error: {exc}")

    def _set_status(self, text: str) -> None:
        self.root.after(0, lambda: self.status_var.set(text))

    def _finish(self, message: str) -> None:
        def finish_ui() -> None:
            self.status_var.set(message)
            self.start_button.config(state="normal")
            self.stop_button.config(state="disabled")

        self.root.after(0, finish_ui)


def main() -> None:
    root = tk.Tk()
    app = DocTyperApp(root)
    app.update_word_count()
    root.mainloop()


if __name__ == "__main__":
    main()
