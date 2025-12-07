# python_gui/gui_pretty.py
"""
Interfaz 'bonita' para ProyectoBatallaNaves.
- Pantalla 1: Selección inicial de 2 ataques (se envía a Haskell para fijar 5 ataques).
- Pantalla 2: Combate turno a turno con animaciones (proyectiles, efectos, popups de daño).
Integración: usa resolve_turn_with_haskell() desde ../communication/CommProtocol.py
"""

import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time
import math
import os, sys
from typing import List, Dict, Any, Optional

# Ajuste de ruta para encontrar tu módulo de comunicación
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'communication'))
from CommProtocol import resolve_turn_with_haskell, load_initial_state

# ---------------------------------------------------------------------
# Config / Mapeos visuales por ataque
# ---------------------------------------------------------------------
ATTACK_NAMES = [
    "RayoLaser", "MisilPlasma", "PulsoIones", "MinaExplosiva", "DrenajeEscudo",
    "CampoFuerza", "ContramedidaEMP", "BombaHumo", "ReparacionRapida", "Sobrecarga"
]

OFFENSIVE = {"RayoLaser", "MisilPlasma", "PulsoIones", "MinaExplosiva", "Sobrecarga"}

# Color & visual properties por ataque (proyectil / animación)
ATTACK_VIS = {
    "RayoLaser":       {"color":"#4EE2FF", "size":6,  "speed":12, "type":"beam"},
    "MisilPlasma":     {"color":"#FF7C7C", "size":10, "speed":8,  "type":"missile"},
    "PulsoIones":      {"color":"#E4FF7C", "size":14, "speed":6,  "type":"pulse"},
    "MinaExplosiva":   {"color":"#FFB84D", "size":18, "speed":0,  "type":"bomb"},
    "DrenajeEscudo":   {"color":"#B3FFFF", "size":12, "speed":7,  "type":"beam"},
    "CampoFuerza":     {"color":"#B9B9FF", "size":0,  "speed":0,  "type":"shield"},
    "ContramedidaEMP": {"color":"#C8C8C8", "size":0,  "speed":0,  "type":"emp"},
    "BombaHumo":       {"color":"#888888", "size":0,  "speed":0,  "type":"smoke"},
    "ReparacionRapida":{"color":"#7CFFB8", "size":0,  "speed":0,  "type":"heal"},
    "Sobrecarga":      {"color":"#FF5DAF", "size":10, "speed":10, "type":"charge"},
}

# ---------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------
def classify_attack(name: str) -> str:
    return " (OFE)" if name in OFFENSIVE else " (DEF)"

# Run backend call in thread-safe manner
def call_haskell_threadsafe(current_state: Dict[str, Any], player_choices: List[str], callback):
    def worker():
        new_state = resolve_turn_with_haskell(current_state, player_choices)
        callback(new_state)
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

        # estado del juego (JSON desde CommProtocol.load_initial_state())
        self.game_state: Dict[str, Any] = load_initial_state()
        self.turn = 0

        # datos locales
        self.fixed_player_attacks: List[str] = []
        self.selection_buffer: List[str] = []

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
    # Selection UI
    # -------------------------
    def _build_select(self, parent):
        header = ttk.Label(parent, text="FASE 1 — Selecciona 2 ataques para fijar tu arsenal", font=("Segoe UI", 16, "bold"))
        header.pack(pady=(18,8))

        sub = ttk.Label(parent, text="Elige dos ataques. El sistema completará a 3 ofensivos y 2 defensivos.", font=("Segoe UI", 10))
        sub.pack()

        attacks_frame = ttk.Frame(parent)
        attacks_frame.pack(padx=20, pady=16, fill="x")

        # grid buttons
        self.select_buttons = {}
        cols = 5
        for i, name in enumerate(ATTACK_NAMES):
            display = name + classify_attack(name)
            b = tk.Button(attacks_frame, text=display, width=18, relief=tk.RAISED,
                          command=lambda n=name: self._toggle_select_initial(n))
            b.grid(row=i//cols, column=i%cols, padx=6, pady=6)
            self.select_buttons[name] = b

        self.select_status = ttk.Label(parent, text="Seleccionados: 0/2", font=("Segoe UI", 10, "italic"))
        self.select_status.pack(pady=(6,0))

        btn_frame = ttk.Frame(parent)
        btn_frame.pack(pady=12)
        self.btn_confirm = ttk.Button(btn_frame, text="Confirmar Arsenal", command=self._confirm_initial, state="disabled")
        self.btn_confirm.grid(row=0, column=0, padx=6)
        ttk.Button(btn_frame, text="Salir", command=self.destroy).grid(row=0, column=1, padx=6)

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
                self.game_state = new_state
                try:
                    # Haskell devuelve 'ataquesFijos' en naveHumano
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
    # Combat UI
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

        # canvas central para naves y animaciones
        self.canvas = tk.Canvas(parent, width=900, height=420, bg="#0b1020", highlightthickness=0)
        self.canvas.pack(padx=10, pady=8)

        # bottom controls (selección de 2 ataques de los 5 fijos)
        bottom = ttk.Frame(parent)
        bottom.pack(fill="x", padx=12, pady=(6,12))

        left = ttk.Frame(bottom)
        left.pack(side="left", padx=12)

        ttk.Label(left, text="Tu Arsenal (elige 2):", font=("Segoe UI", 11)).pack(anchor="w")
        self.arsenal_buttons_frame = ttk.Frame(left)
        self.arsenal_buttons_frame.pack(pady=6)

        self.turn_button = ttk.Button(bottom, text="Resolver Turno", command=self._on_resolve_turn, state="disabled")
        self.turn_button.pack(side="right", padx=18)

        ttk.Button(bottom, text="Volver a selección", command=self._back_to_select).pack(side="right", padx=6)

        # objetos de canvas que mantendremos
        self._canvas_objs = {}
        self._anim_items = []

    def _setup_combat_screen(self):
        # limpiar canvas y crear naves + barras
        self.canvas.delete("all")
        w,h = 900,420
        margin = 40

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

        # barras HP/ENERGÍA (dibujadas en canvas para animar)
        self._canvas_objs['human_hp_bg'] = self.canvas.create_rectangle(20, 20, 300, 40, fill="#222", outline="")
        self._canvas_objs['human_hp'] = self.canvas.create_rectangle(20, 20, 300, 40, fill="#47d17a", outline="")
        self._canvas_objs['human_energy'] = self.canvas.create_rectangle(20, 46, 300, 62, fill="#6bd3ff", outline="")

        self._canvas_objs['ia_hp_bg'] = self.canvas.create_rectangle(600, 20, 880, 40, fill="#222", outline="")
        self._canvas_objs['ia_hp'] = self.canvas.create_rectangle(600, 20, 880, 40, fill="#ff8b8b", outline="")
        self._canvas_objs['ia_energy'] = self.canvas.create_rectangle(600, 46, 880, 62, fill="#9fd3ff", outline="")

        # texto etiquetas
        self._canvas_objs['human_hp_text'] = self.canvas.create_text(160, 30, text="HP: 100.00", fill="#fff", font=("Segoe UI",10,"bold"))
        self._canvas_objs['human_energy_text'] = self.canvas.create_text(160, 54, text="EN: 50.00", fill="#fff", font=("Segoe UI",9))
        self._canvas_objs['ia_hp_text'] = self.canvas.create_text(740, 30, text="HP: 100.00", fill="#fff", font=("Segoe UI",10,"bold"))
        self._canvas_objs['ia_energy_text'] = self.canvas.create_text(740, 54, text="EN: 50.00", fill="#fff", font=("Segoe UI",9))

        # arma/efectos: limpiar botones y crear de los 5 ataques fijos
        for w in self.arsenal_buttons_frame.winfo_children():
            w.destroy()
        self.arsenal_buttons = {}
        cols = 3
        for i, name in enumerate(self.fixed_player_attacks):
            display = name + classify_attack(name)
            b = tk.Button(self.arsenal_buttons_frame, text=display, width=22, relief=tk.RAISED,
                          command=lambda n=name: self._toggle_select_combat(n))
            b.grid(row=i//cols, column=i%cols, padx=6, pady=6)
            self.arsenal_buttons[name] = b

        # reiniciar seleccion turno y estado visual
        self.selection_buffer = []
        self._update_top_labels()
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
        # enviar self.selection_buffer al backend; luego animar resultados atendiendo al nuevo state
        if len(self.selection_buffer)!=2:
            return
        choices = self.selection_buffer.copy()
        self._show_busy("Resolviendo turno...")

        def callback(new_state):
            self._hide_busy()
            if new_state:
                # animar los dos ataques seleccionados (player vs IA)
                # La salida new_state ya contiene las naves actualizadas (HP/Energia y ataques fijos)
                # Para animación, extrapolaremos daño aproximado comparando estados prev y next
                prev = self.game_state
                self._animate_exchange(prev, new_state, choices)
                self.game_state = new_state
                self.turn += 1
                self._post_turn_update()
            else:
                messagebox.showerror("Error Backend", "No se recibió respuesta del backend.")
        # call backend in thread
        call_haskell_threadsafe(self.game_state, choices, callback)
        # bloquear botones durante animación (serán reactivados por _post_turn_update)
        for b in self.arsenal_buttons.values():
            b.config(state="disabled")
        self.turn_button.state(["disabled"])

    # -------------------------
    # Animations & visual updates
    # -------------------------
    def _animate_exchange(self, prev_state, new_state, player_choices: List[str]):
        """
        Efectos visuales:
         - animamos el ataque principal (1) y secundario (2) del jugador,
           mostrando proyectiles desde la nave humana hacia IA y, a la vez,
           la respuesta IA (las dos acciones de IA vendrán también desde su lado).
         - Para decidir color/velocidad usamos ATTACK_VIS.
         - Mostramos 'pop' de daño comparando HPs.
        """

        # Determinar daños aproximados (prev vs new)
        prev_h = prev_state['naveHumano']['salud']
        prev_i = prev_state['naveIA']['salud']
        new_h = new_state['naveHumano']['salud']
        new_i = new_state['naveIA']['salud']

        dmg_to_ia = max(0.0, prev_i - new_i)
        dmg_to_h  = max(0.0, prev_h - new_h)

        # IA eligió ataques en new_state? No necesariamente explícito, pero la lógica anima ambos bandos:
        # Animamos: jugador ataque 1 y 2; IA responde con dos "misiles" (aleatorios visuales)
        p_atk1, p_atk2 = player_choices[0], player_choices[1]
        # Crear animaciones secuenciales: primero ataque 1, luego ataque IA1, luego ataque2, IA2
        sequence = [
            ("player", p_atk1),
            ("ia", "MisilPlasma"),   # visual placeholder para IA actos
            ("player", p_atk2),
            ("ia", "PulsoIones")
        ]

        # Para cada evento en sequence, crear proyectil y animar
        for origin, atkname in sequence:
            props = ATTACK_VIS.get(atkname, {"color":"#fff","size":8,"speed":8})
            if props['type'] in ("beam","missile","charge","pulse"):
                self._shoot_projectile(origin, atkname, props)
                # esperamos un poco para encadenar (no bloquear UI mas de lo necesario)
                self.canvas.update()
                time.sleep(0.25)
            else:
                # efectos pausados (shield/heal/smoke)
                self._show_effect(origin, atkname, props)
                self.canvas.update()
                time.sleep(0.18)

        # Popups de daño (si los hay)
        if dmg_to_ia > 0:
            self._show_damage_popup("ia", int(dmg_to_ia))
        if dmg_to_h > 0:
            self._show_damage_popup("human", int(dmg_to_h))

        # breve espera final para que el jugador vea todo
        self.canvas.update()
        time.sleep(0.3)

    def _shoot_projectile(self, origin: str, atkname: str, props: Dict[str, Any]):
        # crea y anima un pequeño ovalo desde origen hacia destino
        sx,sy = self.human_pos if origin=="player" else self.ia_pos
        tx,ty = self.ia_pos if origin=="player" else self.human_pos
        color = props.get("color","#fff")
        size = props.get("size",8)
        speed = props.get("speed",9)

        # starting offset para que salga de "nariz" de la nave
        dx = tx - sx
        dy = ty - sy
        angle = math.atan2(dy,dx)
        sx_off = sx + math.cos(angle)*45
        sy_off = sy + math.sin(angle)*15

        # create item
        item = self.canvas.create_oval(sx_off-size, sy_off-size, sx_off+size, sy_off+size, fill=color, outline="")
        steps = max(6, int(math.hypot(dx,dy) / speed))
        for t in range(steps):
            nx = sx_off + (dx) * (t/steps)
            ny = sy_off + (dy) * (t/steps)
            self.canvas.coords(item, nx-size, ny-size, nx+size, ny+size)
            # fade: scale alpha simulated by adjusting outline (tk doesn't support alpha)
            self.canvas.update()
            time.sleep(0.015)
        # explosion mark
        ex = self.canvas.create_oval(tx-16, ty-16, tx+16, ty+16, fill=color, outline="")
        self.canvas.update()
        time.sleep(0.06)
        # cleanup projectile but keep small flash for a bit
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

    def _show_damage_popup(self, target: str, dmg:int):
        # Muestra número flotante en la nave objetivo
        x,y = (self.ia_pos if target=="ia" else self.human_pos)
        txt = self.canvas.create_text(x, y-80, text=f"-{dmg}", font=("Segoe UI", 16, "bold"), fill="#ffefcf")
        # animación hacia arriba y fade (simulado)
        for i in range(14):
            self.canvas.move(txt, 0, -4)
            self.canvas.update()
            time.sleep(0.02)
        self.canvas.delete(txt)

    def _post_turn_update(self):
        # re-habilitar botones y actualizar barras/labels con self.game_state
        self._update_top_labels()
        # reactivar arsenal buttons
        for name,b in self.arsenal_buttons.items():
            b.config(state="normal", relief=tk.RAISED)
        self.selection_buffer = []
        self.turn_button.state(["disabled"])

        # check game over
        hp_h = self.game_state['naveHumano']['salud']
        hp_i = self.game_state['naveIA']['salud']
        if hp_h<=0 or hp_i<=0:
            winner = "Jugador" if hp_i<=0 else "IA"
            messagebox.showinfo("Fin de la Batalla", f"¡Partida finalizada! Ganador: {winner}")
            # bloquear todo
            for b in self.arsenal_buttons.values():
                b.config(state="disabled")
            self.turn_button.config(state="disabled")

    def _update_top_labels(self):
        # extrae valores del JSON (compatibles con tu protocolo actual)
        hp_h = self.game_state['naveHumano']['salud']
        en_h = self.game_state['naveHumano']['energia']
        hp_i = self.game_state['naveIA']['salud']
        en_i = self.game_state['naveIA']['energia']

        self.human_hp_label.config(text=f"Humano HP: {hp_h:.2f}")
        self.human_energy_label.config(text=f"Energia: {en_h:.2f}")
        self.ia_hp_label.config(text=f"IA HP: {hp_i:.2f}")
        self.ia_energy_label.config(text=f"IA Energia: {en_i:.2f}")

        # actualizar barras en canvas (fácil interpolación)
        def set_bar(rect_id, pct):
            # rect coords bg width predefined (human: 20..300)
            if rect_id == 'human_hp':
                x0,x1 = 20, 300
                y0,y1 = 20,40
            elif rect_id == 'human_energy':
                x0,x1 = 20,300; y0,y1=46,62
            elif rect_id == 'ia_hp':
                x0,x1 = 600,880; y0,y1=20,40
            else:
                x0,x1 = 600,880; y0,y1=46,62
            new_x = x0 + (x1-x0)*pct
            self.canvas.coords(self._canvas_objs[rect_id], x0, y0, new_x, y1)

        set_bar('human_hp', max(0,min(1, hp_h/100.0)))
        set_bar('human_energy', max(0,min(1, en_h/50.0)))
        set_bar('ia_hp', max(0,min(1, hp_i/100.0)))
        set_bar('ia_energy', max(0,min(1, en_i/50.0)))

        # actualizar textos
        self.canvas.itemconfigure(self._canvas_objs['human_hp_text'], text=f"HP: {hp_h:.2f}")
        self.canvas.itemconfigure(self._canvas_objs['human_energy_text'], text=f"EN: {en_h:.2f}")
        self.canvas.itemconfigure(self._canvas_objs['ia_hp_text'], text=f"HP: {hp_i:.2f}")
        self.canvas.itemconfigure(self._canvas_objs['ia_energy_text'], text=f"EN: {en_i:.2f}")

    def _show_busy(self, msg:str):
        # modal-like small label centered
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
            # reiniciar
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
