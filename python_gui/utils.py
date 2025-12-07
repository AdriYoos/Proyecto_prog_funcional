# python_gui/gui_pretty_main.py

"""
Interfaz 'bonita' para ProyectoBatallaNaves.
Modularizado para mejor lectura.
- Pantalla 1: Selección inicial + Botón de reglas.
- Pantalla 2: Combate con visualización de coste y log de batalla.
"""

import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time
import math
import os, sys
from typing import List, Dict, Any, Optional, Tuple

# Importaciones modulares
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'communication'))
from CommProtocol import resolve_turn_with_haskell, load_initial_state
from ui_config import ATTACK_NAMES, OFFENSIVE, ATTACK_VIS, get_attack_display, ATTACK_COSTS
from ui_elements import RulesWindow, BattleLog

# ---------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------

# Run backend call in thread-safe manner
def call_haskell_threadsafe(current_state: Dict[str, Any], player_choices: List[str], callback):
    def worker():
        # new_data puede ser GameState (setup) o TurnResult (combate)
        new_data = resolve_turn_with_haskell(current_state, player_choices)
        callback(new_data)
    t = threading.Thread(target=worker, daemon=True)
    t.start()

# ---------------------------------------------------------------------
# UI: Main Application
# ---------------------------------------------------------------------
class PrettyBattleApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("⚡ Batalla de Naves — Visual ✦")
        self.geometry("960x640")
        self.resizable(False, False)
        self.style = ttk.Style(self)
        self.style.theme_use("clam")

        # estado del juego
        self.game_state: Dict[str, Any] = load_initial_state()
        self.turn = 0

        # datos locales
        self.fixed_player_attacks: List[str] = []
        self.selection_buffer: List[str] = []
        
        # logs del último turno
        self.last_human_actions: List[Tuple[str, bool]] = []
        self.last_ia_actions: List[Tuple[str, bool]] = []

        # componentes
        self.container = ttk.Frame(self)
        self.container.pack(fill="both", expand=True)

        self._make_screens()
        self.show_screen("select")

    # -------------------------
    # Screens creation
    # -------------------------
    def _make_screens(self):
        # Selection screen
        self.select_screen = ttk.Frame(self.container)
        self._build_select(self.select_screen)

        # Combat screen
        self.combat_screen = ttk.Frame(self.container)
        self._build_combat(self.combat_screen)

        # map
        self.screens = {"select": self.select_screen, "combat": self.combat_screen}
        for s in self.screens.values():
            s.place(relx=0, rely=0, relwidth=1, relheight=1)

    def show_screen(self, name:str):
        for k,v in self.screens.items():
            v.lift() if k==name else v.lower()

    # -------------------------
    # Selection UI (Solicitud 1 & 4)
    # -------------------------
    def _show_rules(self):
        RulesWindow(self)

    def _build_select(self, parent):
        header = ttk.Label(parent, text="FASE 1 — Selecciona 2 ataques para fijar tu arsenal", font=("Segoe UI", 16, "bold"))
        header.pack(pady=(18,8))

        sub = ttk.Label(parent, text="Elige dos ataques. El sistema completará a 3 ofensivos y 2 defensivos. (Ver coste EN)", font=("Segoe UI", 10))
        sub.pack()

        attacks_frame = ttk.Frame(parent)
        attacks_frame.pack(padx=20, pady=16, fill="x")

        # grid buttons
        self.select_buttons = {}
        cols = 5
        for i, name in enumerate(ATTACK_NAMES):
            # Muestra el coste de energía (Solicitud 1)
            display = get_attack_display(name)
            b = tk.Button(attacks_frame, text=display, width=24, relief=tk.RAISED,
                          command=lambda n=name: self._toggle_select_initial(n))
            b.grid(row=i//cols, column=i%cols, padx=6, pady=6)
            self.select_buttons[name] = b

        self.select_status = ttk.Label(parent, text="Seleccionados: 0/2", font=("Segoe UI", 10, "italic"))
        self.select_status.pack(pady=(6,0))

        btn_frame = ttk.Frame(parent)
        btn_frame.pack(pady=12)
        
        # Botón de Reglas (Solicitud 4)
        ttk.Button(btn_frame, text="Ver Reglas", command=self._show_rules).grid(row=0, column=0, padx=6)
        
        self.btn_confirm = ttk.Button(btn_frame, text="Confirmar Arsenal", command=self._confirm_initial, state="disabled")
        self.btn_confirm.grid(row=0, column=1, padx=6)
        
        ttk.Button(btn_frame, text="Salir", command=self.destroy).grid(row=0, column=2, padx=6)

    def _toggle_select_initial(self, name: str):
        if name in self.selection_buffer:
            self.selection_buffer.remove(name)
            self.select_buttons[name].config(relief=tk.RAISED)
        elif len(self.selection_buffer) < 2:
            self.selection_buffer.append(name)
            self.select_buttons[name].config(relief=tk.SUNKEN)

        self.select_status.config(text=f"Seleccionados: {len(self.selection_buffer)}/2 — {', '.join(self.selection_buffer)}")
        self.btn_confirm.state(["!disabled"] if len(self.selection_buffer)==2 else ["disabled"])

    def _confirm_initial(self):
        # Llamado al backend para fijar arsenal
        self.btn_confirm.state(["disabled"])
        state = load_initial_state()
        choices = self.selection_buffer.copy()
        self._show_busy("Fijando arsenal...")

        def cb(new_state):
            self._hide_busy()
            if new_state:
                # new_state es el GameState inicial devuelto por Main.hs
                self.game_state = new_state
                try:
                    self.fixed_player_attacks = self.game_state['naveHumano']['ataquesFijos']
                except Exception as e:
                    messagebox.showerror("Error", f"Haskell no devolvió 'ataquesFijos'. ({e})")
                    return

                self._setup_combat_screen()
                self.show_screen("combat")
            else:
                messagebox.showerror("Error Backend", "No se obtuvo respuesta al fijar arsenal.")
                self.btn_confirm.state(["!disabled"])

        call_haskell_threadsafe(state, choices, cb)

    # -------------------------
    # Combat UI (Solicitud 2)
    # -------------------------
    def _build_combat(self, parent):
        header = ttk.Label(parent, text="COMBATE — Visual", font=("Segoe UI", 16, "bold"))
        header.pack(pady=(12,6))

        # top info frame (HP / Energia)
        top = ttk.Frame(parent)
        top.pack(padx=12, pady=6, fill="x")
        self.human_hp_label = ttk.Label(top, text="Humano HP: 100.00", font=("Segoe UI", 12))
        self.human_hp_label.grid(row=0, column=0, padx=8)
        self.human_energy_label = ttk.Label(top, text="Energia: 50.00", font=("Segoe UI", 12))
        self.human_energy_label.grid(row=0, column=1, padx=8)
        self.ia_hp_label = ttk.Label(top, text="IA HP: 100.00", font=("Segoe UI", 12))
        self.ia_hp_label.grid(row=0, column=2, padx=8)
        self.ia_energy_label = ttk.Label(top, text="IA Energia: 50.00", font=("Segoe UI", 12))
        self.ia_energy_label.grid(row=0, column=3, padx=8)
        
        # Log de Batalla
        self.battle_log = BattleLog(parent, height=10)
        self.battle_log.pack(fill="x", padx=12, pady=4)


        # canvas central para naves y animaciones
        self.canvas = tk.Canvas(parent, width=900, height=280, bg="#0b1020", highlightthickness=0)
        self.canvas.pack(padx=10, pady=8)

        # bottom controls (selección de 2 ataques de los 5 fijos)
        bottom = ttk.Frame(parent)
        bottom.pack(fill="x", padx=12, pady=(6,12))

        left = ttk.Frame(bottom)
        left.pack(side="left", padx=12)

        ttk.Label(left, text="Tu Arsenal (elige 2):", font=("Segoe UI", 11)).pack(anchor="w")
        self.arsenal_buttons_frame = ttk.Frame(left)
        self.arsenal_buttons_frame.pack(pady=6)

        right = ttk.Frame(bottom)
        right.pack(side="right", padx=18)
        
        self.turn_button = ttk.Button(right, text="Resolver Turno", command=self._on_resolve_turn, state="disabled")
        self.turn_button.pack(pady=4)

        ttk.Button(right, text="Volver a selección", command=self._back_to_select).pack(pady=4)

        # objetos de canvas que mantendremos
        self._canvas_objs = {}
        self._anim_items = []

    def _setup_combat_screen(self):
        # limpiar canvas y crear naves + barras
        self.canvas.delete("all")
        self.battle_log.clear_log()
        w,h = 900,280
        
        # pos de naves
        self.human_pos = (w*0.2, h*0.5)
        self.ia_pos = (w*0.8, h*0.5)

        # dibujar naves (formas) — simple y elegante
        hx,hy = self.human_pos
        ix,iy = self.ia_pos

        # nave humano (triángulo)
        tri = self.canvas.create_polygon(hx-40,hy+35, hx-40,hy-35, hx+40,hy, fill="#2ad6a5", outline="#0b2d22", width=2)
        self._canvas_objs['human_ship'] = tri
        # nave IA (círculo)
        circ = self.canvas.create_oval(ix-45,iy-35, ix+45,iy+35, fill="#ff6b6b", outline="#3d1111", width=2)
        self._canvas_objs['ia_ship'] = circ

        # limpiar botones y crear de los 5 ataques fijos (Solicitud 1 - Coste de Energía)
        for w in self.arsenal_buttons_frame.winfo_children():
            w.destroy()
        self.arsenal_buttons = {}
        cols = 3
        for i, name in enumerate(self.fixed_player_attacks):
            display = get_attack_display(name) # Ahora incluye el coste de EN
            b = tk.Button(self.arsenal_buttons_frame, text=display, width=26, relief=tk.RAISED,
                          command=lambda n=name: self._toggle_select_combat(n))
            b.grid(row=i//cols, column=i%cols, padx=6, pady=6)
            self.arsenal_buttons[name] = b

        # reiniciar seleccion turno y estado visual
        self.selection_buffer = []
        self._update_display(initial=True)
        self.turn_button.state(["disabled"])

    def _toggle_select_combat(self, name: str):
        if name in self.selection_buffer:
            self.selection_buffer.remove(name)
            self.arsenal_buttons[name].config(relief=tk.RAISED)
        elif len(self.selection_buffer) < 2:
            self.selection_buffer.append(name)
            self.arsenal_buttons[name].config(relief=tk.SUNKEN)

        # enable resolve button si hay 2
        if len(self.selection_buffer)==2:
            self.turn_button.state(["!disabled"])
        else:
            self.turn_button.state(["disabled"])

    def _on_resolve_turn(self):
        if len(self.selection_buffer)!=2:
            return
        choices = self.selection_buffer.copy()
        self._show_busy("Resolviendo turno...")

        def callback(new_data):
            self._hide_busy()
            if new_data and 'newState' in new_data:
                # new_data es el TurnResult
                prev_state = self.game_state
                self.game_state = new_data['newState']
                self.turn += 1
                
                # Guardar acciones para el log y la animación (Solicitud 2)
                self.last_human_actions = [(a[0], a[1]) for a in new_data['humanActions']]
                self.last_ia_actions = [(a[0], a[1]) for a in new_data['iaActions']]
                
                # Animar y actualizar
                self._animate_exchange(prev_state, self.game_state, self.last_human_actions, self.last_ia_actions)
                self.battle_log.display_exchange(self.turn, self.last_human_actions, self.last_ia_actions)
                self._post_turn_update()
            else:
                messagebox.showerror("Error Backend", "No se recibió respuesta o el formato es incorrecto.")

        # call backend in thread
        call_haskell_threadsafe(self.game_state, choices, callback)
        # bloquear botones durante animación
        for b in self.arsenal_buttons.values():
            b.config(state="disabled")
        self.turn_button.state(["disabled"])

    # -------------------------
    # Animations & visual updates
    # -------------------------
    def _animate_exchange(self, prev_state, new_state, human_actions, ia_actions):
        """Usa las acciones detalladas devueltas por Haskell para la animación y popups."""
        
        # Mapear las 4 interacciones exactas basadas en el orden S1(H->I, I->H) y S2(I->H, H->I)
        # Usamos solo los nombres de los ataques para la animación visual
        sequence = [
            ("player", human_actions[0][0]), # H1 ataca
            ("ia", ia_actions[0][0]),        # I1 ataca
            ("ia", ia_actions[1][0]),        # I2 ataca
            ("player", human_actions[1][0]), # H2 ataca
        ]

        # Determinar daños aproximados para los popups
        prev_h = prev_state['naveHumano']['salud']
        prev_i = prev_state['naveIA']['salud']
        new_h = new_state['naveHumano']['salud']
        new_i = new_state['naveIA']['salud']

        dmg_to_ia = max(0.0, prev_i - new_i)
        dmg_to_h  = max(0.0, prev_h - new_h)
        
        # Animación secuencial
        for origin, atkname in sequence:
            props = ATTACK_VIS.get(atkname, {"color":"#fff","size":8,"speed":8})
            if props['type'] in ("beam","missile","charge","pulse"):
                self._shoot_projectile(origin, atkname, props)
                self.canvas.update()
                time.sleep(0.25)
            else:
                self._show_effect(origin, atkname, props)
                self.canvas.update()
                time.sleep(0.18)

        # Popups de daño (si los hay)
        if dmg_to_ia > 0.01: # Solo si hay daño significativo
            self._show_damage_popup("ia", round(dmg_to_ia, 2))
        if dmg_to_h > 0.01:
            self._show_damage_popup("human", round(dmg_to_h, 2))

        self.canvas.update()
        time.sleep(0.3)
        self._update_display() # Actualizar barras después de la animación

    def _shoot_projectile(self, origin: str, atkname: str, props: Dict[str, Any]):
        sx,sy = self.human_pos if origin=="player" else self.ia_pos
        tx,ty = self.ia_pos if origin=="player" else self.human_pos
        color = props.get("color","#fff")
        size = props.get("size",8)
        speed = props.get("speed",9)

        # create item
        item = self.canvas.create_oval(sx, sy, sx+size, sy+size, fill=color, outline="")
        dx = tx - sx
        dy = ty - sy
        steps = max(6, int(math.hypot(dx,dy) / speed))
        
        for t in range(steps):
            nx = sx + (dx) * (t/steps)
            ny = sy + (dy) * (t/steps)
            self.canvas.coords(item, nx-size, ny-size, nx+size, ny+size)
            self.canvas.update()
            time.sleep(0.015)

        # explosion mark
        ex = self.canvas.create_oval(tx-16, ty-16, tx+16, ty+16, fill=color, outline="")
        self.canvas.update()
        time.sleep(0.06)
        
        self.canvas.delete(item)
        self.canvas.after(120, lambda: self.canvas.delete(ex))

    def _show_effect(self, origin: str, atkname: str, props: Dict[str, Any]):
        # shield/heal/smoke effects: dibuja un halo temporal
        pos = self.human_pos if origin=="player" else self.ia_pos
        x,y = pos
        ch = self.canvas.create_oval(x-70,y-70,x+70,y+70, outline=props.get("color","#fff"), width=3)
        self.canvas.update()
        time.sleep(0.12)
        self.canvas.delete(ch)

    def _show_damage_popup(self, target: str, dmg:float):
        # Muestra número flotante en la nave objetivo
        x,y = (self.ia_pos if target=="ia" else self.human_pos)
        sign = "-" if dmg >= 0 else "+" # Para healing
        fill_color = "#ffefcf" if dmg >= 0 else "#7CFFB8"
        txt = self.canvas.create_text(x, y-50, text=f"{sign}{abs(dmg):.2f}", font=("Segoe UI", 14, "bold"), fill=fill_color)
        
        for i in range(14):
            self.canvas.move(txt, 0, -3)
            self.canvas.update()
            time.sleep(0.02)
        self.canvas.delete(txt)

    def _post_turn_update(self):
        # re-habilitar botones y actualizar barras/labels
        self._update_display() 
        
        for name,b in self.arsenal_buttons.items():
            b.config(state="normal", relief=tk.RAISED)
        self.selection_buffer = []
        self.turn_button.state(["disabled"])

        # check game over
        hp_h = self.game_state['naveHumano']['salud']
        hp_i = self.game_state['naveIA']['salud']
        if hp_h<=0 or hp_i<=0:
            winner = "¡JUGADOR!" if hp_i<=0 else "¡IA!"
            messagebox.showinfo("Fin de la Batalla", f"¡Partida finalizada! Ganador: {winner}")
            for b in self.arsenal_buttons.values():
                b.config(state="disabled")
            self.turn_button.config(state="disabled")

    def _update_display(self, initial: bool = False):
        hp_h = self.game_state['naveHumano']['salud']
        en_h = self.game_state['naveHumano']['energia']
        hp_i = self.game_state['naveIA']['salud']
        en_i = self.game_state['naveIA']['energia']

        self.human_hp_label.config(text=f"Humano HP: {max(0,hp_h):.2f}")
        self.human_energy_label.config(text=f"Energia: {max(0,en_h):.2f}")
        self.ia_hp_label.config(text=f"IA HP: {max(0,hp_i):.2f}")
        self.ia_energy_label.config(text=f"IA Energia: {max(0,en_i):.2f}")

        # Aquí se dibuja el estado inicial de las barras
        if initial:
            w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
            self._canvas_objs['human_hp_bg'] = self.canvas.create_rectangle(20, 20, 300, 40, fill="#222", outline="")
            self._canvas_objs['human_hp'] = self.canvas.create_rectangle(20, 20, 300, 40, fill="#47d17a", outline="")
            self._canvas_objs['human_energy'] = self.canvas.create_rectangle(20, 46, 300, 62, fill="#6bd3ff", outline="")

            self._canvas_objs['ia_hp_bg'] = self.canvas.create_rectangle(600, 20, 880, 40, fill="#222", outline="")
            self._canvas_objs['ia_hp'] = self.canvas.create_rectangle(600, 20, 880, 40, fill="#ff8b8b", outline="")
            self._canvas_objs['ia_energy'] = self.canvas.create_rectangle(600, 46, 880, 62, fill="#9fd3ff", outline="")

            self._canvas_objs['human_hp_text'] = self.canvas.create_text(160, 30, text="HP: 100.00", fill="#fff", font=("Segoe UI",10,"bold"))
            self._canvas_objs['human_energy_text'] = self.canvas.create_text(160, 54, text="EN: 50.00", fill="#fff", font=("Segoe UI",9))
            self._canvas_objs['ia_hp_text'] = self.canvas.create_text(740, 30, text="HP: 100.00", fill="#fff", font=("Segoe UI",10,"bold"))
            self._canvas_objs['ia_energy_text'] = self.canvas.create_text(740, 54, text="EN: 50.00", fill="#fff", font=("Segoe UI",9))

        # Actualizar barras
        def set_bar(rect_id, pct):
            x0, x1 = (20, 300) if 'human' in rect_id else (600, 880)
            y0, y1 = (20, 40) if 'hp' in rect_id else (46, 62)
            new_x = x0 + (x1-x0)*pct
            self.canvas.coords(self._canvas_objs[rect_id], x0, y0, new_x, y1)

        set_bar('human_hp', max(0,min(1, hp_h/100.0)))
        set_bar('human_energy', max(0,min(1, en_h/50.0)))
        set_bar('ia_hp', max(0,min(1, hp_i/100.0)))
        set_bar('ia_energy', max(0,min(1, en_i/50.0)))

        # actualizar textos
        self.canvas.itemconfigure(self._canvas_objs['human_hp_text'], text=f"HP: {max(0,hp_h):.2f}")
        self.canvas.itemconfigure(self._canvas_objs['human_energy_text'], text=f"EN: {max(0,en_h):.2f}")
        self.canvas.itemconfigure(self._canvas_objs['ia_hp_text'], text=f"HP: {max(0,hp_i):.2f}")
        self.canvas.itemconfigure(self._canvas_objs['ia_energy_text'], text=f"EN: {max(0,en_i):.2f}")


    def _show_busy(self, msg:str):
        if hasattr(self, "_busy_label") and self._busy_label:
            return
        self._busy_label = tk.Label(self, text=msg, bg="#222", fg="#fff", font=("Segoe UI", 11), padx=12, pady=6)
        self._busy_label.place(relx=0.5, rely=0.5, anchor="center")
        self.update()

    def _hide_busy(self):
        if hasattr(self, "_busy_label") and self._busy_label:
            self._busy_label.destroy()
            self._busy_label = None

    def _back_to_select(self):
        if messagebox.askyesno("Confirmar", "¿Volver a la selección inicial? Se perderá el estado actual."):
            self.show_screen("select")
            self.game_state = load_initial_state()
            self.selection_buffer = []
            self.fixed_player_attacks = []
            for b in getattr(self, "select_buttons", {}).values():
                b.config(relief=tk.RAISED, state="normal")
            self.turn = 0

 # ---------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------
if __name__ == "__main__":
    app = PrettyBattleApp()
    app.mainloop()


# python_gui/ui_config.py

from typing import Dict, Any

# ---------------------------------------------------------------------
# Config / Mapeos visuales por ataque
# ---------------------------------------------------------------------
ATTACK_NAMES = [
    "RayoLaser", "MisilPlasma", "PulsoIones", "MinaExplosiva", "DrenajeEscudo",
    "CampoFuerza", "ContramedidaEMP", "BombaHumo", "ReparacionRapida", "Sobrecarga"
]

OFFENSIVE = {"RayoLaser", "MisilPlasma", "PulsoIones", "MinaExplosiva", "Sobrecarga"}

# Costo de Energía de cada ataque (RNF01)
ATTACK_COSTS: Dict[str, float] = {
    "RayoLaser": 15.0,
    "MisilPlasma": 10.0,
    "PulsoIones": 12.0,
    "MinaExplosiva": 11.0,
    "DrenajeEscudo": 14.0,
    "CampoFuerza": 15.0,
    "ContramedidaEMP": 12.0,
    "BombaHumo": 9.0,
    "ReparacionRapida": 10.0,
    "Sobrecarga": 20.0,
    # CargaEnergia (No elegible por jugador) = -20.0
}

# Color & visual properties por ataque (proyectil / animación)
ATTACK_VIS: Dict[str, Dict[str, Any]] = {
    "RayoLaser":        {"color":"#4EE2FF", "size":6,  "speed":12, "type":"beam", "label": "Rayo L"},
    "MisilPlasma":      {"color":"#FF7C7C", "size":10, "speed":8,  "type":"missile", "label": "Misil P"},
    "PulsoIones":       {"color":"#E4FF7C", "size":14, "speed":6,  "type":"pulse", "label": "Pulso I"},
    "MinaExplosiva":    {"color":"#FFB84D", "size":18, "speed":0,  "type":"bomb", "label": "Mina E"},
    "DrenajeEscudo":    {"color":"#B3FFFF", "size":12, "speed":7,  "type":"beam", "label": "Drenaje E"},
    "CampoFuerza":      {"color":"#B9B9FF", "size":0,  "speed":0,  "type":"shield", "label": "Campo F"},
    "ContramedidaEMP":  {"color":"#C8C8C8", "size":0,  "speed":0,  "type":"emp", "label": "EMP"},
    "BombaHumo":        {"color":"#888888", "size":0,  "speed":0,  "type":"smoke", "label": "Bomba H"},
    "ReparacionRapida": {"color":"#7CFFB8", "size":0,  "speed":0,  "type":"heal", "label": "Rep. Ráp"},
    "Sobrecarga":       {"color":"#FF5DAF", "size":10, "speed":10, "type":"charge", "label": "Sobrecarga"},
    "CargaEnergia":     {"color":"#6bd3ff", "size":0,  "speed":0,  "type":"heal", "label": "Recarga"}, # Acción de compensación
}

def classify_attack(name: str) -> str:
    """Clasifica un ataque como Ofensivo (OFE) o Defensivo (DEF)."""
    return " (OFE)" if name in OFFENSIVE else " (DEF)"

def get_attack_display(name: str) -> str:
    """Retorna el nombre del ataque con su tipo y coste de energía."""
    cost = ATTACK_COSTS.get(name, 0.0)
    return f"{name}{classify_attack(name)} [EN: {cost:.0f}]"

# python_gui/ui_elements.py

import tkinter as tk
from tkinter import ttk
from typing import Optional, Dict, Any, List, Tuple
from ui_config import ATTACK_VIS

# ---------------------------------------------------------------------
# Contenido de las Reglas (Solicitud 4)
# ---------------------------------------------------------------------
ATTACK_RULES = (
    "REGLAS DEL JUEGO\n\n"
    "⚙️ 1. Configuración del Arsenal\n"
    "• Eliges 2 ataques iniciales. El sistema completa tu arsenal a 5 ataques:\n"
    " (3 Ofensivos - OFE / 2 Defensivos - DEF).\n\n"
    "⚡ 2. Gestión de Energía (EN) por Turno\n"
    "• Cada ataque tiene un Costo de Energía (EN).\n"
    "• La ejecución se basa en el Costo Total de los 2 ataques seleccionados:\n"
    " - Éxito Total: Si el EN cubre el costo de ambos, los 2 ataques se ejecutan.\n"
    " - Fallo Parcial/Total: Si el EN es insuficiente, uno o ambos ataques fallan.\n"
    " - Compensación: Si un ataque falla por energía, tu nave recibe una Recarga Forzada de 20 EN (CargaEnergia).\n\n"
    "💥 3. Intercambio de Fuego (Orden Alternado)\n"
    "• Ambos jugadores eligen 2 acciones por turno. El combate se resuelve en dos Slots, alternando el atacante inicial:\n"
    " - Slot 1 (Tu Iniciativa): Tú atacas primero, luego la IA.\n"
    " - Slot 2 (Iniciativa IA): La IA ataca primero, luego tú.\n"
    "• El estado de la nave (HP y EN) se actualiza tras cada uno de los cuatro intercambios.\n\n"
    "🛡️ 4. Matriz de Reducción de Daño\n"
    "• El daño ofensivo puede reducirse si el oponente usa una defensa adecuada en el mismo Slot.\n"
    "• **Nivel A (Máxima Reducción - 25% de Daño):**\n\n"
    "   RayoLaser <-> CampoFuerza\n"
    "   MisilPlasma <-> ContramedidaEMP\n"
    "   PulsoIones <-> ContramedidaEMP\n"
    "   MinaExplosiva <-> BombaHumo\n"
    "   DrenajeEscudo <-> ReparacionRapida\n\n"
    "• Nivel B: Otras coberturas generales reducen el daño al 50%.\n"
    "• Nivel C: Sin interacción (100% daño).\n\n"
    "🏆 5. Condiciones de Victoria\n"
    "• Gana quien reduzca la Salud (HP) del oponente a 0 o menos."
)

# ---------------------------------------------------------------------
# Elemento: Ventana de Reglas
# ---------------------------------------------------------------------
class RulesWindow(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Reglas del Juego")
        self.geometry("600x650")
        self.resizable(False, False)
        self.grab_set()  # Modal

        self.style = ttk.Style(self)
        self.style.configure("Rules.TLabel", font=("Consolas", 10))

        text_widget = tk.Text(self, wrap="word", font=("Consolas", 11), padx=10, pady=10)
        text_widget.pack(fill="both", expand=True)
        text_widget.insert(tk.END, ATTACK_RULES)
        text_widget.config(state=tk.DISABLED) # No editable

        close_button = ttk.Button(self, text="Cerrar", command=self.destroy)
        close_button.pack(pady=10)

# ---------------------------------------------------------------------
# Elemento: Log de Batalla
# ---------------------------------------------------------------------
class BattleLog(ttk.Frame):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        
        self.log_text = tk.Text(self, height=10, state=tk.DISABLED, wrap="word", 
                                font=("Consolas", 9), bg="#1e1e1e", fg="#FFFFFF", padx=5, pady=5)
        self.log_text.pack(fill="both", expand=True)

    def log_message(self, message: str, color: Optional[str] = None):
        self.log_text.config(state=tk.NORMAL)
        
        # Añadir tags de color si se especifican
        tag_name = None
        if color:
            tag_name = f"color_{color}"
            self.log_text.tag_config(tag_name, foreground=color)

        self.log_text.insert(tk.END, message + "\n", tag_name)
        self.log_text.config(state=tk.DISABLED)
        self.log_text.see(tk.END) # Scroll automático

    def clear_log(self):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state=tk.DISABLED)

    def display_exchange(self, turn: int, human_actions: List[Tuple[str, bool]], ia_actions: List[Tuple[str, bool]]):
        """Muestra el desglose de los 4 ataques y su éxito."""
        self.log_message(f"--- TURNO {turn} INICIADO ---", "#FFB84D") # Amarillo/Naranja
        
        # Secuencia total para el log (H1, I1, H2, I2)
        sequence = [
            ("Jugador", human_actions[0], ia_actions[0], 1, True), # Player 1, Slot 1
            ("IA", ia_actions[0], human_actions[0], 1, False), # IA 1, Slot 1
            ("IA", ia_actions[1], human_actions[1], 2, True), # IA 2, Slot 2 (Invertido)
            ("Jugador", human_actions[1], ia_actions[1], 2, False), # Player 2, Slot 2 (Invertido)
        ]
        
        # Orden de ejecución para el log: S1 (H->I, I->H) y S2 (I->H, H->I)
        # Nota: El 3. Intercambio de Fuego en las reglas es (S1: H->I, I->H) y (S2: I->H, H->I)
        log_order = [0, 1, 2, 3] # Simula el orden de los 4 pasos del intercambio.

        for i in log_order:
            origin_name, (atk_name, success), (def_name, _), slot, is_player_initiative = sequence[i]
            
            # Obtener nombres cortos y color
            atk_label = ATTACK_VIS.get(atk_name, {}).get("label", atk_name)
            def_label = ATTACK_VIS.get(def_name, {}).get("label", def_name)
            atk_color = ATTACK_VIS.get(atk_name, {}).get("color", "#FFFFFF")
            
            target_name = "IA" if origin_name == "Jugador" else "Jugador"
            
            if success:
                # Éxito:
                msg = f"[S{slot}] {origin_name} >> {target_name} | ATK: {atk_label} ({'Éxito'}) | DEF: {def_label}"
                self.log_message(msg, atk_color)
            else:
                # Fallo (por energía)
                msg = f"[S{slot}] {origin_name} >> {target_name} | ATK: {atk_label} ({'Fallo: EN insuficiente'})"
                self.log_message(msg, "#FF0000") # Rojo
                
        self.log_message(f"--- FIN TURNO {turn} ---", "#FFB84D")