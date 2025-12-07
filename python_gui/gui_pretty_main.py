# python_gui/gui_pretty_main.py
import tkinter as tk
from tkinter import ttk, messagebox
import threading, time, math, os, sys
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional

# límites del juego (ajusta si tu lógica cambia)
MAX_HP = 100.0
MAX_EN = 50.0

# ---------------------------------------------------------------------
# Backend / comunicación (usa tu módulo CommProtocol)
# ---------------------------------------------------------------------
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'communication'))
try:
    from CommProtocol import resolve_turn_with_haskell, load_initial_state
except Exception as e:
    # stub en caso de no encontrar el backend (útil para pruebas)
    print("WARNING: CommProtocol import failed; using stub. Error:", e, file=sys.stderr)

    def load_initial_state():
        return {
            "naveHumano": {"nombre": "Jugador", "salud": 100.0, "energia": 50.0, "ataquesFijos": []},
            "naveIA": {"nombre": "IA", "salud": 100.0, "energia": 50.0, "ataquesFijos": []},
        }

    def resolve_turn_with_haskell(current_state, player_choices):
        import copy, random
        ns = copy.deepcopy(current_state)
        cost = sum([15 for _ in player_choices]) if player_choices else 0
        ns.setdefault('naveHumano', {})['energia'] = max(0, ns.get('naveHumano', {}).get('energia', 50) - cost)
        ns.setdefault('naveHumano', {})['ataquesFijos'] = ns.get('naveHumano', {}).get('ataquesFijos') or \
            ["MisilPlasma", "DrenajeEscudo", "PulsoIones", "MinaExplosiva", "ContramedidaEMP"]
        ns.setdefault('naveIA', {})['ataquesFijos'] = ns.get('naveIA', {}).get('ataquesFijos') or \
            ["RayoLaser", "PulsoIones", "MinaExplosiva", "ReparacionRapida", "BombaHumo"]
        ns.setdefault('naveIA', {})['salud'] = max(0, ns.get('naveIA', {}).get('salud', 100) - random.uniform(0, 10))
        human_actions = [(ns['naveHumano']['ataquesFijos'][0], True), (ns['naveHumano']['ataquesFijos'][1], True)]
        ia_actions = [(ns['naveIA']['ataquesFijos'][0], True), (ns['naveIA']['ataquesFijos'][1], True)]
        # Envolver en wrapper similar a lo que espera tu parser:
        return {"new_state": ns, "human_actions": human_actions, "ia_actions": ia_actions}

# ---------------------------------------------------------------------
# UI config & helpers (debes tener ui_config.py y ui_elements.py)
# ---------------------------------------------------------------------
from ui_config import ATTACK_NAMES, OFFENSIVE, ATTACK_VIS, get_attack_display, ATTACK_COSTS
from ui_elements import RulesWindow, BattleLog

# ---------------------------------------------------------------------
# Pillow import opcional (sprites)
# ---------------------------------------------------------------------
try:
    from PIL import Image, ImageTk
    HAS_PIL = True
except Exception as e:
    Image = None
    ImageTk = None
    HAS_PIL = False
    print("WARNING: Pillow/ImageTk not available; sprites disabled. Error:", e, file=sys.stderr)

ASSETS_DIR = Path(__file__).parent / "assets"

# ---------------------------------------------------------------------
# Thread wrapper para llamadas al backend
# ---------------------------------------------------------------------
def call_haskell_threadsafe(current_state: Dict[str, Any], player_choices: List[str], callback):
    def worker():
        try:
            new_data = resolve_turn_with_haskell(current_state, player_choices)
        except Exception as e:
            print("ERROR calling backend in thread:", e, file=sys.stderr)
            new_data = None
        callback(new_data)
    t = threading.Thread(target=worker, daemon=True)
    t.start()

# ---------------------------------------------------------------------
# App principal
# ---------------------------------------------------------------------
class PrettyBattleApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("⚡ Batalla de Naves — Visual")
        self.geometry("1280x780")
        self.minsize(1024, 640)
        try:
            self.style = ttk.Style(self)
            self.style.theme_use("clam")
        except Exception:
            pass

        # Estado
        self.game_state: Dict[str, Any] = load_initial_state()
        self.turn = 1
        self.game_over = False

        # Selecciones/UI
        self.selection_buffer: List[str] = []
        self.fixed_player_attacks: List[str] = list(self.game_state.get('naveHumano', {}).get('ataquesFijos', []))
        self.combat_selection: List[str] = []
        self._canvas_objs: Dict[str, int] = {}
        self.arsenal_buttons: Dict[str, tk.Button] = {}
        self.sprites: Dict[str, Any] = {}

        # sprites opcionales
        self._load_all_sprites()

        # contenedor principal
        self.container = ttk.Frame(self)
        self.container.pack(fill="both", expand=True)

        # pantallas
        self._make_screens()
        self.show_screen("select")

    # -------------------------
    # Sprites loader (simple)
    # -------------------------
    def _load_sprite(self, filename: str, base_size: int = 16, scale: int = 3):
        if not HAS_PIL:
            return None
        p = ASSETS_DIR / filename
        if not p.exists():
            return None
        try:
            im = Image.open(p).convert("RGBA")
            im = im.resize((base_size, base_size), Image.Resampling.NEAREST)
            im2 = im.resize((base_size * scale, base_size * scale), Image.Resampling.NEAREST)
            return ImageTk.PhotoImage(im2)
        except Exception as e:
            print("Error loading sprite", p, e, file=sys.stderr)
            return None

    def _load_all_sprites(self):
        self.sprites['Jugador'] = self._load_sprite("ship_player.png", base_size=32, scale=3)
        self.sprites['IA'] = self._load_sprite("ship_ia.png", base_size=32, scale=3)
        mapping = {
            "RayoLaser":"atk_laser.png", "MisilPlasma":"atk_plasma.png", "PulsoIones":"atk_ions.png",
            "MinaExplosiva":"atk_mine.png", "Sobrecarga":"atk_overcharge.png", "DrenajeEscudo":"def_drain.png",
            "CampoFuerza":"def_field.png", "ContramedidaEMP":"def_emp.png", "BombaHumo":"def_smoke.png",
            "ReparacionRapida":"def_repair.png",
        }
        for k,f in mapping.items():
            self.sprites[k] = self._load_sprite(f, base_size=16, scale=3)

    # -------------------------
    # Pantallas
    # -------------------------
    def _make_screens(self):
        self.select_screen = ttk.Frame(self.container)
        self._build_select(self.select_screen)

        self.combat_screen = ttk.Frame(self.container)
        self._build_combat(self.combat_screen)

        self.screens = {"select": self.select_screen, "combat": self.combat_screen}
        for s in self.screens.values():
            s.place(relx=0, rely=0, relwidth=1, relheight=1)

    def show_screen(self, name: str):
        for k,v in self.screens.items():
            v.lift() if k==name else v.lower()

    # -------------------------
    # SELECT (fase 1)
    # -------------------------
    def _build_select(self, parent):
        header = ttk.Label(parent, text="FASE 1 — Selecciona 2 ataques", font=("Segoe UI", 16, "bold"))
        header.pack(padx=12, pady=(12,6), anchor="w")
        top = ttk.Frame(parent); top.pack(fill="x", padx=12)
        ttk.Label(top, text="Elige 2. El sistema completará tu arsenal a 5 (3 OFE / 2 DEF).").pack(side="left")
        ttk.Button(top, text="Reglas", command=lambda: RulesWindow(self)).pack(side="right")

        container = ttk.Frame(parent); container.pack(fill="both", expand=True, padx=12, pady=8)
        self.select_buttons: Dict[str, tk.Button] = {}
        cols = 3
        grid = ttk.Frame(container); grid.pack()
        for i,name in enumerate(ATTACK_NAMES):
            text = get_attack_display(name)
            b = tk.Button(grid, text=text, width=34, relief=tk.RAISED, command=lambda n=name: self._toggle_select(n))
            b.grid(row=i//cols, column=i%cols, padx=6, pady=6)
            self.select_buttons[name] = b

        ctrl = ttk.Frame(parent); ctrl.pack(pady=10)
        self.btn_select_confirm = ttk.Button(ctrl, text="Confirmar selección (2)", command=self._confirm_selection, state="disabled")
        self.btn_select_confirm.pack(side="left", padx=6)
        ttk.Button(ctrl, text="Reset", command=self._reset_selection).pack(side="left", padx=6)

    def _toggle_select(self, name: str):
        if name in self.selection_buffer:
            self.selection_buffer.remove(name); self.select_buttons[name].config(relief=tk.RAISED)
        elif len(self.selection_buffer) < 2:
            self.selection_buffer.append(name); self.select_buttons[name].config(relief=tk.SUNKEN)

        if len(self.selection_buffer) == 2:
            try: self.btn_select_confirm.state(["!disabled"])
            except Exception: self.btn_select_confirm.config(state="normal")
        else:
            try: self.btn_select_confirm.state(["disabled"])
            except Exception: self.btn_select_confirm.config(state="disabled")

    def _confirm_selection(self):
        if len(self.selection_buffer) != 2:
            messagebox.showwarning("Seleccion incompleta", "Selecciona exactamente 2 ataques.")
            return
        self._set_busy(True, "Solicitando arsenal al backend...")
        choices = list(self.selection_buffer)
        curr = self.game_state.copy()

        def cb(result):
            self.after(0, lambda: self._handle_initial_result(result, choices))
        call_haskell_threadsafe(curr, choices, cb)

    def _handle_initial_result(self, result: Optional[Dict[str, Any]], choices: List[str]):
        self._set_busy(False)
        if not result:
            messagebox.showerror("Error Backend", "No se obtuvo respuesta del backend.")
            return
        parsed_state, human_actions, ia_actions = self._parse_backend_payload(result)
        if parsed_state:
            self.game_state = parsed_state
        elif isinstance(result, dict) and 'naveHumano' in result and 'naveIA' in result:
            self.game_state = result
        else:
            messagebox.showwarning("Advertencia", "Respuesta del backend no reconocida; usando estado actual.")

        self.fixed_player_attacks = list(self.game_state.get('naveHumano', {}).get('ataquesFijos', []))
        if self.fixed_player_attacks:
            # si el backend devolvió el arsenal, lo usamos
            pass
        else:
            # fallback de prueba
            self.fixed_player_attacks = ["MisilPlasma", "DrenajeEscudo", "PulsoIones", "MinaExplosiva", "ContramedidaEMP"]

        print("DEBUG backend initial fixed_player_attacks:", self.fixed_player_attacks, file=sys.stderr)
        self.turn = 1
        self.show_screen("combat")
        self._setup_combat_screen()

    def _reset_selection(self):
        self.selection_buffer = []
        for b in self.select_buttons.values():
            b.config(relief=tk.RAISED, state="normal")
        try: self.btn_select_confirm.state(["disabled"])
        except Exception: self.btn_select_confirm.config(state="disabled")

    # -------------------------
    # COMBAT (fase 2) - layout
    # -------------------------
    def _build_combat(self, parent):
        header = ttk.Label(parent, text="FASE 2 — Combate", font=("Segoe UI", 16, "bold"))
        header.pack(padx=12, pady=(12,6), anchor="w")

        hud = ttk.Frame(parent); hud.pack(fill="x", padx=12)
        self.human_info_label = ttk.Label(hud, text="Humano: HP 100 EN 50"); self.human_info_label.pack(side="left")
        self.status_label = ttk.Label(hud, text=f"Turno {self.turn}: Elige 2 acciones."); self.status_label.pack(side="left", padx=12)
        self.ia_info_label = ttk.Label(hud, text="IA: HP 100 EN 50"); self.ia_info_label.pack(side="right")

        main_paned = ttk.Panedwindow(parent, orient=tk.HORIZONTAL); main_paned.pack(fill="both", expand=True, padx=12, pady=8)

        # LEFT (1/4) arsenal apilado y controles
        left_frame = ttk.Frame(main_paned, width=360); main_paned.add(left_frame, weight=0)
        ttk.Label(left_frame, text="TU ARSENAL (Selecciona 2):", font=("Segoe UI", 11, "bold")).pack(anchor="nw", pady=(8,4), padx=6)

        # === canvas + inner frame correctamente configurados ===
        arsenal_box = ttk.Frame(left_frame); arsenal_box.pack(fill="both", expand=True, padx=6, pady=(0,4))
        self.arsenal_canvas = tk.Canvas(arsenal_box, bg="#0d0d14", highlightthickness=0)
        self.arscroll = ttk.Scrollbar(arsenal_box, orient="vertical", command=self.arsenal_canvas.yview)
        # frame interior que contendrá los botones
        self.arsel_inner = tk.Frame(self.arsenal_canvas, bg="#0d0d14")
        self.arsel_inner_id = self.arsenal_canvas.create_window((0, 0), window=self.arsel_inner, anchor="nw")

        # Bind: cuando cambie el tamaño del contenido actualizamos scrollregion
        def _on_inner_config(event):
            self.arsenal_canvas.configure(scrollregion=self.arsenal_canvas.bbox("all"))
        self.arsel_inner.bind("<Configure>", _on_inner_config)

        # Bind: cuando cambie el tamaño del canvas ajustamos el ancho del inner frame
        def _on_canvas_config(event):
            # establecer el ancho del widget interior para que los botones hagan wrap correctamente
            canvas_width = event.width
            try:
                # itemconfig con 'width' cambia ancho del window embedding
                self.arsenal_canvas.itemconfigure(self.arsel_inner_id, width=canvas_width)
            except Exception:
                pass
            self.arsel_inner.update_idletasks()
            self.arsenal_canvas.configure(scrollregion=self.arsenal_canvas.bbox("all"))
        self.arsenal_canvas.bind("<Configure>", _on_canvas_config)

        # empaquetar canvas + scrollbar
        self.arscroll.pack(side="right", fill="y")
        self.arsenal_canvas.pack(side="left", fill="both", expand=True)

        # controles de la izquierda
        left_ctrl = ttk.Frame(left_frame); left_ctrl.pack(fill="x", padx=6, pady=6)
        self.turn_button = ttk.Button(left_ctrl, text="💥 RESOLVER TURNO (2 Acciones)", command=self._on_resolve_turn, state="disabled")
        self.turn_button.pack(fill="x", pady=(0,6))
        ttk.Button(left_ctrl, text="↩️ Volver a Selección (Reset)", command=self._back_to_select).pack(fill="x")

        # RIGHT (3/4) dividido horizontal: canvas grande arriba, log abajo
        right_frame = ttk.Frame(main_paned); main_paned.add(right_frame, weight=1)
        right_frame.rowconfigure(0, weight=3); right_frame.rowconfigure(1, weight=1)

        self.canvas = tk.Canvas(right_frame, bg="#081225", highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="nsew", padx=(8,0), pady=0)

        log_frame = ttk.Frame(right_frame); log_frame.grid(row=1, column=0, sticky="nsew", pady=(8,0))
        self.battle_log = BattleLog(log_frame); self.battle_log.pack(fill="both", expand=True)

        # enlazar resize canvas para ubicar naves y barras
        self.canvas.bind("<Configure>", self._on_canvas_resize)

    def _on_canvas_resize(self, event):
        w = event.width; h = event.height
        y_center = int(h * 0.48)
        left_x = int(w * 0.28); right_x = int(w * 0.72)
        self.human_pos = (left_x, y_center); self.ia_pos = (right_x, y_center)

        # crear objetos si no existen
        if not self._canvas_objs.get('human_ship'):
            if self.sprites.get('Jugador'):
                self._canvas_objs['human_ship'] = self.canvas.create_image(self.human_pos[0], self.human_pos[1], image=self.sprites['Jugador'])
            else:
                self._canvas_objs['human_ship'] = self.canvas.create_polygon(
                    self.human_pos[0] - 36, self.human_pos[1] + 20,
                    self.human_pos[0] - 36, self.human_pos[1] - 20,
                    self.human_pos[0] + 36, self.human_pos[1], fill="#2ad6a5"
                )
        else:
            try:
                self.canvas.coords(self._canvas_objs['human_ship'], self.human_pos[0], self.human_pos[1])
            except Exception: pass

        if not self._canvas_objs.get('ia_ship'):
            if self.sprites.get('IA'):
                self._canvas_objs['ia_ship'] = self.canvas.create_image(self.ia_pos[0], self.ia_pos[1], image=self.sprites['IA'])
            else:
                self._canvas_objs['ia_ship'] = self.canvas.create_oval(
                    self.ia_pos[0] - 36, self.ia_pos[1] - 24,
                    self.ia_pos[0] + 36, self.ia_pos[1] + 24, fill="#ff6b6b"
                )
        else:
            try:
                self.canvas.coords(self._canvas_objs['ia_ship'], self.ia_pos[0], self.ia_pos[1])
            except Exception: pass

        # barras
        canvas_w = self.canvas.winfo_width() or 760
        bar_width = min(420, int(canvas_w * 0.30))
        left_x0 = 24; right_x0 = canvas_w - bar_width - 24
        hp_y = 16; energy_y = 36

        # crear bg/bar/text si faltan
        self._canvas_objs.setdefault('human_hp_bg', self.canvas.create_rectangle(0,0,1,1, fill="#222", outline=""))
        self._canvas_objs.setdefault('human_energy_bg', self.canvas.create_rectangle(0,0,1,1, fill="#222", outline=""))
        self._canvas_objs.setdefault('ia_hp_bg', self.canvas.create_rectangle(0,0,1,1, fill="#222", outline=""))
        self._canvas_objs.setdefault('ia_energy_bg', self.canvas.create_rectangle(0,0,1,1, fill="#222", outline=""))

        self._canvas_objs.setdefault('human_hp', self.canvas.create_rectangle(0,0,1,1, fill="#47d17a", outline=""))
        self._canvas_objs.setdefault('human_energy', self.canvas.create_rectangle(0,0,1,1, fill="#2fb2ff", outline=""))
        self._canvas_objs.setdefault('human_hp_text', self.canvas.create_text(0,0, text="HP: 100", fill="#fff", font=("Consolas", 9)))
        self._canvas_objs.setdefault('human_energy_text', self.canvas.create_text(0,0, text="EN: 50", fill="#fff", font=("Consolas", 9)))

        self._canvas_objs.setdefault('ia_hp', self.canvas.create_rectangle(0,0,1,1, fill="#ff6b6b", outline=""))
        self._canvas_objs.setdefault('ia_energy', self.canvas.create_rectangle(0,0,1,1, fill="#a8a8a8", outline=""))
        self._canvas_objs.setdefault('ia_hp_text', self.canvas.create_text(0,0, text="HP: 100", fill="#fff", font=("Consolas", 9)))
        self._canvas_objs.setdefault('ia_energy_text', self.canvas.create_text(0,0, text="EN: 50", fill="#fff", font=("Consolas", 9)))

        # posicionar fondos y textos
        self.canvas.coords(self._canvas_objs['human_hp_bg'], left_x0, hp_y, left_x0 + bar_width, hp_y + 14)
        self.canvas.coords(self._canvas_objs['human_energy_bg'], left_x0, energy_y, left_x0 + bar_width, energy_y + 14)
        self.canvas.coords(self._canvas_objs['ia_hp_bg'], right_x0, hp_y, right_x0 + bar_width, hp_y + 14)
        self.canvas.coords(self._canvas_objs['ia_energy_bg'], right_x0, energy_y, right_x0 + bar_width, energy_y + 14)

        self.canvas.coords(self._canvas_objs['human_hp_text'], left_x0 + bar_width / 2, hp_y + 7)
        self.canvas.coords(self._canvas_objs['human_energy_text'], left_x0 + bar_width / 2, energy_y + 7)
        self.canvas.coords(self._canvas_objs['ia_hp_text'], right_x0 + bar_width / 2, hp_y + 7)
        self.canvas.coords(self._canvas_objs['ia_energy_text'], right_x0 + bar_width / 2, energy_y + 7)

        # actualizar visual
        self._update_display()

    # -------------------------
    # Inicializar pantalla de combate (botones del arsenal)
    # -------------------------
    def _setup_combat_screen(self):
        # borrar contenido anterior
        for wdg in self.arsel_inner.winfo_children():
            wdg.destroy()
        self.arsenal_buttons.clear()

        # obtener fixed attacks (backend o fallback)
        fixed = list(self.fixed_player_attacks) if self.fixed_player_attacks else list(self.game_state.get('naveHumano', {}).get('ataquesFijos', []))
        if not fixed:
            fixed = ["MisilPlasma", "DrenajeEscudo", "PulsoIones", "MinaExplosiva", "ContramedidaEMP"]

        # crear botones (PACK para que se vean bien dentro del frame)
        for i, name in enumerate(fixed):
            text = get_attack_display(name)
            img = self.sprites.get(name)
            b = tk.Button(self.arsel_inner,
                          text=text,
                          relief=tk.RAISED,
                          image=img if img else None,
                          compound="left" if img else None,
                          anchor="w",
                          justify="left",
                          wraplength=260,
                          padx=10, pady=8,
                          command=lambda n=name: self._toggle_arsenal(n))
            b.pack(fill="x", padx=8, pady=6)
            b.configure(font=("Segoe UI", 11))
            self.arsenal_buttons[name] = b

        # actualizar scrollregion
        self.arsel_inner.update_idletasks()
        try:
            self.arsenal_canvas.configure(scrollregion=self.arsenal_canvas.bbox("all"))
        except Exception:
            pass

        # limpiar selección de combate y estado del botón
        self.combat_selection = []
        try: self.turn_button.state(["disabled"])
        except Exception: self.turn_button.config(state="disabled")
        self.status_label.config(text=f"Turno {self.turn}: Elige 2 acciones.")

        # forzar layout de naves/barras
        fake_event = type("E", (), {"width": self.canvas.winfo_width() or 760, "height": self.canvas.winfo_height() or 420})
        self._on_canvas_resize(fake_event)

    # -------------------------
    # Actualizar indicadores HP/EN
    # -------------------------
    def _update_display(self):
        # obtener game_state robustamente
        gs = self.game_state if isinstance(self.game_state, dict) else {}
        nh = gs.get('naveHumano') if isinstance(gs.get('naveHumano'), dict) else None
        ni = gs.get('naveIA') if isinstance(gs.get('naveIA'), dict) else None

        if nh is None or ni is None:
            parsed_state, _, _ = self._parse_backend_payload(self.game_state)
            if parsed_state:
                gs = parsed_state
                nh = gs.get('naveHumano', {})
                ni = gs.get('naveIA', {})

        hp_h = float(nh.get('salud', 0.0)) if isinstance(nh, dict) else 0.0
        en_h = float(nh.get('energia', 0.0)) if isinstance(nh, dict) else 0.0
        hp_i = float(ni.get('salud', 0.0)) if isinstance(ni, dict) else 0.0
        en_i = float(ni.get('energia', 0.0)) if isinstance(ni, dict) else 0.0

        canvas_w = self.canvas.winfo_width() or 760
        bar_width = min(420, int(canvas_w * 0.30))
        left_x0 = 24; right_x0 = canvas_w - bar_width - 24

        def safe_coords(name, x0, y0, xsize):
            try:
                frac = {
                    'human_hp': hp_h / MAX_HP, 'human_energy': en_h / MAX_EN,
                    'ia_hp': hp_i / MAX_HP, 'ia_energy': en_i / MAX_EN
                }[name]
                x_end = x0 + int(xsize * max(0.0, min(1.0, frac)))
                self.canvas.coords(self._canvas_objs[name], x0, y0, x_end, y0 + 14)
            except Exception:
                pass

        safe_coords('human_hp', left_x0, 16, bar_width)
        safe_coords('human_energy', left_x0, 36, bar_width)
        safe_coords('ia_hp', right_x0, 16, bar_width)
        safe_coords('ia_energy', right_x0, 36, bar_width)

        try:
            self.canvas.itemconfigure(self._canvas_objs['human_hp_text'], text=f"HP: {hp_h:.2f}")
            self.canvas.itemconfigure(self._canvas_objs['human_energy_text'], text=f"EN: {en_h:.2f}")
            self.canvas.itemconfigure(self._canvas_objs['ia_hp_text'], text=f"HP: {hp_i:.2f}")
            self.canvas.itemconfigure(self._canvas_objs['ia_energy_text'], text=f"EN: {en_i:.2f}")
        except Exception:
            pass

        try:
            self.human_info_label.config(text=f"Humano: HP {hp_h:.2f} EN {en_h:.2f}")
            self.ia_info_label.config(text=f"IA: HP {hp_i:.2f} EN {en_i:.2f}")
        except Exception:
            pass

    # -------------------------
    # Selección compacta en combate
    # -------------------------
    def _toggle_arsenal(self, name: str):
        if name not in self.arsenal_buttons:
            return
        btn = self.arsenal_buttons[name]
        if name in self.combat_selection:
            self.combat_selection.remove(name); btn.config(relief=tk.RAISED)
        else:
            if len(self.combat_selection) >= 2:
                removed = self.combat_selection.pop(0)
                try: self.arsenal_buttons[removed].config(relief=tk.RAISED)
                except Exception: pass
            self.combat_selection.append(name); btn.config(relief=tk.SUNKEN)

        if len(self.combat_selection) == 2:
            try: self.turn_button.state(["!disabled"])
            except Exception: self.turn_button.config(state="normal")
            self.status_label.config(text=f"Turno {self.turn}: Listo para resolver (2 seleccionadas)")
        else:
            try: self.turn_button.state(["disabled"])
            except Exception: self.turn_button.config(state="disabled")
            self.status_label.config(text=f"Turno {self.turn}: Elige 2 acciones.")

        print("DEBUG combat_selection:", self.combat_selection, file=sys.stderr)

    # -------------------------
    # Resolver turno -> backend
    # -------------------------
    def _on_resolve_turn(self):
        if len(self.combat_selection) < 2:
            messagebox.showwarning("Seleccion incompleta", "Selecciona 2 ataques antes de resolver el turno.")
            return
        choices = self.combat_selection[:2]
        print("DEBUG _on_resolve_turn: choices ->", choices, file=sys.stderr)
        self._set_busy(True, "Ejecutando turno...")
        def cb(new_state):
            self.after(0, lambda: self._on_backend_response(new_state, choices))
        call_haskell_threadsafe(self.game_state, choices, cb)

    # -------------------------
    # Respuesta del backend (reemplazada con versión robusta)
    # -------------------------
    def _on_backend_response(self, new_state: Any, choices: List[str]):
        # dejar indicador de busy en falso
        try:
            self._set_busy(False)
        except Exception:
            pass

        if not new_state:
            messagebox.showerror("Error Backend", "No se obtuvo respuesta del backend.")
            return

        # intentar parsear el payload del backend
        parsed_state, human_actions, ia_actions = self._parse_backend_payload(new_state)

        # helper local para clamping/normalización
        def _normalize_and_clamp(gs: Dict[str, Any]) -> Dict[str, Any]:
            try:
                nh = gs.get('naveHumano', {}) if isinstance(gs, dict) else {}
                ni = gs.get('naveIA', {}) if isinstance(gs, dict) else {}
                nh_sal = float(nh.get('salud', 0.0))
                nh_en  = float(nh.get('energia', 0.0))
                ni_sal = float(ni.get('salud', 0.0))
                ni_en  = float(ni.get('energia', 0.0))
            except Exception:
                nh_sal = nh_en = ni_sal = ni_en = 0.0

            nh_sal = max(0.0, min(MAX_HP, nh_sal))
            ni_sal = max(0.0, min(MAX_HP, ni_sal))
            nh_en  = max(0.0, min(MAX_EN, nh_en))
            ni_en  = max(0.0, min(MAX_EN, ni_en))

            gs_result = {
                'naveHumano': {
                    'nombre': nh.get('nombre', 'Jugador'),
                    'salud': nh_sal,
                    'energia': nh_en,
                    'ataquesFijos': nh.get('ataquesFijos', []) if isinstance(nh.get('ataquesFijos', []), list) else []
                },
                'naveIA': {
                    'nombre': ni.get('nombre', 'IA'),
                    'salud': ni_sal,
                    'energia': ni_en,
                    'ataquesFijos': ni.get('ataquesFijos', []) if isinstance(ni.get('ataquesFijos', []), list) else []
                }
            }
            return gs_result

        # asignar estado (robusto: si parser no encontró el GameState intenta extraer desde new_state/)
        if parsed_state:
            prev_state = self.game_state
            self.game_state = _normalize_and_clamp(parsed_state)
        else:
            candidate = None
            if isinstance(new_state, dict):
                for k in ('new_state', 'newState', 'newstate'):
                    if k in new_state and isinstance(new_state[k], dict):
                        candidate = new_state[k]
                        break
                if candidate is None:
                    for v in new_state.values():
                        if isinstance(v, dict) and 'naveHumano' in v and 'naveIA' in v:
                            candidate = v
                            break
            if candidate:
                prev_state = self.game_state
                self.game_state = _normalize_and_clamp(candidate)
            else:
                prev_state = self.game_state
                try:
                    self.game_state = _normalize_and_clamp(self.game_state)
                except Exception:
                    pass

        # Si no vinieron acciones desde el backend, inferirlas
        if not human_actions or not ia_actions:
            human_actions = [(choices[0], True), (choices[1], True)]
            ia_fixed = list(self.game_state.get('naveIA', {}).get('ataquesFijos', []))[:2]
            if len(ia_fixed) < 2:
                ia_fixed = ["MisilPlasma", "PulsoIones"]
            ia_actions = [(ia_fixed[0], True), (ia_fixed[1], True)]

        # guardar últimos logs y contar turno
        self.last_human_actions = human_actions
        self.last_ia_actions = ia_actions
        self.turn += 1

        # mostrar en log
        try:
            self.battle_log.display_exchange(self.turn, human_actions, ia_actions)
        except Exception:
            try:
                self.battle_log.log_actions(human_actions, ia_actions)
            except Exception:
                pass

        # animar intercambio (no asumimos que el backend sea perfecto)
        try:
            self._animate_exchange(prev_state, self.game_state, human_actions, ia_actions)
        except Exception as e:
            print("ERROR animating exchange:", e, file=sys.stderr)

        # detectar fin de partida (HP <= 0)
        nh_sal = float(self.game_state.get('naveHumano', {}).get('salud', 0.0))
        ni_sal = float(self.game_state.get('naveIA', {}).get('salud', 0.0))

        if nh_sal <= 0.0 or ni_sal <= 0.0:
            self.game_over = True
            # deshabilitar UI
            try:
                self.turn_button.state(["disabled"])
            except Exception:
                try:
                    self.turn_button.config(state="disabled")
                except Exception:
                    pass
            for b in self.arsenal_buttons.values():
                try:
                    b.config(state="disabled")
                except Exception:
                    pass

            # forzar refresco visual y mostrar mensaje final
            self._update_display()
            if ni_sal <= 0.0 and nh_sal > 0.0:
                messagebox.showinfo("Victoria", "¡Has destruido la nave enemiga!")
            elif nh_sal <= 0.0 and ni_sal > 0.0:
                messagebox.showinfo("Derrota", "Tu nave fue destruida.")
            else:
                messagebox.showinfo("Fin de batalla", "La batalla terminó (empate / ambas naves destruidas).")
            return

        # reset selección y preparar siguiente turno
        self.combat_selection = []
        for b in self.arsenal_buttons.values():
            try:
                b.config(relief=tk.RAISED, state="normal")
            except Exception:
                pass
        try:
            self.turn_button.state(["disabled"])
        except Exception:
            self.turn_button.config(state="disabled")

        # refrescar UI
        self._update_display()

    def _set_busy(self, busy: bool, msg: str = "Procesando..."):
        if busy:
            try: self.turn_button.state(["disabled"])
            except Exception: self.turn_button.config(state="disabled")
            for b in self.arsenal_buttons.values():
                try: b.config(state="disabled")
                except Exception: pass
            self._busy_lbl = tk.Label(self, text=msg, bg="#333", fg="#fff", padx=8, pady=4)
            self._busy_lbl.place(relx=0.5, rely=0.01, anchor="n")
            self.update_idletasks()
        else:
            try: self._busy_lbl.destroy()
            except Exception: pass
            for b in self.arsenal_buttons.values():
                try: b.config(state="normal")
                except Exception: pass

    # -------------------------
    # Animations (simplified)
    # -------------------------
    def _animate_exchange(self, prev_state, new_state, human_actions, ia_actions):
        seq = [
            ("player", human_actions[0][0], human_actions[0][1]),
            ("ia", ia_actions[0][0], ia_actions[0][1]),
            ("ia", ia_actions[1][0], ia_actions[1][1]),
            ("player", human_actions[1][0], human_actions[1][1]),
        ]
        for origin, atkname, executed in seq:
            if not atkname: continue
            props = ATTACK_VIS.get(atkname, {"color":"#fff","size":8,"speed":8})
            if not executed:
                pos = self.human_pos if origin == "player" else self.ia_pos
                txt = self.canvas.create_text(pos[0], pos[1]-64, text="NO EN", font=("Consolas", 10, "bold"), fill="#FF5555")
                self.canvas.update(); time.sleep(0.28); self.canvas.delete(txt)
                continue

            if atkname in OFFENSIVE:
                sprite = self.sprites.get(atkname)
                if sprite:
                    self._shoot_projectile_sprite(origin, atkname, sprite, props)
                else:
                    self._shoot_projectile(origin, atkname, props)
            else:
                pos = self.human_pos if origin == "player" else self.ia_pos
                shield = self.sprites.get(atkname)
                if shield:
                    id_ = self.canvas.create_image(pos[0], pos[1], image=shield, anchor="center")
                    self.canvas.update(); time.sleep(0.45); self.canvas.delete(id_)
                else:
                    ring = self.canvas.create_oval(pos[0]-56,pos[1]-56,pos[0]+56,pos[1]+56, outline=props.get("color","#fff"), width=3)
                    for _ in range(6):
                        self.canvas.update(); time.sleep(0.04)
                    self.canvas.delete(ring)
            self._update_display()
            self.canvas.update(); time.sleep(0.12)

        # damage popup
        try:
            prev_h = float(prev_state.get('naveHumano', {}).get('salud', 0.0))
            prev_i = float(prev_state.get('naveIA', {}).get('salud', 0.0))
            new_h = float(new_state.get('naveHumano', {}).get('salud', 0.0))
            new_i = float(new_state.get('naveIA', {}).get('salud', 0.0))
            dmg_to_ia = max(0.0, prev_i - new_i); dmg_to_h = max(0.0, prev_h - new_h)
            if dmg_to_ia > 0.01: self._show_damage_popup("ia", round(dmg_to_ia,2))
            if dmg_to_h > 0.01: self._show_damage_popup("human", round(dmg_to_h,2))
        except Exception:
            pass

    def _shoot_projectile(self, origin, atkname, props):
        sx,sy = (self.human_pos if origin == "player" else self.ia_pos)
        tx,ty = (self.ia_pos if origin == "player" else self.human_pos)
        color = props.get("color","#fff"); size = props.get("size",8)
        sx_off = sx + (48 if origin=="player" else -48)
        item = self.canvas.create_oval(sx_off-size, sy-size, sx_off+size, sy+size, fill=color, outline="")
        steps = max(8, int(math.hypot(tx-sx_off, ty-sy) / max(1, props.get("speed",8))))
        for t in range(steps):
            nx = sx_off + (tx-sx_off) * (t/steps); ny = sy + (ty-sy) * (t/steps)
            self.canvas.coords(item, nx-size, ny-size, nx+size, ny+size)
            self.canvas.update(); time.sleep(0.01)
        ex = self.canvas.create_oval(tx-16, ty-16, tx+16, ty+16, fill=color, outline="")
        self.canvas.update(); time.sleep(0.05)
        try:
            self.canvas.delete(item); self.canvas.after(120, lambda: self.canvas.delete(ex))
        except Exception: pass

    def _shoot_projectile_sprite(self, origin, atkname, sprite, props):
        sx,sy = (self.human_pos if origin == "player" else self.ia_pos)
        tx,ty = (self.ia_pos if origin == "player" else self.human_pos)
        dx,dy = tx-sx, ty-sy
        angle = math.atan2(dy,dx)
        sx_off = sx + math.cos(angle)*45; sy_off = sy + math.sin(angle)*15
        item = self.canvas.create_image(sx_off, sy_off, image=sprite, anchor="center")
        steps = max(8, int(math.hypot(dx,dy) / max(1, props.get("speed",8))))
        for t in range(steps):
            nx = sx_off + dx*(t/steps); ny = sy_off + dy*(t/steps)
            self.canvas.coords(item, nx, ny); self.canvas.update(); time.sleep(0.01)
        ex = self.canvas.create_oval(tx-16, ty-16, tx+16, ty+16, fill=props.get("color","#fff"), outline="")
        self.canvas.update(); time.sleep(0.05)
        try:
            self.canvas.delete(item); self.canvas.after(120, lambda: self.canvas.delete(ex))
        except Exception: pass

    def _show_damage_popup(self, who: str, amount: float):
        pos = (self.ia_pos if who == "ia" else self.human_pos)
        txt = self.canvas.create_text(pos[0], pos[1]-74, text=f"-{amount}", font=("Consolas", 12, "bold"), fill="#FFCC33")
        self.canvas.update(); time.sleep(0.6); self.canvas.delete(txt)

    # -------------------------
    # Volver a selección
    # -------------------------
    def _back_to_select(self):
        if messagebox.askyesno("Confirmar", "¿Volver a selección? Se perderá el estado actual."):
            self.game_state = load_initial_state()
            self.fixed_player_attacks = list(self.game_state.get('naveHumano', {}).get('ataquesFijos', []))
            self.selection_buffer = []
            for b in getattr(self, "select_buttons", {}).values():
                b.config(relief=tk.RAISED, state="normal")
            self.turn = 1
            self.show_screen("select")

    # -------------------------
    # Parser robusto de payload del backend
    # -------------------------
    def _parse_backend_payload(self, payload: Any) -> Tuple[Optional[Dict[str, Any]], Optional[List[Tuple[str,bool]]], Optional[List[Tuple[str,bool]]]]:
        def is_gs(d): return isinstance(d, dict) and 'naveHumano' in d and 'naveIA' in d
        def search(obj):
            if is_gs(obj): return obj
            if isinstance(obj, dict):
                for v in obj.values():
                    if is_gs(v): return v
                for v in obj.values():
                    if isinstance(v, dict):
                        r = search(v)
                        if r: return r
            return None

        game_state = None; human_actions = None; ia_actions = None
        if isinstance(payload, str):
            try:
                import json
                payload = json.loads(payload)
            except Exception:
                payload = None
        if payload is None: return None, None, None

        if is_gs(payload):
            game_state = payload
        elif isinstance(payload, dict):
            # buscar new_state / newState
            for k in payload.keys():
                if k.lower() in ('new_state','newstate'):
                    candidate = payload[k]
                    if is_gs(candidate):
                        game_state = candidate
                        break
            if game_state is None:
                gs = search(payload)
                if gs: game_state = gs
            # acciones
            for k in payload.keys():
                kl = k.lower()
                if 'human' in kl and 'action' in kl:
                    human_actions = payload[k]
                if ('ia' in kl or 'enemy' in kl) and 'action' in kl:
                    ia_actions = payload[k]
            # si vienen dentro del wrapper
            if (human_actions is None or ia_actions is None):
                for k in payload.keys():
                    if isinstance(payload[k], dict):
                        inner = payload[k]
                        for kk in inner.keys():
                            kl = kk.lower()
                            if 'human' in kl and 'action' in kl:
                                human_actions = inner[kk]
                            if ('ia' in kl or 'enemy' in kl) and 'action' in kl:
                                ia_actions = inner[kk]

        def normalize(raw):
            if not raw: return None
            out = []
            if isinstance(raw, list):
                for it in raw:
                    if isinstance(it, (list,tuple)) and len(it) >= 2:
                        out.append((str(it[0]), bool(it[1])))
                    elif isinstance(it, dict) and 'name' in it:
                        out.append((str(it.get('name')), bool(it.get('executed', True))))
            return out if out else None

        human_actions = normalize(human_actions)
        ia_actions = normalize(ia_actions)

        if game_state is None and isinstance(payload, dict):
            gs = search(payload)
            if gs: game_state = gs

        return game_state, human_actions, ia_actions

# ---------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------
if __name__ == "__main__":
    app = PrettyBattleApp()
    app.mainloop()
