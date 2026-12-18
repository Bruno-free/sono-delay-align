import threading
import tkinter as tk
from tkinter import messagebox, ttk

from sono_align import analysis
from sono_align.capture import capture_ir

MODES = {
    "Tête + SUB du côté": "side",
    "SUB gauche + SUB droit": "subs_lr",
}
SIDE_NAMES = {"L": "gauche", "R": "droit"}


class PolarityWindow:
    def __init__(self, app):
        self.app = app
        self.app.polarity_window = self
        self.window = tk.Toplevel(app.root)
        self.window.title("Vérification de polarité des SUB")
        self.window.geometry("720x540")
        self.window.minsize(640, 480)
        self.window.transient(app.root)
        self.mode_var = tk.StringVar(value="Tête + SUB du côté")
        self.instruction_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Ne changez ni le délai ni le gain pendant le test.")
        self.result_title_var = tk.StringVar(value="La recommandation apparaîtra ici.")
        self.result_details_var = tk.StringVar()
        self.measurements = {}
        self.results = {}
        self.configs = {}
        self.active_signature = None
        self._build_widgets()
        self.window.protocol("WM_DELETE_WINDOW", self._on_close)
        self.window.after_idle(self._make_modal)
        self._update_workflow()

    def _build_widgets(self) -> None:
        container = ttk.Frame(self.window, padding=16)
        container.pack(fill="both", expand=True)
        container.columnconfigure(0, weight=1)
        ttk.Label(
            container, text="Vérification de polarité", style="Title.TLabel"
        ).grid(row=0, column=0, sticky="w")
        ttk.Label(
            container,
            text="Comparez Normal (0°) et Invert (180°) sans déplacer le micro.",
            style="Subtitle.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(4, 12))
        ttk.Label(container, text="Test à effectuer :").grid(row=2, column=0, sticky="w")
        self.mode_combo = ttk.Combobox(
            container, textvariable=self.mode_var, values=list(MODES), state="readonly"
        )
        self.mode_combo.grid(row=3, column=0, sticky="ew", pady=(4, 12))
        self.mode_combo.bind("<<ComboboxSelected>>", lambda event: self._update_workflow())
        ttk.Label(
            container, textvariable=self.instruction_var, wraplength=660,
            justify="left", font=("Segoe UI", 11)
        ).grid(row=4, column=0, sticky="ew", pady=(0, 12))
        self.normal_button = ttk.Button(
            container, text="1. Mesurer en Normal (0°)", style="Big.TButton",
            command=lambda: self.start("normal")
        )
        self.normal_button.grid(row=5, column=0, sticky="ew", pady=4)
        self.invert_button = ttk.Button(
            container, text="2. Mesurer en Invert (180°)", style="Big.TButton",
            command=lambda: self.start("invert")
        )
        self.invert_button.grid(row=6, column=0, sticky="ew", pady=4)
        result = ttk.LabelFrame(container, text="Recommandation", padding=12)
        result.grid(row=7, column=0, sticky="ew", pady=(12, 0))
        result.columnconfigure(0, weight=1)
        ttk.Label(
            result, textvariable=self.result_title_var, style="Result.TLabel",
            wraplength=640, justify="left"
        ).grid(row=0, column=0, sticky="w")
        ttk.Label(
            result, textvariable=self.result_details_var, wraplength=640,
            justify="left", font=("Segoe UI", 10)
        ).grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Label(
            container, textvariable=self.status_var, style="Status.TLabel",
            wraplength=660, justify="left"
        ).grid(row=8, column=0, sticky="w", pady=(12, 0))

    def _make_modal(self) -> None:
        if self.window.winfo_exists():
            self.window.grab_set()

    def _mode(self) -> str:
        return MODES[self.mode_var.get()]

    def _key(self) -> tuple:
        if self._mode() == "side":
            return "side", self.app._side()
        return "subs_lr", "LR"

    def _fit_window(self) -> None:
        self.window.update_idletasks()
        required_height = self.window.winfo_reqheight() + 8
        if required_height != self.window.winfo_height():
            self.window.geometry(f"{self.window.winfo_width()}x{required_height}")

    def _clear_result(self) -> None:
        self.result_title_var.set("La recommandation apparaîtra ici.")
        self.result_details_var.set("")

    def _initial_instruction(self, key: tuple) -> str:
        if key[0] == "side":
            return (
                f"Côté {SIDE_NAMES[key[1]]} : allumez les têtes et le SUB. Réglez la polarité "
                "du SUB sur Normal (0°), sans changer le délai, puis cliquez sur « 1. Mesurer en Normal »."
            )
        return (
            "Éteignez les têtes et allumez les deux SUB. Réglez les deux polarités sur Normal (0°), "
            "puis cliquez sur « 1. Mesurer en Normal »."
        )

    def _toggle_instruction(self, key: tuple) -> str:
        if key[0] == "side":
            return (
                f"Passez uniquement le SUB du côté {SIDE_NAMES[key[1]]} sur Invert (180°), "
                "sans changer le délai ni le gain, puis cliquez sur « 2. Mesurer en Invert »."
            )
        return (
            "Passez uniquement le SUB droit sur Invert (180°), sans changer le délai ni le gain, "
            "puis cliquez sur « 2. Mesurer en Invert »."
        )

    def start(self, slot: str) -> None:
        if self.app.busy:
            return
        try:
            cfg, input_device, output_device, input_channel, left_channel, right_channel = (
                self.app._prepare_configuration()
            )
        except Exception as exc:
            messagebox.showerror("Réglages incorrects", str(exc), parent=self.window)
            return
        if self.app.active_signature != self.active_signature:
            self.measurements = {}
            self.results = {}
            self.configs = {}
            self.active_signature = self.app.active_signature
        key = self._key()
        data = self.measurements.setdefault(key, {})
        if slot == "invert" and "normal" not in data:
            messagebox.showinfo(
                "Première mesure requise",
                "Effectuez d'abord la mesure en Normal (0°).",
                parent=self.window,
            )
            return
        if key[0] == "side":
            output_channel = left_channel if key[1] == "L" else right_channel
        else:
            output_channel = (left_channel, right_channel)
        job = {
            "cfg": cfg,
            "input_device": input_device,
            "output_device": output_device,
            "input_channel": input_channel,
            "output_channel": output_channel,
            "calibration_path": self.app.calibration_var.get(),
        }
        self.configs[key] = cfg
        self.app.busy = True
        self.app._update_workflow()
        self._update_workflow()
        label = "Normal (0°)" if slot == "normal" else "Invert (180°)"
        self.instruction_var.set(
            f"Mesure en {label} en cours… Ne changez rien pendant environ 5 secondes."
        )
        self.status_var.set("Le sweep est joué et le micro enregistre.")
        threading.Thread(target=self._worker, args=(job, key, slot), daemon=True).start()

    def _worker(self, job: dict, key: tuple, slot: str) -> None:
        try:
            ir, level = capture_ir(job)
            self.app.events.put(("polarity_done", self, key, slot, ir, level))
        except Exception as exc:
            self.app.events.put(("polarity_error", self, key, slot, str(exc)))

    def _measurement_done(self, key: tuple, slot: str, ir, level: float) -> None:
        self.app.busy = False
        self.app._update_workflow()
        data = self.measurements.setdefault(key, {})
        if slot == "normal":
            data.pop("invert", None)
            self.results.pop(key, None)
        data[slot] = ir
        self.status_var.set(f"Niveau mesuré : {level:.1f} dBFS")
        self._update_workflow()
        if slot == "invert":
            self._compare(key)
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

    def _measurement_error(self, key: tuple, slot: str, details: str) -> None:
        self.app.busy = False
        self.app._update_workflow()
        self.status_var.set("La mesure a échoué.")
        self._update_workflow()
        messagebox.showerror(
            "Mesure impossible",
            f"{details}\n\nVérifiez le CQ-20B, les canaux, le micro et les niveaux.",
            parent=self.window,
        )

    def _compare(self, key: tuple) -> None:
        data = self.measurements.get(key, {})
        if "normal" not in data or "invert" not in data:
            return
        try:
            result = analysis.compare_polarity(
                data["normal"], data["invert"], self.configs[key]
            )
        except Exception as exc:
            messagebox.showerror("Comparaison impossible", str(exc), parent=self.window)
            return
        self.results[key] = result
        self._update_workflow()

    def _display_result(self, key: tuple) -> None:
        result = self.results[key]
        cfg = self.configs[key]
        levels = (
            f"Niveau relatif Normal (0°) : {result.normal_level_db:.1f} dB\n"
            f"Niveau relatif Invert (180°) : {result.invert_level_db:.1f} dB\n"
            f"Écart mesuré : {result.difference_db:.1f} dB "
            f"dans la bande {cfg.band_low:.0f}–{cfg.band_high:.0f} Hz"
        )
        if not result.confident:
            self.result_title_var.set("Polarité difficile à déterminer")
            self.result_details_var.set(
                levels + "\n\nL'écart est inférieur à 1 dB. Refaites le test en vérifiant "
                "les niveaux, ou placez le micro à une autre position."
            )
            return
        if result.recommended_polarity == "normal":
            if key[0] == "side":
                title = "Conserver le SUB en Normal (0°)"
            else:
                title = "Conserver les deux SUB en Normal (0°)"
        else:
            if key[0] == "side":
                title = f"Passer le SUB du côté {SIDE_NAMES[key[1]]} sur Invert (180°)"
            else:
                title = "Passer uniquement le SUB droit sur Invert (180°)"
        self.result_title_var.set(title)
        self.result_details_var.set(
            levels + "\n\nAprès tout changement de polarité, refaites les mesures "
            "têtes/SUB et le calcul du délai."
        )

    def _update_workflow(self) -> None:
        if self.app.busy:
            self.normal_button.configure(state="disabled")
            self.invert_button.configure(state="disabled")
            self.mode_combo.configure(state="disabled")
            return
        self.mode_combo.configure(state="readonly")
        key = self._key()
        data = self.measurements.get(key, {})
        has_normal = "normal" in data
        has_invert = "invert" in data
        self.normal_button.configure(state="normal")
        self.invert_button.configure(state="normal" if has_normal else "disabled")
        if key in self.results:
            self._display_result(key)
            self.instruction_var.set(
                "Notez le réglage recommandé. Après tout changement de polarité, "
                "refaites l’alignement tête/SUB et le délai."
            )
        elif has_normal and has_invert:
            self._clear_result()
            self.instruction_var.set("Comparaison des deux mesures en cours…")
        elif has_normal:
            self._clear_result()
            self.instruction_var.set(self._toggle_instruction(key))
        else:
            self._clear_result()
            self.instruction_var.set(self._initial_instruction(key))
        self._fit_window()

    def _on_close(self) -> None:
        if self.app.busy:
            messagebox.showinfo(
                "Mesure en cours",
                "Attendez la fin de la mesure avant de fermer.",
                parent=self.window,
            )
            return
        try:
            self.window.grab_release()
        except tk.TclError:
            pass
        self.window.destroy()
        if self.app.polarity_window is self:
            self.app.polarity_window = None
