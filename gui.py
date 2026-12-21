import json
import queue
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from sono_align import analysis, audio
from sono_align.capture import capture_ir
from sono_align.config import Config

SIDES = {"Canal B": "L", "Canal A": "R"}
SIDE_NAMES = {"L": "B", "R": "A"}
REPORT_PATH = Path(__file__).resolve().parent / "rapport_alignement.json"


class AlignApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Alignement têtes + SUB")
        self.root.geometry("820x740")
        self.root.minsize(720, 650)
        self.events = queue.Queue()
        self.measurements = {"L": {}, "R": {}}
        self.results = {}
        self.polarity_window = None
        self.speaker_window = None
        self.busy = False
        self.active_signature = None
        self.active_config = Config()
        self.input_device_map = {}
        self.output_device_map = {}
        self.side_var = tk.StringVar(value="Canal B")
        self.crossover_var = tk.StringVar(value="90")
        self.sample_rate_var = tk.StringVar(value="48000")
        self.input_channel_var = tk.StringVar(value="1")
        self.left_channel_var = tk.StringVar(value="1")
        self.right_channel_var = tk.StringVar(value="2")
        self.calibration_var = tk.StringVar()
        self.instruction_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Sélectionnez le CQ-20B, puis commencez par les têtes.")
        self.result_title_var = tk.StringVar(value="Le délai apparaîtra ici.")
        self.result_details_var = tk.StringVar()
        self._build_widgets()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.refresh_devices()
        self._update_workflow()
        self.root.after(100, self._poll_events)

    def _build_widgets(self) -> None:
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("TLabel", font=("Segoe UI", 10))
        style.configure("TButton", font=("Segoe UI", 10))
        style.configure("Title.TLabel", font=("Segoe UI", 20, "bold"))
        style.configure("Subtitle.TLabel", font=("Segoe UI", 10), foreground="#555555")
        style.configure("Big.TButton", font=("Segoe UI", 12, "bold"), padding=(12, 12))
        style.configure("Result.TLabel", font=("Segoe UI", 16, "bold"), foreground="#005a9e")
        style.configure("Status.TLabel", font=("Segoe UI", 9), foreground="#555555")

        container = ttk.Frame(self.root, padding=16)
        container.pack(fill="both", expand=True)
        container.columnconfigure(0, weight=1)
        ttk.Label(container, text="Alignement têtes + SUB", style="Title.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            container,
            text="Mesurez chaque voie séparément, puis reportez le délai indiqué dans votre DSP.",
            style="Subtitle.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(4, 12))

        settings = ttk.LabelFrame(container, text="1. Réglages", padding=12)
        settings.grid(row=2, column=0, sticky="ew")
        settings.columnconfigure(1, weight=1)
        ttk.Label(settings, text="Micro (entrée) :").grid(row=0, column=0, sticky="w", pady=4)
        self.input_combo = ttk.Combobox(settings, state="readonly")
        self.input_combo.grid(row=0, column=1, sticky="ew", padx=8, pady=4)
        ttk.Button(settings, text="Actualiser", command=self.refresh_devices).grid(
            row=0, column=2, pady=4
        )
        ttk.Label(settings, text="Sono (sortie) :").grid(row=1, column=0, sticky="w", pady=4)
        self.output_combo = ttk.Combobox(settings, state="readonly")
        self.output_combo.grid(row=1, column=1, sticky="ew", padx=8, pady=4)
        ttk.Label(settings, text="Canal à régler :").grid(row=2, column=0, sticky="w", pady=4)
        self.side_combo = ttk.Combobox(
            settings, textvariable=self.side_var, values=list(SIDES), state="readonly"
        )
        self.side_combo.grid(row=2, column=1, sticky="ew", padx=8, pady=4)
        self.side_combo.bind("<<ComboboxSelected>>", lambda event: self._update_workflow())
        self.advanced_button = ttk.Button(
            settings, text="Afficher les réglages avancés", command=self._toggle_advanced
        )
        self.advanced_button.grid(row=3, column=0, columnspan=3, sticky="w", pady=(8, 0))
        self.advanced = ttk.Frame(settings, padding=(0, 8))
        self.advanced.columnconfigure(1, weight=1)
        ttk.Label(self.advanced, text="Fréquence de croisement (Hz) :").grid(
            row=0, column=0, sticky="w", pady=4
        )
        ttk.Spinbox(
            self.advanced, from_=30, to=250, increment=10,
            textvariable=self.crossover_var, width=8
        ).grid(row=0, column=1, sticky="w", pady=4)
        ttk.Label(self.advanced, text="Fréquence d'échantillonnage :").grid(
            row=1, column=0, sticky="w", pady=4
        )
        ttk.Combobox(
            self.advanced, textvariable=self.sample_rate_var,
            values=("44100", "48000", "96000"), state="readonly", width=8
        ).grid(row=1, column=1, sticky="w", pady=4)
        channels = ttk.Frame(self.advanced)
        channels.grid(row=2, column=0, columnspan=2, sticky="w", pady=4)
        ttk.Label(channels, text="Canal micro :").pack(side="left")
        ttk.Spinbox(
            channels, from_=1, to=32, textvariable=self.input_channel_var, width=4
        ).pack(side="left", padx=(4, 16))
        ttk.Label(channels, text="Sortie canal B :").pack(side="left")
        ttk.Spinbox(
            channels, from_=1, to=32, textvariable=self.left_channel_var, width=4
        ).pack(side="left", padx=(4, 16))
        ttk.Label(channels, text="Sortie canal A :").pack(side="left")
        ttk.Spinbox(
            channels, from_=1, to=32, textvariable=self.right_channel_var, width=4
        ).pack(side="left", padx=4)
        ttk.Label(self.advanced, text="Calibration ECM8000 (facultatif) :").grid(
            row=3, column=0, sticky="w", pady=4
        )
        ttk.Entry(self.advanced, textvariable=self.calibration_var).grid(
            row=3, column=1, sticky="ew", padx=(0, 8), pady=4
        )
        ttk.Button(self.advanced, text="Parcourir…", command=self._browse_calibration).grid(
            row=3, column=2, pady=4
        )

        measure = ttk.LabelFrame(container, text="2. Mesures", padding=12)
        measure.grid(row=3, column=0, sticky="ew", pady=12)
        measure.columnconfigure(0, weight=1)
        ttk.Label(
            measure, textvariable=self.instruction_var, wraplength=740,
            justify="left", font=("Segoe UI", 11)
        ).grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.top_button = ttk.Button(
            measure, text="1. Mesurer les têtes", style="Big.TButton",
            command=lambda: self.start_measurement("top")
        )
        self.top_button.grid(row=1, column=0, sticky="ew", pady=4)
        self.sub_button = ttk.Button(
            measure, text="2. Mesurer les SUB", style="Big.TButton",
            command=lambda: self.start_measurement("sub")
        )
        self.sub_button.grid(row=2, column=0, sticky="ew", pady=4)
        self.calculate_button = ttk.Button(
            measure, text="3. Calculer le délai", style="Big.TButton",
            command=self.calculate_delay
        )
        self.calculate_button.grid(row=3, column=0, sticky="ew", pady=4)

        result = ttk.LabelFrame(container, text="Résultat", padding=12)
        result.grid(row=4, column=0, sticky="ew")
        result.columnconfigure(0, weight=1)
        ttk.Label(result, textvariable=self.result_title_var, style="Result.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            result, textvariable=self.result_details_var, wraplength=740,
            justify="left", font=("Segoe UI", 10)
        ).grid(row=1, column=0, sticky="w", pady=(8, 0))
        self.polarity_button = ttk.Button(
            container, text="4. Vérifier la polarité des SUB…",
            command=self.open_polarity_window
        )
        self.polarity_button.grid(row=5, column=0, sticky="ew", pady=(12, 0))
        self.compare_tops_button = ttk.Button(
            container, text="5. Comparer les canaux A / B (SUB éteints)",
            command=self.compare_tops
        )
        self.compare_tops_button.grid(row=6, column=0, sticky="ew", pady=(8, 0))
        self.speaker_button = ttk.Button(
            container, text="6. Assistant 4 enceintes…",
            command=self.open_speaker_window
        )
        self.speaker_button.grid(row=7, column=0, sticky="ew", pady=(8, 0))
        ttk.Label(container, textvariable=self.status_var, style="Status.TLabel").grid(
            row=8, column=0, sticky="w", pady=(12, 0)
        )

    def _toggle_advanced(self) -> None:
        if self.advanced.winfo_manager():
            self.advanced.grid_remove()
            self.advanced_button.configure(text="Afficher les réglages avancés")
        else:
            self.advanced.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(8, 0))
            self.advanced_button.configure(text="Masquer les réglages avancés")
        self._fit_window()

    def _fit_window(self) -> None:
        self.root.update_idletasks()
        required_height = self.root.winfo_reqheight()
        if required_height != self.root.winfo_height():
            self.root.geometry(f"{self.root.winfo_width()}x{required_height}")

    def _browse_calibration(self) -> None:
        path = filedialog.askopenfilename(
            title="Choisir le fichier de calibration de l'ECM8000",
            filetypes=(("Fichiers texte", "*.txt"), ("Tous les fichiers", "*.*")),
        )
        if path:
            self.calibration_var.set(path)

    @staticmethod
    def _device_label(device: dict) -> str:
        return (
            f"[{device['index']}] {device['name']} — {device['hostapi']} — "
            f"{device['max_input_channels']} entrées / {device['max_output_channels']} sorties"
        )

    def _fill_device_combo(
        self, combo: ttk.Combobox, devices: list[dict], previous: str, channel_key: str
    ) -> dict:
        labels = [self._device_label(device) for device in devices]
        mapping = {label: device["index"] for label, device in zip(labels, devices)}
        combo.configure(values=labels)
        cq_devices = [device for device in devices if audio.is_cq_device(device)]
        candidates = cq_devices or devices
        default_device = (
            max(candidates, key=lambda device: audio.device_sort_key(device, channel_key))
            if candidates else None
        )
        default = self._device_label(default_device) if default_device else ""
        combo.set(previous if previous in mapping else default)
        return mapping

    def refresh_devices(self) -> None:
        try:
            devices = audio.get_devices()
        except Exception as exc:
            self.status_var.set("Impossible de lister les périphériques audio.")
            messagebox.showerror("Périphériques audio", str(exc))
            return
        inputs = [device for device in devices if device["max_input_channels"] > 0]
        outputs = [device for device in devices if device["max_output_channels"] > 0]
        self.input_device_map = self._fill_device_combo(
            self.input_combo, inputs, self.input_combo.get(), "max_input_channels"
        )
        self.output_device_map = self._fill_device_combo(
            self.output_combo, outputs, self.output_combo.get(), "max_output_channels"
        )
        device_status = "périphérique audio détecté" if len(devices) == 1 else "périphériques audio détectés"
        self.status_var.set(f"{len(devices)} {device_status}.")
        if not inputs or not outputs:
            messagebox.showwarning(
                "Périphérique manquant",
                "Branchez et allumez le CQ-20B, puis cliquez sur « Actualiser ».",
            )

    def _side(self) -> str:
        return SIDES[self.side_var.get()]

    def _read_config(self) -> tuple[Config, int, int, int]:
        try:
            cfg = Config()
            cfg.crossover = float(self.crossover_var.get().replace(",", "."))
            cfg.sample_rate = int(self.sample_rate_var.get())
            input_channel = int(self.input_channel_var.get())
            left_channel = int(self.left_channel_var.get())
            right_channel = int(self.right_channel_var.get())
        except ValueError as exc:
            raise ValueError("Vérifiez les réglages numériques dans les réglages avancés.") from exc
        if not 20.0 <= cfg.crossover <= 1000.0:
            raise ValueError("La fréquence de croisement doit être comprise entre 20 et 1000 Hz.")
        cfg.band_low = cfg.crossover * 2.0 / 3.0
        cfg.band_high = cfg.crossover * 4.0 / 3.0
        if cfg.band_high >= cfg.sample_rate / 2.0:
            raise ValueError("La fréquence de croisement est trop élevée pour cet échantillonnage.")
        if min(input_channel, left_channel, right_channel) < 1:
            raise ValueError("Les numéros de canaux doivent être supérieurs ou égaux à 1.")
        return cfg, input_channel, left_channel, right_channel

    def _prepare_configuration(self) -> tuple[Config, int, int, int, int, int]:
        cfg, input_channel, left_channel, right_channel = self._read_config()
        input_device = self.input_device_map.get(self.input_combo.get())
        output_device = self.output_device_map.get(self.output_combo.get())
        if input_device is None or output_device is None:
            raise ValueError("Sélectionnez les entrées et les sorties du CQ-20B.")
        signature = (
            cfg, input_device, output_device, input_channel,
            left_channel, right_channel, self.calibration_var.get(),
        )
        if signature != self.active_signature:
            self.measurements = {"L": {}, "R": {}}
            self.results = {}
            self.active_signature = signature
        self.active_config = cfg
        return cfg, input_device, output_device, input_channel, left_channel, right_channel

    def open_polarity_window(self) -> None:
        if self.busy:
            messagebox.showinfo(
                "Mesure en cours",
                "Attendez la fin de la mesure avant d’ouvrir le test de polarité.",
            )
            return
        if self.polarity_window is not None:
            try:
                if self.polarity_window.window.winfo_exists():
                    self.polarity_window.window.lift()
                    self.polarity_window.window.grab_set()
                    return
            except tk.TclError:
                self.polarity_window = None
        from polarity_gui import PolarityWindow
        PolarityWindow(self)

    def open_speaker_window(self) -> None:
        if self.busy:
            messagebox.showinfo(
                "Mesure en cours",
                "Attendez la fin de la mesure avant d’ouvrir l’assistant 4 enceintes.",
            )
            return
        if self.speaker_window is not None:
            try:
                if self.speaker_window.window.winfo_exists():
                    self.speaker_window.window.lift()
                    self.speaker_window.window.grab_set()
                    return
            except tk.TclError:
                self.speaker_window = None
        from speaker_gui import SpeakerWindow
        SpeakerWindow(self)

    def start_measurement(self, kind: str) -> None:
        if self.busy:
            return
        try:
            cfg, input_device, output_device, input_channel, left_channel, right_channel = (
                self._prepare_configuration()
            )
        except Exception as exc:
            messagebox.showerror("Réglages incorrects", str(exc))
            return
        side = self._side()
        output_channel = left_channel if side == "L" else right_channel
        job = {
            "side": side,
            "kind": kind,
            "cfg": cfg,
            "input_device": input_device,
            "output_device": output_device,
            "input_channel": input_channel,
            "output_channel": output_channel,
            "calibration_path": self.calibration_var.get(),
        }
        self.busy = True
        self._update_workflow()
        label = "têtes" if kind == "top" else "SUB"
        self.instruction_var.set(
            f"Mesure des {label} en cours… Ne changez rien pendant environ 5 secondes."
        )
        self.status_var.set("Le sweep est joué et le micro enregistre.")
        self.root.update_idletasks()
        self._run_measurement(job)

    def _run_measurement(self, job: dict) -> None:
        side = job["side"]
        kind = job["kind"]
        try:
            ir, level = capture_ir(job)
            self.events.put(("done", side, kind, ir, level))
        except Exception as exc:
            self.events.put(("error", side, kind, str(exc)))

    def _poll_events(self) -> None:
        try:
            while True:
                event = self.events.get_nowait()
                if event[0] == "done":
                    self._measurement_done(*event[1:])
                elif event[0] == "error":
                    self._measurement_error(*event[1:])
                elif event[0] == "polarity_done":
                    event[1]._measurement_done(*event[2:])
                elif event[0] == "polarity_error":
                    event[1]._measurement_error(*event[2:])
        except queue.Empty:
            pass
        try:
            self.root.after(100, self._poll_events)
        except tk.TclError:
            pass

    def _measurement_done(self, side: str, kind: str, ir, level: float) -> None:
        self.busy = False
        if kind == "top":
            self.measurements[side].pop("sub", None)
        self.measurements[side][kind] = ir
        self.results.pop(side, None)
        self.status_var.set(f"Niveau mesuré : {level:.1f} dBFS")
        self._update_workflow()
        if level > -1.0:
            messagebox.showwarning(
                "Niveau trop élevé",
                "Le signal approche de la saturation. Baissez le gain d'entrée ou le volume.",
            )
        elif level < -40.0:
            messagebox.showwarning(
                "Niveau trop faible",
                "Le signal est faible. Montez le volume ou le gain du micro, puis refaites la mesure.",
            )

    def _measurement_error(self, side: str, kind: str, details: str) -> None:
        self.busy = False
        self.status_var.set("La mesure a échoué.")
        self._update_workflow()
        label = "des têtes" if kind == "top" else "des SUB"
        messagebox.showerror(
            "Mesure impossible",
            f"La mesure {label} a échoué.\n\n{details}\n\n"
            "Vérifiez le CQ-20B, les canaux, le micro et les niveaux.",
        )

    def calculate_delay(self) -> None:
        if self.busy:
            return
        try:
            cfg, _, _, _, _, _ = self._prepare_configuration()
            side = self._side()
            data = self.measurements[side]
            if "top" not in data or "sub" not in data:
                messagebox.showinfo(
                    "Mesures incomplètes",
                    "Mesurez d'abord les têtes et les SUB avec les réglages actuels.",
                )
                self._update_workflow()
                return
            result = analysis.estimate_delay(data["top"], data["sub"], cfg)
        except Exception as exc:
            messagebox.showerror("Calcul impossible", str(exc))
            return
        self.results[side] = result
        self._display_result(side)
        self._save_report(side, cfg)
        self._update_workflow()

    def compare_tops(self) -> None:
        if self.busy:
            return
        try:
            cfg, _, _, _, _, _ = self._prepare_configuration()
            left = self.measurements["L"].get("top")
            right = self.measurements["R"].get("top")
            if left is None or right is None:
                messagebox.showinfo(
                    "Mesures des têtes incomplètes",
                    "SUB éteints : sélectionnez Canal B, cliquez sur « 1. Mesurer les têtes », "
                    "puis sélectionnez Canal A et recommencez. Revenez ensuite sur ce bouton.",
                )
                return
            result = analysis.compare_tops(left, right, cfg)
        except Exception as exc:
            messagebox.showerror("Comparaison impossible", str(exc))
            return
        delay_ms = abs(result.delay_ms)
        if delay_ms < 0.1:
            self.result_title_var.set("Les deux têtes sont déjà alignées.")
        else:
            self.result_title_var.set(
                f"Retarder la {result.path_to_delay} de {delay_ms:.2f} ms"
            )
        distance_cm = delay_ms / 1000.0 * cfg.speed_of_sound * 100.0
        samples_48 = delay_ms / 1000.0 * 48000
        samples_96 = delay_ms / 1000.0 * 96000
        details = (
            f"Son direct : tête Canal B {result.arrival_top_ms:.2f} ms, "
            f"tête Canal A {result.arrival_sub_ms:.2f} ms\n"
            f"Équivalents : {distance_cm:.0f} cm | {samples_48:.0f} échantillons à 48 kHz | "
            f"{samples_96:.0f} à 96 kHz\n"
            f"Phase à {cfg.top_phase_frequency:g} Hz : avant {result.phase_before_deg:.0f}°, "
            f"après correction {result.phase_after_deg:.0f}°\n"
            f"Qualité de la corrélation : {result.quality * 100:.0f} %"
        )
        if result.quality < 0.5:
            details += "\nAttention : corrélation faible, refaites les mesures."
        self.result_details_var.set(details)
        self.status_var.set("Comparaison des têtes Canal B et Canal A terminée.")

    def _display_result(self, side: str) -> None:
        result = self.results.get(side)
        if result is None:
            self._clear_result()
            return
        cfg = self.active_config
        delay_ms = abs(result.delay_ms)
        if delay_ms < 0.1:
            self.result_title_var.set("Les deux voies sont déjà alignées.")
        else:
            self.result_title_var.set(
                f"Retarder les {result.path_to_delay.upper()} de {delay_ms:.2f} ms"
            )
        distance_cm = delay_ms / 1000.0 * cfg.speed_of_sound * 100.0
        samples_48 = delay_ms / 1000.0 * 48000
        samples_96 = delay_ms / 1000.0 * 96000
        details = (
            f"Canal {SIDE_NAMES[side]} — son direct : têtes {result.arrival_top_ms:.2f} ms, "
            f"SUB {result.arrival_sub_ms:.2f} ms\n"
            f"Équivalents : {distance_cm:.0f} cm | {samples_48:.0f} échantillons à 48 kHz | "
            f"{samples_96:.0f} à 96 kHz\n"
            f"Phase à {cfg.crossover:g} Hz : avant {result.phase_before_deg:.0f}°, "
            f"après correction {result.phase_after_deg:.0f}°\n"
            f"Qualité de la corrélation : {result.quality * 100:.0f} %"
        )
        if result.quality < 0.5:
            details += "\nAttention : corrélation faible, refaites les mesures."
        self.result_details_var.set(details)

    def _clear_result(self) -> None:
        self.result_title_var.set("Le délai apparaîtra ici.")
        self.result_details_var.set("")

    def _save_report(self, side: str, cfg: Config) -> None:
        report = {
            "crossover_hz": cfg.crossover,
            "sample_rate": cfg.sample_rate,
            "sides": {name: result.to_dict() for name, result in self.results.items()},
        }
        try:
            REPORT_PATH.write_text(
                json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            self.status_var.set(
                f"Délai calculé pour le canal {SIDE_NAMES[side]}. Rapport enregistré : {REPORT_PATH.name}"
            )
        except OSError as exc:
            self.status_var.set(f"Délai calculé, mais rapport non enregistré : {exc}")

    def _update_workflow(self) -> None:
        if self.busy:
            self.top_button.configure(state="disabled")
            self.sub_button.configure(state="disabled")
            self.calculate_button.configure(state="disabled")
            self.polarity_button.configure(state="disabled")
            self.compare_tops_button.configure(state="disabled")
            self.speaker_button.configure(state="disabled")
            self.side_combo.configure(state="disabled")
            return
        self.polarity_button.configure(state="normal")
        self.compare_tops_button.configure(state="normal")
        self.speaker_button.configure(state="normal")
        self.side_combo.configure(state="readonly")
        side = self._side()
        data = self.measurements[side]
        has_top = "top" in data
        has_sub = "sub" in data
        has_both_tops = all("top" in self.measurements[name] for name in ("L", "R"))
        self.top_button.configure(state="normal")
        self.sub_button.configure(state="normal" if has_top else "disabled")
        self.calculate_button.configure(state="normal" if has_top and has_sub else "disabled")
        if side in self.results:
            self._display_result(side)
            self.instruction_var.set(
                "Reportez le délai dans le DSP. Pour vérifier, refaites les deux mesures."
            )
        elif has_top and has_sub:
            self._clear_result()
            self.instruction_var.set(
                "Les deux mesures sont prêtes. Cliquez sur « 3. Calculer le délai »."
            )
        elif has_top:
            self._clear_result()
            if has_both_tops:
                self.instruction_var.set(
                    "Les deux têtes sont mesurées. Cliquez sur « 5. Comparer les canaux A / B » "
                    "pour les comparer, ou sur « 2. Mesurer les SUB » pour continuer le calage tête + SUB."
                )
            else:
                self.instruction_var.set(
                    "Mesure des têtes terminée. Éteignez les têtes, allumez les SUB, "
                    "puis cliquez sur « 2. Mesurer les SUB »."
                )
        else:
            self._clear_result()
            self.instruction_var.set(
                f"Canal {SIDE_NAMES[side]} : placez le micro au point d'écoute. "
                "Éteignez les SUB, laissez les têtes allumées, "
                "puis cliquez sur « 1. Mesurer les têtes »."
            )
        self._fit_window()

    def _on_close(self) -> None:
        if self.busy:
            messagebox.showinfo("Mesure en cours", "Attendez la fin de la mesure avant de fermer.")
            return
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    AlignApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
