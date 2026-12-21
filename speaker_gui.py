import tkinter as tk
from tkinter import messagebox, ttk

from sono_align import analysis
from sono_align.capture import capture_ir

SPEAKERS = (
    ("top_left", "Tête Canal A", "L"),
    ("top_right", "Tête Canal B", "R"),
    ("sub_left", "SUB Canal A", "L"),
    ("sub_right", "SUB Canal B", "R"),
)
LABELS = {key: label for key, label, _ in SPEAKERS}
SIDES = {key: side for key, _, side in SPEAKERS}


class SpeakerWindow:
    def __init__(self, app):
        self.app = app
        self.app.speaker_window = self
        self.window = tk.Toplevel(app.root)
        self.window.title("Assistant 4 enceintes")
        self.window.geometry("780x720")
        self.window.minsize(720, 620)
        self.window.transient(app.root)
        self.measurements = {}
        self.levels = {}
        self.cfg = None
        self.result = None
        self.active_signature = None
        self.buttons = {}
        self.level_labels = {}
        self.instruction_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Une seule enceinte doit jouer à la fois.")
        self.result_title_var = tk.StringVar(value="Les délais apparaîtront ici.")
        self.result_details_var = tk.StringVar()
        self._build_widgets()
        self.window.protocol("WM_DELETE_WINDOW", self._on_close)
        self.window.after_idle(self._make_modal)
        self._update_workflow()

    def _build_widgets(self) -> None:
        container = ttk.Frame(self.window, padding=16)
        container.pack(fill="both", expand=True)
        container.columnconfigure(0, weight=1)
        ttk.Label(container, text="Assistant 4 enceintes", style="Title.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            container,
            text="Canal A = Sortie L, Canal B = Sortie R. Une seule enceinte doit jouer à la fois.",
            style="Subtitle.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(4, 12))
        ttk.Label(
            container, textvariable=self.instruction_var, wraplength=730,
            justify="left", font=("Segoe UI", 11)
        ).grid(row=2, column=0, sticky="ew", pady=(0, 10))
        for index, (key, label, _) in enumerate(SPEAKERS):
            button = ttk.Button(
                container, text=f"{index + 1}. Mesurer : {label}", style="Big.TButton",
                command=lambda selected=key: self.start_measurement(selected)
            )
            button.grid(row=3 + index * 2, column=0, sticky="ew", pady=4)
            self.buttons[key] = button
            level_label = ttk.Label(
                container, text="Pas encore mesurée", style="Status.TLabel"
            )
            level_label.grid(row=4 + index * 2, column=0, sticky="w", padx=20)
            self.level_labels[key] = level_label
        self.calculate_button = ttk.Button(
            container, text="5. Calculer tous les délais", style="Big.TButton",
            command=self.calculate
        )
        self.calculate_button.grid(row=11, column=0, sticky="ew", pady=(12, 4))
        result = ttk.LabelFrame(container, text="Délais à appliquer", padding=12)
        result.grid(row=12, column=0, sticky="ew", pady=(12, 0))
        result.columnconfigure(0, weight=1)
        ttk.Label(
            result, textvariable=self.result_title_var, style="Result.TLabel",
            wraplength=700, justify="left"
        ).grid(row=0, column=0, sticky="w")
        ttk.Label(
            result, textvariable=self.result_details_var, wraplength=700,
            justify="left", font=("Consolas", 10)
        ).grid(row=1, column=0, sticky="w", pady=(8, 0))
        self.reset_button = ttk.Button(
            container, text="Nouvelle série de mesures", command=self.reset
        )
        self.reset_button.grid(row=13, column=0, sticky="ew", pady=(12, 4))
        ttk.Button(container, text="Fermer", command=self._on_close).grid(
            row=14, column=0, sticky="ew", pady=4
        )
        ttk.Label(
            container, textvariable=self.status_var, style="Status.TLabel",
            wraplength=730, justify="left"
        ).grid(row=15, column=0, sticky="w", pady=(12, 0))

    def _make_modal(self) -> None:
        if self.window.winfo_exists():
            self.window.grab_set()

    def _fit_window(self) -> None:
        self.window.update_idletasks()
        required_height = self.window.winfo_reqheight() + 8
        if required_height != self.window.winfo_height():
            self.window.geometry(f"{self.window.winfo_width()}x{required_height}")

    def _reset_series(self) -> None:
        self.measurements = {}
        self.levels = {}
        self.result = None
        self.result_title_var.set("Les délais apparaîtront ici.")
        self.result_details_var.set("")
        for label in self.level_labels.values():
            label.configure(text="Pas encore mesurée")

    def _update_workflow(self) -> None:
        next_index = len(self.measurements)
        next_key = SPEAKERS[next_index][0] if next_index < len(SPEAKERS) else None
        for key, button in self.buttons.items():
            state = "normal" if not self.app.busy and key == next_key else "disabled"
            button.configure(state=state)
        complete = len(self.measurements) == len(SPEAKERS)
        self.calculate_button.configure(
            state="normal" if complete and not self.app.busy else "disabled"
        )
        self.reset_button.configure(
            state="normal" if self.measurements and not self.app.busy else "disabled"
        )
        if self.app.busy:
            self.instruction_var.set("Mesure en cours… Ne changez rien pendant environ 5 secondes.")
        elif next_key is not None:
            index = next_index + 1
            label = LABELS[next_key].lower()
            channel = "A" if SIDES[next_key] == "L" else "B"
            self.instruction_var.set(
                f"Allumez uniquement {label} (Canal {channel}), puis cliquez sur le bouton {index}."
            )
        else:
            self.instruction_var.set(
                "Les quatre mesures sont prêtes. Cliquez sur « 5. Calculer tous les délais »."
            )
        self._fit_window()

    def start_measurement(self, key: str) -> None:
        if self.app.busy or key not in LABELS or len(self.measurements) >= len(SPEAKERS):
            return
        try:
            cfg, input_device, output_device, input_channel, left_channel, right_channel = (
                self.app._prepare_configuration()
            )
        except Exception as exc:
            messagebox.showerror("Réglages incorrects", str(exc), parent=self.window)
            return
        if self.active_signature != self.app.active_signature:
            self._reset_series()
            self.active_signature = self.app.active_signature
        expected = SPEAKERS[len(self.measurements)][0]
        if key != expected:
            self._update_workflow()
            return
        self.cfg = cfg
        output_channel = left_channel if SIDES[key] == "L" else right_channel
        job = {
            "cfg": cfg,
            "input_device": input_device,
            "output_device": output_device,
            "input_channel": input_channel,
            "output_channel": output_channel,
            "calibration_path": self.app.calibration_var.get(),
        }
        self.app.busy = True
        self.app._update_workflow()
        self.status_var.set("Le sweep est joué et le micro enregistre.")
        self._update_workflow()
        self.app.root.update_idletasks()
        self._run_measurement(job, key)

    def _run_measurement(self, job: dict, key: str) -> None:
        try:
            ir, level = capture_ir(job)
        except Exception as exc:
            self.app.busy = False
            self.app._update_workflow()
            self.status_var.set("La mesure a échoué.")
            self._update_workflow()
            messagebox.showerror("Mesure impossible", str(exc), parent=self.window)
            return
        self.measurements[key] = ir
        self.levels[key] = level
        self.app.busy = False
        self.app._update_workflow()
        self.level_labels[key].configure(text=f"Niveau mesuré : {level:.1f} dBFS")
        self.status_var.set(f"{LABELS[key]} : niveau mesuré {level:.1f} dBFS.")
        self._update_workflow()
        if level > -1.0:
            messagebox.showwarning(
                "Niveau trop élevé",
                "Le signal approche de la saturation. Baissez le gain d'entrée ou le volume.",
                parent=self.window,
            )
        elif level < -40.0:
            messagebox.showwarning(
                "Niveau trop faible",
                "Le signal est faible. Montez le volume ou le gain du micro, puis refaites la mesure.",
                parent=self.window,
            )

    def calculate(self) -> None:
        if self.app.busy or len(self.measurements) != len(SPEAKERS):
            return
        measurements = {LABELS[key]: self.measurements[key] for key, _, _ in SPEAKERS}
        try:
            self.result = analysis.align_speakers(measurements, self.cfg)
        except Exception as exc:
            messagebox.showerror("Calcul impossible", str(exc), parent=self.window)
            return
        result = self.result
        self.result_title_var.set(f"Référence : {result.reference} (dernière arrivée)")
        lines = [f"{'Enceinte':<18} {'Arrivée':>14} {'Délai':>14}"]
        for speaker in result.speakers:
            delay = (
                "0.00 ms" if speaker.delay_ms < 0.005
                else f"+{speaker.delay_ms:.2f} ms"
            )
            reference = " (réf.)" if speaker.name == result.reference else ""
            lines.append(
                f"{speaker.name:<18} {speaker.arrival_ms:>11.2f} ms {delay:>14}{reference}"
            )
        lines.append("")
        lines.append("Appliquez ces valeurs dans Delay / Retard.")
        lines.append("Refaites ensuite une nouvelle série pour vérifier.")
        self.result_details_var.set("\n".join(lines))
        self.status_var.set("Les quatre délais sont calculés.")
        self._fit_window()

    def reset(self) -> None:
        if self.app.busy:
            return
        self._reset_series()
        self.status_var.set("Nouvelle série : une seule enceinte doit jouer à la fois.")
        self._update_workflow()

    def _on_close(self) -> None:
        if self.app.busy:
            messagebox.showinfo(
                "Mesure en cours",
                "Attendez la fin de la mesure avant de fermer.",
                parent=self.window,
            )
            return
        self.app.speaker_window = None
        self.window.destroy()
